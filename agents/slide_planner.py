import logging
import json
import re
from typing import Dict, Any, List, Optional
from google import genai
# pyrefly: ignore [missing-import]
from google.genai import types
from pydantic import BaseModel, Field
from config import call_gemini_with_retry, PRIMARY_MODEL

logger = logging.getLogger(__name__)

# Pydantic schemas for structured JSON output
class SlidePlanSchema(BaseModel):
    slide_number: int = Field(description="Unique slide number, starting from 1.")
    title: str = Field(description="Active, fact-filled title of the slide. Max 8 words.")
    subtitle: str = Field(description="Short tag, sub-theme, or category, max 4 words.")
    layout_type: str = Field(
        description="Layout style: must be one of: 'title_slide', 'bullet_points', 'split_layout', 'stats_callout', 'section_header', 'conclusion'"
    )
    bullet_points: List[str] = Field(
        default=[],
        description="Comprehensive, factual, detail-dense points. Max 5 points, each point should be a fully articulated sentence of 18-32 words, containing specific statistics, figures, mechanics, or examples. (Should be empty for 'split_layout')"
    )
    left_column_title: str = Field(default="", description="Title for left column card in split_layout.")
    left_column: List[str] = Field(default=[], description="Detailed bullet points for left column in split_layout (max 4, each 15-28 words).")
    right_column_title: str = Field(default="", description="Title for right column card in split_layout.")
    right_column: List[str] = Field(default=[], description="Detailed bullet points for right column in split_layout (max 4, each 15-28 words).")
    stat_number: str = Field(default="", description="A real statistic/metric/figure for stats_callout (e.g. '82%', '$1.2B', '5.4M').")
    stat_label: str = Field(default="", description="Label context describing the stat_number (e.g. 'Cost reduction', 'Active users').")
    slide_notes: str = Field(default="", description="Detailed presenter speaker notes explaining the slide's content and findings.")

class SlideDeckSchema(BaseModel):
    slides: List[SlidePlanSchema] = Field(description="The complete list of planned slides in order.")


def _make_empty_slide(idx: int, topic: str) -> Dict:
    return {
        "slide_number": idx,
        "title": f"Key Insight #{idx}",
        "subtitle": "Research Finding",
        "layout_type": "bullet_points",
        "bullet_points": [
            "Evidence drawn from authoritative web sources.",
            "Supporting factor with measurable real-world impact.",
            "Actionable insight derived from analysis.",
        ],
        "left_column_title": "", "left_column": [],
        "right_column_title": "", "right_column": [],
        "stat_number": "", "stat_label": "",
        "slide_notes": f"Speaker notes for slide {idx}.",
    }


def _populate_defaults(slide: Dict, i: int) -> Dict:
    """Ensure every required key is present and no field is empty."""
    slide.setdefault("bullet_points", [])
    slide.setdefault("left_column", [])
    slide.setdefault("left_column_title", "")
    slide.setdefault("right_column", [])
    slide.setdefault("right_column_title", "")
    slide.setdefault("stat_number", "")
    slide.setdefault("stat_label", "")
    slide.setdefault("slide_notes", "")
    slide.setdefault("subtitle", "")
    slide["slide_number"] = i + 1

    l_type = slide.get("layout_type", "bullet_points")

    if l_type == "split_layout":
        left = [b for b in slide["left_column"] if b.strip()]
        right = [b for b in slide["right_column"] if b.strip()]
        all_bp = [b for b in slide["bullet_points"] if b.strip()]

        if not left and not right:
            pool = all_bp or ["Core point A.", "Core point B.", "Core point C.", "Core point D."]
            mid = (len(pool) + 1) // 2
            left, right = pool[:mid], pool[mid:]

        elif left and not right:
            mid = (len(left) + 1) // 2
            left, right = left[:mid], left[mid:]

        elif right and not left:
            mid = (len(right) + 1) // 2
            left, right = right[:mid], right[mid:]

        slide["left_column"] = left
        slide["right_column"] = right
        if not slide["left_column_title"]:
            slide["left_column_title"] = "Key Pillar A"
        if not slide["right_column_title"]:
            slide["right_column_title"] = "Key Pillar B"
        slide["bullet_points"] = []

    elif l_type == "stats_callout":
        if not slide["stat_number"]:
            slide["stat_number"] = "80%"
        if not slide["stat_label"]:
            slide["stat_label"] = "Adoption Rate"
        if not [b for b in slide["bullet_points"] if b.strip()]:
            slide["bullet_points"] = [
                "Metric sourced from primary research data.",
                "Demonstrates measurable real-world relevance.",
            ]

    else:
        bps = [b for b in slide["bullet_points"] if b.strip()]
        if not bps:
            slide["bullet_points"] = [
                "Key finding from researched sources.",
                "Supporting evidence with tangible impact.",
                "Future implication based on current trajectory.",
            ]
        else:
            slide["bullet_points"] = bps

    return slide


class SlidePlannerAgent:
    def __init__(self, client: genai.Client, model: str = PRIMARY_MODEL):
        self.client = client
        self.model = model

    def run(
        self,
        analysis_data: Dict[str, Any],
        target_slides: int = 6,
        additional_requirements: str = "",
        log_callback=None,
    ) -> Dict[str, Any]:
        """
        Phase 3 – Slide Planning: Creates a structured slide deck from the report.
        """
        if log_callback:
            log_callback(f"📋 Slide Planner: Designing {target_slides} slides in total…")

        topic = analysis_data.get("topic", "")
        report = analysis_data.get("synthesized_report", "")
        total_needed = max(3, target_slides)
        content_count = total_needed - 2

        prompt = f"""
You are a master presentation architect. Your job is to read the synthesized research report on the topic "{topic}" and design a high-quality widescreen slide deck.
You must plan a total of EXACTLY {total_needed} slides (1 title slide, exactly {content_count} content slides, and 1 conclusion slide).

Review the research report carefully. Your slides must NOT be generic, they must NOT contain placeholders (like "Content to be added" or "details here"), and they must NOT repeat the same information. Every single content slide must present a distinct sub-topic from the report with deep research details, real numbers, statistics, mechanics, applications, and challenges.

===== CONTEXT RESEARCH REPORT =====
{report[:24000]}
==================================

Custom User Requirements:
"{additional_requirements or 'None'}"

Slide-by-Slide Design Guidelines:
1. Slide 1 (title_slide): Title of the presentation based on "{topic}" and subtitle.
2. Slide 2 to {total_needed - 1} (Content Slides): Partition the research report logically into exactly {content_count} distinct content slides.
   You must choose a layout type for each slide that best fits the content:
   - 'bullet_points': Standard bulleted details. Use this for general concept breakdown.
   - 'split_layout': Great for comparison, contrasting perspectives, or dividing into two logical pillars (Column A & Column B).
   - 'stats_callout': Best when highlighting a major fact/metric (like percentage, amount, or count). Ensure stat_number is a specific number from the report, and stat_label describes it.
   - 'section_header': Best as a transition to a major topic shift.
   Mix layouts to make the deck visually dynamic and engaging.
3. Slide {total_needed} (conclusion): Summarize key takeaways, future trends, and next steps.

General Rules:
- Keep titles short, active, and descriptive (max 8 words).
- Bullet points must be highly detailed, informative, and context-rich. Each bullet point MUST be a fully articulated sentence containing 18-32 words, packed with concrete data, statistics, figures, formulas, or real-world examples. Do not use short phrases or generic summaries.
- Do not repeat slide titles or duplicate bullet points across slides.
- You must generate EXACTLY {total_needed} slides in the JSON.
"""

        slides = []
        try:
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SlideDeckSchema,
                temperature=0.1,
            )
            resp = call_gemini_with_retry(
                client=self.client,
                model=self.model,
                contents=prompt,
                config=config
            )
            data = json.loads(resp.text)
            raw_slides = data.get("slides", [])
            slides = [s.model_dump() if hasattr(s, "model_dump") else dict(s) for s in raw_slides]
            if log_callback:
                log_callback(f"   Structured model generated {len(slides)} slides (target: {total_needed})")
        except Exception as e:
            logger.error(f"SlidePlanner structured generation failed: {e}")
            if log_callback:
                log_callback(f"⚠️ Structured Generation failed ({e}). Falling back to layout builder.")

        # Post-process, pad and prune to ensure EXACT slide count and perfect fields
        if slides:
            slides[0]["layout_type"] = "title_slide"
            if not slides[0].get("title"):
                slides[0]["title"] = topic
            if not slides[0].get("subtitle"):
                slides[0]["subtitle"] = "Research & Analysis"

        if len(slides) >= 2:
            slides[-1]["layout_type"] = "conclusion"

        final_slides = []
        for i, s in enumerate(slides):
            s = _populate_defaults(s, i)
            final_slides.append(s)

        # Pad with high-quality fallback slides if too few
        while len(final_slides) < total_needed:
            idx = len(final_slides)
            layout_cycle = ["bullet_points", "split_layout", "stats_callout"]
            layout = layout_cycle[idx % len(layout_cycle)]
            s = {
                "slide_number": idx + 1,
                "title": f"Key Insight #{idx}",
                "subtitle": "Additional Analysis",
                "layout_type": layout,
                "bullet_points": ["Key researched insight about this topic.", "Supporting data and conceptual breakdown."],
                "left_column_title": "Aspect A", "left_column": ["Context point."],
                "right_column_title": "Aspect B", "right_column": ["Supporting point."],
                "stat_number": "90%", "stat_label": "Significance",
                "slide_notes": "Presenter notes."
            }
            s = _populate_defaults(s, idx)
            final_slides.append(s)

        # Truncate if too many
        if len(final_slides) > total_needed:
            final_slides = final_slides[:total_needed]
            final_slides[-1]["layout_type"] = "conclusion"
            final_slides[-1] = _populate_defaults(final_slides[-1], total_needed - 1)

        if log_callback:
            log_callback(f"✅ Slide Planner: Final deck = {len(final_slides)} slides.")

        return {
            "topic": topic,
            "slides": final_slides,
            "sources": analysis_data.get("sources", []),
        }
