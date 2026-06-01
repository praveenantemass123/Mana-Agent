import logging
from typing import Dict, Any, List
from google import genai
# pyrefly: ignore [missing-import]
from google.genai import types
from config import call_gemini_with_retry, PRIMARY_MODEL

logger = logging.getLogger(__name__)


class ResearcherAgent:
    def __init__(self, client: genai.Client, model: str = PRIMARY_MODEL):
        self.client = client
        self.model = model

    def run(self, topic: str, log_callback=None) -> Dict[str, Any]:
        """
        Phase 1 – Research:
          1. Use Gemini with Google Search Grounding to perform deep research.
          2. Extract the grounded research text and source URLs.
          3. Return structured research package for the Analyst.
        """
        if log_callback:
            log_callback("💡 Researcher Agent: Initializing Google Search grounding...")

        # ── DeepSeek compatibility branch ────────────────────────────────────
        if hasattr(self.client, "is_deepseek") and self.client.is_deepseek:
            if log_callback:
                log_callback("💡 Researcher Agent: Formulating search queries via DeepSeek...")
                
            q_prompt = f"""
            Given the topic: "{topic}", generate EXACTLY 4 highly targeted search queries.
            Each query must be very concise (3 to 5 keywords). Do not write sentences.
            Format your response as a simple JSON array of strings, e.g. ["query1", "query2", "query3", "query4"].
            Do not include markdown formatting or backticks.
            """
            
            import json
            from tools.web_search import build_research_context
            
            try:
                resp = call_gemini_with_retry(
                    client=self.client,
                    model="deepseek-chat",
                    contents=q_prompt
                )
                clean = resp.text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
                queries = json.loads(clean)
                if not isinstance(queries, list):
                    raise ValueError("Not a list")
                queries = [str(q) for q in queries[:4]]
            except Exception as e:
                logger.warning(f"DeepSeek query generation failed ({e}), using fallback queries.")
                queries = [
                    topic,
                    f"{topic} key concepts and mechanisms",
                    f"{topic} real-world applications examples",
                    f"{topic} statistics challenges future outlook",
                ]

            if log_callback:
                for q in queries:
                    log_callback(f"   › {q}")

            research_data = build_research_context(
                topic=topic,
                queries=queries,
                top_pages=4,
                chunk_size=1200,
                log_callback=log_callback,
            )
            return research_data

        # ── Gemini native grounding branch ───────────────────────────────────
        prompt = f"""
        Perform a thorough, comprehensive search and compile a detailed factual report on the topic: "{topic}".
        Your report must cover:
        1. Core definition, history, and foundational concepts.
        2. Key mechanisms, systems, workflows, and how it works.
        3. Real-world applications, use cases, industry examples, and case studies.
        4. Specific statistical data points, current trends, challenges, and future outlook.
        
        Include real numbers, dates, figures, names, and concrete details. Do not use generic placeholders.
        """
        
        sources = []
        chunks = []
        search_snippets = ""
        
        try:
            config = types.GenerateContentConfig(
                tools=[{"google_search": {}}],
                temperature=0.2,
            )
            if log_callback:
                log_callback(f"🔍 Executing Google Search grounding for: \"{topic}\"")
                
            resp = call_gemini_with_retry(
                client=self.client,
                model=self.model,
                contents=prompt,
                config=config
            )
            
            research_text = resp.text
            
            # Extract sources from grounding metadata
            seen = set()
            metadata = None
            if hasattr(resp, "candidates") and resp.candidates:
                candidate = resp.candidates[0]
                if hasattr(candidate, "grounding_metadata") and candidate.grounding_metadata:
                    metadata = candidate.grounding_metadata
                    
            if metadata and hasattr(metadata, "grounding_chunks") and metadata.grounding_chunks:
                for chunk in metadata.grounding_chunks:
                    if hasattr(chunk, "web") and chunk.web and hasattr(chunk.web, "uri") and chunk.web.uri:
                        uri = chunk.web.uri
                        title = getattr(chunk.web, "title", "Web Source") or "Web Source"
                        if uri not in seen:
                            seen.add(uri)
                            sources.append({"title": title, "url": uri})
                            
            if log_callback:
                log_callback(f"✅ Google Search complete — Retrieved {len(sources)} verified source reference links.")
                for s in sources[:5]:
                    log_callback(f"   › Reference: {s['title']} ({s['url'][:60]}...)")
            
            # Segment the research report into overlapping chunks for Analyst synthesis
            chunk_size = 1500
            overlap = 200
            start = 0
            while start < len(research_text):
                end = start + chunk_size
                chunk = research_text[start:end]
                chunks.append(chunk)
                start += chunk_size - overlap
                
            search_snippets = research_text
            
        except Exception as e:
            logger.error(f"Researcher grounding failed: {e}")
            if log_callback:
                log_callback(f"⚠️ Google Search grounding failed: {e}. Falling back to standard generation.")
            # Fallback
            research_text = f"Research synthesis for {topic}."
            chunks = [research_text]
            sources = []
            
        return {
            "topic": topic,
            "sources": sources,
            "chunks": chunks,
            "search_snippets": search_snippets,
        }
