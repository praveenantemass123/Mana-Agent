# Mana-Agent — Multi-Agent AI Research & Presentation Pipeline

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.35+-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Google GenAI](https://img.shields.io/badge/Google_GenAI-Gemini-4285F4?style=flat-square&logo=googlegemini&logoColor=white)](https://ai.google.dev/)

A human-in-the-loop **5-agent AI orchestration pipeline** that takes any topic, performs automated web research, synthesizes structured insights, plans & verifies a slide outline, and generates a formatted PowerPoint (`.pptx`) deck via a dark-mode Streamlit interface.

---

## Architecture & Agent Workflow

```text
User Topic
   │
   ▼
1. ResearcherAgent (agents/researcher.py)   ──► Live web search (DuckDuckGo / BeautifulSoup)
   │
   ▼
2. AnalystAgent (agents/analyst.py)         ──► Synthesizes & structures key insights
   │
   ▼
3. SlidePlannerAgent (agents/slide_planner.py) ──► Builds slide-by-slide outline (Human-in-the-Loop)
   │
   ▼
4. VerifierAgent (agents/verifier.py)       ──► Validates structure, consistency & completeness
   │
   ▼
5. PPTGeneratorAgent (agents/ppt_generator.py) ──► Exports final `.pptx` deck via `python-pptx`
```

---

## Repository Structure

```text
Mana-Agent/
├── app.py                   # Streamlit UI & live pipeline orchestrator
├── pipeline.py              # PresentationPipeline coordinating all 5 agents
├── config.py                # Gemini (google-genai) & DeepSeek model adapters
├── agents/
│   ├── researcher.py        # Web search & information extraction agent
│   ├── analyst.py           # Insight synthesis agent
│   ├── slide_planner.py     # Slide outline & content planning agent
│   ├── verifier.py          # Outline verification & quality-check agent
│   └── ppt_generator.py     # Automated PowerPoint (.pptx) builder
├── tools/
│   └── web_search.py        # DuckDuckGo search & scraping utilities
├── ai_learning_system/      # Supporting learning/adaptation modules
├── requirements.txt         # Python dependencies
└── .env.example             # API key environment template
```

---

## Quick Start

1. **Clone & install dependencies**
   ```bash
   git clone https://github.com/praveenantemass123/Mana-Agent.git
   cd Mana-Agent
   pip install -r requirements.txt
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Add your GEMINI_API_KEY in .env
   ```

3. **Run the Streamlit app**
   ```bash
   streamlit run app.py
   ```
