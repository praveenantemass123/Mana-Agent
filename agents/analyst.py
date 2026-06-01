import logging
from typing import Dict, Any
from google import genai
from config import call_gemini_with_retry, PRIMARY_MODEL

logger = logging.getLogger(__name__)

# Max chars to feed into one LLM call to stay within token limits
_MAX_CONTEXT_CHARS = 28_000


class AnalystAgent:
    def __init__(self, client: genai.Client, model: str = PRIMARY_MODEL):
        self.client = client
        self.model = model

    def run(self, research_data: Dict[str, Any], log_callback=None) -> Dict[str, Any]:
        """
        Phase 2 – Analysis:
          1. Concatenates the scraped-page chunks (RAG context).
          2. Falls back to search snippets if chunks are too sparse.
          3. Sends context to the LLM and asks for a structured research report.
        """
        if log_callback:
            log_callback("Analyst Agent: Synthesizing scraped chunks into a research report…")

        topic = research_data.get("topic", "")
        chunks: list = research_data.get("chunks", [])
        snippets: str = research_data.get("search_snippets", "")

        # ── Build context block ─────────────────────────────────────────────
        if chunks:
            raw_context = "\n\n---\n\n".join(chunks)
            if log_callback:
                log_callback(f"   📚 Using {len(chunks)} content chunks from scraped pages.")
        else:
            raw_context = snippets
            if log_callback:
                log_callback("   ⚠️ No scraped chunks available — using search snippets as fallback.")

        # Trim to token-safe length
        context = raw_context[:_MAX_CONTEXT_CHARS]

        prompt = f"""
You are an elite research analyst. Your task is to produce a thorough, factually precise
research report on the topic: "{topic}".

Below is raw content scraped from multiple authoritative web pages about this topic.
Use ONLY this content — do not hallucinate or add unsupported facts.

===== RAW WEB CONTENT =====
{context}
===========================

Write a structured report with these exact sections:

## 1. Executive Summary
2-3 concise sentences capturing the essence of the topic.

## 2. Background & Core Concepts
Fundamental ideas, definitions, and history.

## 3. Key Mechanisms / How It Works
Technical or operational breakdown of the main components.

## 4. Real-World Applications & Examples
Concrete industries, products, or use-cases.

## 5. Key Statistics & Figures
At least 4 specific numbers, percentages, or data points extracted from the content.

## 6. Challenges & Risks
Blockers, ethical concerns, technical limitations.

## 7. Future Outlook & Trends
Where this is heading over the next 3–5 years.

Be factual, avoid filler. Use only information present in the provided content.
"""
        try:
            resp = call_gemini_with_retry(
                client=self.client,
                model=self.model,
                contents=prompt
            )
            report = resp.text
            if log_callback:
                log_callback("✅ Analyst Agent: Research report compiled successfully.")
        except Exception as e:
            logger.error(f"Analyst error: {e}")
            report = f"# Research Report: {topic}\n\nSynthesis failed: {e}"
            if log_callback:
                log_callback(f"⚠️ Analyst Agent: Error — {e}")

        return {
            "topic": topic,
            "synthesized_report": report,
            "sources": research_data.get("sources", []),
        }
