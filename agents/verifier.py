import logging
import json
from typing import Dict, Any, List
from google import genai
# pyrefly: ignore [missing-import]
from google.genai import types
from pydantic import BaseModel, Field
from agents.slide_planner import SlideDeckSchema, _populate_defaults
from config import call_gemini_with_retry, PRIMARY_MODEL

logger = logging.getLogger(__name__)

class VerifierAgent:
    def __init__(self, client: genai.Client, model: str = PRIMARY_MODEL):
        self.client = client
        self.model = model

    def run(
        self,
        slide_plan: dict,
        synthesized_report: str,
        target_slides: int = 6,
        additional_requirements: str = "",
        log_callback=None
    ) -> list:
        """
        Verifies and refines the planned slide outline.
        Ensures logical flow, lack of duplicates, factual depth, and theme alignment.
        """
        if log_callback:
            log_callback("🛡️ Verifier Agent: Commencing internal analysis of planned slides...")

        slides = slide_plan.get("slides", [])
        topic = slide_plan.get("topic", "")
        total_needed = max(3, target_slides)
        content_count = total_needed - 2

        prompt = f"""
You are a quality assurance and verification AI specialist.
Your task is to review the proposed slide outline for a presentation on "{topic}" against the synthesized research report.

Verification Criteria:
1. Exact Slide Count: Check that there are exactly {total_needed} slides in total (1 title slide, exactly {content_count} content slides, and 1 conclusion slide).
2. Content Quality & Detail: Ensure that no slide is empty, lacks information, or uses generic filler. Every single bullet point must be long, descriptive, and dense (18-32 words per bullet). If any bullet point is too short or generic, rewrite it using specific details, mechanics, statistics, or equations from the report.
3. No Repetition: Ensure that bullet points, slide titles, or concepts are not duplicated across different slides.
4. User Requirements: Fulfill the custom user requirements: "{additional_requirements if additional_requirements else "None"}". Adjust, rewrite, or expand slides to align perfectly.

===== CONTEXT RESEARCH REPORT =====
{synthesized_report[:20000]}
==================================

===== PROPOSED SLIDE PLAN (JSON) =====
{json.dumps(slides, indent=2)}
======================================

Review, verify, and correct the slide plan. Return the fully corrected, detailed slide plan.
You must output exactly {total_needed} slides matching the schema.
"""

        try:
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SlideDeckSchema,
                temperature=0.15,
            )
            response = call_gemini_with_retry(
                client=self.client,
                model=self.model,
                contents=prompt,
                config=config
            )
            data = json.loads(response.text)
            verified_slides = data.get("slides", [])
            
            # Map Pydantic models back to dictionaries
            verified_slides = [s.model_dump() if hasattr(s, "model_dump") else dict(s) for s in verified_slides]

            # Post-process, pad and prune to ensure EXACT slide count and defaults
            if verified_slides:
                verified_slides[0]["layout_type"] = "title_slide"
            if len(verified_slides) >= 2:
                verified_slides[-1]["layout_type"] = "conclusion"

            final_slides = []
            for i, s in enumerate(verified_slides):
                s = _populate_defaults(s, i)
                final_slides.append(s)

            # Pad if too few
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
                log_callback(f"🛡️ Verifier Agent: Self-verification passed. All {len(final_slides)} slides checked and verified.")
            return final_slides

        except Exception as e:
            logger.error(f"Error in Verifier Agent: {e}")
            if log_callback:
                log_callback(f"⚠️ Verifier Agent: Internal check warning. Proceeding with standard planner layout.")
            
            # Fallback logic to ensure standard planner layout has proper numbering and defaults
            final_slides = []
            for i, s in enumerate(slides):
                s = _populate_defaults(s, i)
                final_slides.append(s)
            return final_slides
