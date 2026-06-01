# AI-Powered Research to Presentation Agent

> [!NOTE]
> **Project Status: COMPLETED**
> This project has been successfully initialized under a Python 3.12.3 virtual environment (`.venv`) with a fully functional agentic workflow utilizing the `google-genai` SDK and a premium Sleek Dark Tech Streamlit UI.

## Project Goal

Build an Agentic AI system that:

1. Accepts a topic from a user.
2. Researches the topic from multiple sources.
3. Extracts and organizes key information.
4. Creates a structured presentation outline.
5. Designs slides automatically.
6. Generates a professional `.pptx` file.

---

# System Workflow

```text
User Topic
    ↓
Research Agent
    ↓
Information Gathering
    ↓
Analysis Agent
    ↓
Content Structuring
    ↓
Slide Planner Agent
    ↓
Presentation Design Agent
    ↓
PPT Generator Agent
    ↓
Final PPTX File
```

---

# Recommended Folder Structure

```text
presentation-agent/
│
├── agents/
│   ├── researcher.py
│   ├── analyst.py
│   ├── slide_planner.py
│   ├── designer.py
│   └── ppt_generator.py
│
├── tools/
│   ├── web_search.py
│   ├── scraper.py
│   ├── image_search.py
│   └── citation_manager.py
│
├── memory/
│   ├── session_memory.py
│   └── vector_store.py
│
├── templates/
│   ├── corporate_theme.pptx
│   ├── education_theme.pptx
│   └── startup_theme.pptx
│
├── workflows/
│   └── presentation_pipeline.py
│
├── outputs/
│
├── config/
│
└── main.py
```

---

# Agent Breakdown

## 1. Research Agent

### Responsibility
Collect information from the web and other sources.

### Input
Topic provided by user.

### Output
Raw documents, articles, reports, and references.

### Future Features
- Search APIs
- Web scraping
- Academic paper retrieval

---

## 2. Analysis Agent

### Responsibility
Transform raw information into structured knowledge.

### Tasks
- Summarization
- Fact extraction
- Key statistics extraction
- Case study identification

### Output
Clean research summary.

---

## 3. Slide Planner Agent

### Responsibility
Convert research into a presentation structure.

### Example

```text
Slide 1  Title
Slide 2  Introduction
Slide 3  Background
Slide 4  Core Concepts
Slide 5  Applications
Slide 6  Challenges
Slide 7  Future Scope
Slide 8  Conclusion
```

---

## 4. Designer Agent

### Responsibility
Select visual style.

### Tasks
- Theme selection
- Color palette
- Font selection
- Layout selection
- Image placement

### Output
Design instructions for each slide.

---

## 5. PPT Generator Agent

### Responsibility
Generate the final PowerPoint presentation.

### Technology
- python-pptx

### Output
Professional `.pptx` file.

---

# Development Roadmap

## Phase 1: Research Engine

### Objectives

- Topic input
- Information gathering
- Research summarization

### Deliverable

```text
Topic → Research → Summary
```

---

## Phase 2: Presentation Planning

### Objectives

- Generate slide outline
- Organize sections
- Create speaker flow

### Deliverable

```text
Summary → Slide Outline
```

---

## Phase 3: PPT Generation

### Objectives

- Create slides automatically
- Insert content
- Export pptx

### Deliverable

```text
Outline → PowerPoint File
```

---

## Phase 4: Design Automation

### Objectives

- Themes
- Images
- Icons
- Charts
- Layout optimization

### Deliverable

```text
Professional Presentation
```

---

# MVP Scope

Version 1 should only do:

```text
Topic Input
    ↓
Research
    ↓
Summary
    ↓
Slide Outline
    ↓
PowerPoint Generation
```

Do not build:
- Multi-agent communication
- Advanced memory systems
- Autonomous loops
- Vector databases

until the MVP works reliably.

---

# Success Criteria

The system is successful if it can:

- Accept any topic.
- Produce accurate research.
- Create a logical slide structure.
- Generate a professional presentation.
- Export a valid `.pptx` file automatically.
