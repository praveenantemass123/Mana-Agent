import os
import logging
from typing import Dict, Any, Callable
from config import get_gemini_client, PRIMARY_MODEL
from agents.researcher import ResearcherAgent
from agents.analyst import AnalystAgent
from agents.slide_planner import SlidePlannerAgent
from agents.verifier import VerifierAgent
from agents.ppt_generator import PPTGeneratorAgent

logger = logging.getLogger(__name__)

class PresentationPipeline:
    def __init__(self, gemini_api_key: str = None, model: str = PRIMARY_MODEL):
        """
        Initializes the full Agentic Presentation Pipeline with Human-in-the-Loop steps.
        """
        if gemini_api_key:
            os.environ["GEMINI_API_KEY"] = gemini_api_key
            
        self.client = get_gemini_client()
        self.model = model
        
        # Instantiate agents
        self.researcher = ResearcherAgent(self.client, model=self.model)
        self.analyst = AnalystAgent(self.client, model=self.model)
        self.planner = SlidePlannerAgent(self.client, model=self.model)
        self.verifier = VerifierAgent(self.client, model=self.model)
        self.generator = PPTGeneratorAgent(output_dir="outputs")

    def generate_outline(self, topic: str, slide_count: int = 6, requirements: str = "", log_callback: Callable[[str], None] = None) -> Dict[str, Any]:
        """
        Step 1: Gathers research, synthesizes, and compiles/verifies a slides plan.
        """
        if log_callback:
            log_callback("🚀 Phase 1: Research, Analysis & Outline Generation Initiated.")

        # Step A: Web Research
        research_results = self.researcher.run(topic, log_callback=log_callback)
        
        # Step B: Information Synthesis
        analysis_results = self.analyst.run(research_results, log_callback=log_callback)
        
        # Step C: Slide Planning
        slide_plan = self.planner.run(analysis_results, target_slides=slide_count, additional_requirements=requirements, log_callback=log_callback)
        
        # Step D: Self-Verification Check
        verified_slides = self.verifier.run(
            slide_plan,
            synthesized_report=analysis_results.get("synthesized_report", ""),
            target_slides=slide_count,
            additional_requirements=requirements,
            log_callback=log_callback
        )
        
        slide_plan["slides"] = verified_slides
        
        return {
            "topic": topic,
            "research": research_results,
            "analysis": analysis_results,
            "slide_plan": slide_plan,
            "sources": research_results.get("sources", [])
        }

    def build_presentation(self, slide_plan: Dict[str, Any], log_callback: Callable[[str], None] = None) -> str:
        """
        Step 2: Builds the actual PPTX file using the finalized slide plan.
        """
        if log_callback:
            log_callback("🚀 Phase 2: Drawing & Compiling PowerPoint slides...")
            
        pptx_path = self.generator.run(slide_plan, log_callback=log_callback)
        
        if log_callback:
            log_callback("🎉 Widescreen presentation successfully compiled & ready for delivery!")
            
        return pptx_path
