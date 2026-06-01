import os
import html
# pyrefly: ignore [missing-import]
import streamlit as st
import time
from dotenv import load_dotenv
import importlib
import tools.web_search
import agents.researcher
import agents.analyst
import agents.slide_planner
import agents.verifier
import agents.ppt_generator
import pipeline

# Reload every module from disk — prevents Streamlit from serving stale cached versions
importlib.reload(tools.web_search)
importlib.reload(agents.researcher)
importlib.reload(agents.analyst)
importlib.reload(agents.slide_planner)
importlib.reload(agents.verifier)
importlib.reload(agents.ppt_generator)
importlib.reload(pipeline)
from pipeline import PresentationPipeline

# Load environmental variables
load_dotenv()

# Streamlit Page Config - Premium dark theme widescreen layout
st.set_page_config(
    page_title="Mana Agent - Interactive PPTX Generator",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="collapsed"
)# Custom High-End Aesthetics: Sleek Dark Tech
st.html("""
<style>
    /* Base configurations */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&family=JetBrains+Mono:wght@400;700&display=swap');
    
    .stApp {
        background-color: #07080c;
        color: #d1d9e6;
        font-family: 'Outfit', sans-serif;
    }
    
    /* Header alignment and glowing typography */
    h1, h2, h3, h4, h5, h6 {
        font-family: 'Outfit', sans-serif;
        font-weight: 700 !important;
        color: #ffffff !important;
        letter-spacing: -0.5px;
    }
    
    .app-title {
        text-align: center;
        font-size: 2.8rem;
        background: linear-gradient(135deg, #ffffff 30%, #00e676 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-top: 1.5rem !important;
        margin-bottom: 0.1rem !important;
        text-shadow: 0 0 40px rgba(0, 230, 118, 0.15);
    }
    
    .app-subtitle {
        text-align: center;
        font-size: 0.95rem;
        color: #718096;
        letter-spacing: 3px;
        text-transform: uppercase;
        margin-bottom: 2.5rem !important;
    }
    
    /* Sleek container cards with micro-animations - styled via Streamlit native borders */
    div[data-testid="stVerticalBlockBorderWrapper"], .premium-card {
        background-color: #111420 !important;
        border: 1px solid #1e2436 !important;
        border-radius: 12px !important;
        padding: 2rem !important;
        margin-bottom: 1.5rem !important;
        transition: transform 0.3s ease, border-color 0.3s ease, box-shadow 0.3s ease !important;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.2) !important;
    }
    
    div[data-testid="stVerticalBlockBorderWrapper"]:hover, .premium-card:hover {
        transform: translateY(-2px) !important;
        border-color: #00e676 !important;
        box-shadow: 0 12px 40px rgba(0, 230, 118, 0.1) !important;
    }
    
    .slide-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        font-weight: bold;
        color: #00e676;
        background-color: rgba(0, 230, 118, 0.1);
        border: 1px solid rgba(0, 230, 118, 0.2);
        border-radius: 40px;
        margin-bottom: 1rem;
    }
    
    /* Code Operation Console */
    .console-wrapper {
        background-color: #050608;
        border: 1px solid #1a2233;
        border-radius: 8px;
        font-family: 'JetBrains Mono', monospace;
        padding: 1.2rem;
        color: #00e676;
        height: 250px;
        overflow-y: auto;
        font-size: 0.85rem;
        line-height: 1.5;
        box-shadow: inset 0 0 15px rgba(0, 0, 0, 0.7);
        margin-bottom: 2rem;
        white-space: pre-wrap;
    }
    
    /* Form input alignments */
    .stTextInput>div>div>input, .stTextArea>div>div>textarea {
        background-color: #0c0e16 !important;
        color: #ffffff !important;
        border: 1px solid #1e2436 !important;
        border-radius: 6px !important;
        font-size: 0.95rem !important;
    }
    
    .stTextInput>div>div>input:focus, .stTextArea>div>div>textarea:focus {
        border-color: #00e676 !important;
        box-shadow: 0 0 8px rgba(0, 230, 118, 0.2) !important;
    }
    
    /* Action Buttons */
    div.stButton > button {
        background: linear-gradient(135deg, #00c853 0%, #00e676 100%) !important;
        color: #07080c !important;
        font-family: 'Outfit', sans-serif !important;
        font-weight: 600 !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.75rem 2.5rem !important;
        font-size: 1rem !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
        box-shadow: 0 4px 20px rgba(0, 230, 118, 0.2) !important;
        width: 100%;
        margin-top: 1rem;
    }
    
    div.stButton > button:hover {
        transform: translateY(-2px) scale(1.01);
        box-shadow: 0 8px 30px rgba(0, 230, 118, 0.4) !important;
    }
 
    /* Muted secondary labels */
    .info-label {
        font-size: 0.85rem;
        color: #718096;
        margin-bottom: 0.4rem;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    
    /* Horizontal lines styling */
    hr {
        border: 0;
        height: 1px;
        background: linear-gradient(to right, transparent, #1e2436, transparent);
        margin: 2.5rem 0;
    }
    
    /* Progress spinner alignment */
    .stProgress>div>div>div>div {
        background-color: #00e676 !important;
    }
</style>
""")

# Initialize Session States
if "step" not in st.session_state:
    st.session_state.step = "input"
if "logs" not in st.session_state:
    st.session_state.logs = []
if "topic" not in st.session_state:
    st.session_state.topic = ""
if "slide_count" not in st.session_state:
    st.session_state.slide_count = 6
if "requirements" not in st.session_state:
    st.session_state.requirements = ""
if "slide_plan" not in st.session_state:
    st.session_state.slide_plan = None
if "pptx_path" not in st.session_state:
    st.session_state.pptx_path = None
if "sources" not in st.session_state:
    st.session_state.sources = []
if "regenerate_slide" not in st.session_state:
    st.session_state.regenerate_slide = None
if "edited_slides" not in st.session_state:
    st.session_state.edited_slides = {}
if "theme" not in st.session_state:
    st.session_state.theme = "Sleek Dark Tech"

def log_message(msg: str):
    """
    Appends execution message to terminal stream.
    """
    timestamp = time.strftime("%H:%M:%S")
    st.session_state.logs.append(f"[{timestamp}] {msg}")
    try:
        print(f"[{timestamp}] {msg}")
    except UnicodeEncodeError:
        try:
            print(f"[{timestamp}] {msg.encode('ascii', errors='replace').decode('ascii')}")
        except Exception:
            pass

# API Connection Setup
api_key = os.getenv("DEEPSEEK_API_KEY") or os.getenv("GEMINI_API_KEY")

# Application Header
st.markdown("<h1 class='app-title'>Mana Agent</h1>", unsafe_allow_html=True)
st.markdown("<p class='app-subtitle'>Research, Verify, and Draw Widescreen Presentations</p>", unsafe_allow_html=True)

# Screen 1: User Prompt Input & Initial Research
if st.session_state.step == "input":
    _, col_center, _ = st.columns([1, 2, 1])
    with col_center:
        with st.container(border=True):
            st.markdown("<h4 style='margin-bottom:1.2rem; margin-top:0;'>Design Your Presentation</h4>", unsafe_allow_html=True)

            topic_input = st.text_input(
                "Presentation Topic",
                placeholder="e.g., Impact of Quantum Computing on Cryptography",
                key="input_topic_field"
            )

            slide_count_input = st.number_input(
                "Number of Slides",
                min_value=3, max_value=15, value=6, step=1,
                help="Total content slides (a title slide is always added automatically)."
            )

            reqs_input = st.text_input(
                "Additional Requirements (optional)",
                placeholder="e.g., focus on real-world case studies, include market data…",
                key="input_reqs_field"
            )

            theme_choice = st.selectbox(
                "Presentation Theme / Visual Template",
                options=["Sleek Dark Tech", "Midnight Ocean", "Warm Editorial", "Corporate Clean"],
                index=0,
                help="Choose a visual design style for your slides."
            )

            if not api_key:
                st.error("🚨 API Key missing — configure GEMINI_API_KEY or DEEPSEEK_API_KEY in your `.env` file.")

            btn_active = bool(api_key and topic_input.strip())

            if st.button("Launch AI Research & Build Outline", disabled=not btn_active, use_container_width=True):
                st.session_state.topic = topic_input.strip()
                st.session_state.slide_count = int(slide_count_input)
                st.session_state.requirements = reqs_input.strip()
                st.session_state.theme = theme_choice
                st.session_state.step = "processing_outline"
                st.session_state.logs = []
                st.session_state.edited_slides = {}
                st.rerun()

# Screen 2: Processing Outline (Loading State)
elif st.session_state.step == "processing_outline":
    _, col_center, _ = st.columns([1, 4, 1])
    with col_center:
        st.markdown("<h3 style='text-align: center; margin-bottom: 0.5rem;'>AI Agent Research & Internal Verification Check</h3>", unsafe_allow_html=True)
        st.markdown(f"<p style='color: #718096; text-align: center; font-size: 0.9rem; margin-bottom: 2rem;'>Analyzing Topic: <b>{st.session_state.topic}</b> | Target Content Slides: <b>{st.session_state.slide_count}</b></p>", unsafe_allow_html=True)
        
        # Render structured thinking process steps
        step1_ph = st.empty()
        step2_ph = st.empty()
        step3_ph = st.empty()
        step4_ph = st.empty()
        
        # Initialize UI elements
        step1_ph.markdown("<div class='premium-card' style='border-left-color: #718096;'><b>Phase 1: Formulating Targeted Queries & Crawling the Web</b><br><span style='font-size: 0.85rem; color:#718096;'>Pending researcher initialization...</span></div>", unsafe_allow_html=True)
        step2_ph.markdown("<div class='premium-card' style='border-left-color: #718096;'><b>Phase 2: Analyzing Reference Sources & Synthesizing Core Facts</b><br><span style='font-size: 0.85rem; color:#718096;'>Waiting on research compilation...</span></div>", unsafe_allow_html=True)
        step3_ph.markdown("<div class='premium-card' style='border-left-color: #718096;'><b>Phase 3: Architecting Slide Outline & Specifying Layout Styles</b><br><span style='font-size: 0.85rem; color:#718096;'>Awaiting slide planning block...</span></div>", unsafe_allow_html=True)
        step4_ph.markdown("<div class='premium-card' style='border-left-color: #718096;'><b>Phase 4: Self-Verification QA Guard & Logical Correction Loop</b><br><span style='font-size: 0.85rem; color:#718096;'>Awaiting outline verification...</span></div>", unsafe_allow_html=True)
        
        # Terminal Operational logs under expandable console
        with st.expander("Show Detailed Operational Pipeline Logs", expanded=True):
            terminal_placeholder = st.empty()
        
        try:
            pipeline = PresentationPipeline(gemini_api_key=api_key)
            
            def stream_callback(msg):
                log_message(msg)
                # Update operational log block
                escaped_text = html.escape("\n".join(st.session_state.logs))
                terminal_placeholder.markdown(f"<div class='console-wrapper'>{escaped_text}</div>", unsafe_allow_html=True)
                
                # Dynamically update the visual progress steps based on log messages
                if "Researcher Agent:" in msg or "Searching:" in msg:
                    step1_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>Phase 1: Web Crawl & Scraping Active</b><br><span style='font-size: 0.85rem; color:#00e676;'>Formulating search terms and pulling pages from live sources...</span></div>", unsafe_allow_html=True)
                elif "Analyst Agent:" in msg:
                    step1_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>Phase 1: Web Crawl Complete</b><br><span style='font-size: 0.85rem; color:#718096;'>Web references successfully fetched.</span></div>", unsafe_allow_html=True)
                    step2_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>Phase 2: Analyzing & Synthesizing Core Facts</b><br><span style='font-size: 0.85rem; color:#00e676;'>Evaluating raw scrapes to compile high-quality report findings...</span></div>", unsafe_allow_html=True)
                elif "Slide Planner Agent:" in msg:
                    step2_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>Phase 2: Synthesis Complete</b><br><span style='font-size: 0.85rem; color:#718096;'>Synthesized structured knowledge outline prepared.</span></div>", unsafe_allow_html=True)
                    step3_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>Phase 3: Architecting Slide Outline & Specifying Layouts</b><br><span style='font-size: 0.85rem; color:#00e676;'>Transforming findings into structured slides templates...</span></div>", unsafe_allow_html=True)
                elif "Verifier Agent:" in msg:
                    step3_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>Phase 3: Architecting Complete</b><br><span style='font-size: 0.85rem; color:#718096;'>Planned draft slides structure built.</span></div>", unsafe_allow_html=True)
                    step4_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>Phase 4: Self-Verification QA Guard & Logical Correction Loop</b><br><span style='font-size: 0.85rem; color:#00e676;'>Executing VerifierAgent checks (Checking content quality, logic, slide count, and style requirements)...</span></div>", unsafe_allow_html=True)
            
            # Execute research + synthesis + outline + self-verification
            results = pipeline.generate_outline(
                topic=st.session_state.topic, 
                slide_count=st.session_state.slide_count,
                requirements=st.session_state.requirements,
                log_callback=stream_callback
            )
            
            # Final update steps prior to transition
            step4_ph.markdown("<div class='premium-card' style='border-left-color: #00e676;'><b>✅ Phase 4: Verification Check Complete</b><br><span style='font-size: 0.85rem; color:#00e676;'>Verified slides approved for user presentation preview!</span></div>", unsafe_allow_html=True)
            time.sleep(1.0)
            
            st.session_state.slide_plan = results.get("slide_plan")
            st.session_state.sources = results.get("sources", [])
            st.session_state.synthesized_report = results.get("analysis", {}).get("synthesized_report", "")
            st.session_state.step = "verify_outline"
            st.rerun()
            
        except Exception as e:
            log_message(f"❌ Error during outline generation: {str(e)}")
            escaped_text = html.escape("\n".join(st.session_state.logs))
            terminal_placeholder.markdown(f"<div class='console-wrapper'>{escaped_text}</div>", unsafe_allow_html=True)
            st.error(f"Outline generation failed: {str(e)}")
            if st.button("Return to Start"):
                st.session_state.step = "input"
                st.rerun()

# Screen 3: Human-in-the-Loop Verification & Edit Phase
elif st.session_state.step == "verify_outline":
    slides = st.session_state.slide_plan.get("slides", [])
    total = len(slides)
    
    st.markdown(
        f"<div style='text-align:center; margin-bottom:1.5rem;'>"
        f"<h3 style='margin:0;'>Review & Edit Slide Outline</h3>"
        f"<p style='color:#718096; font-size:0.88rem; margin-top:0.4rem;'>"
        f"Topic: <b>{st.session_state.topic}</b> &nbsp;|&nbsp; "
        f"<b>{total}</b> slides generated &nbsp;|&nbsp; Requested: <b>{st.session_state.slide_count}</b>"
        f"</p></div>",
        unsafe_allow_html=True
    )

    # Initialise edited_slides store from plan if not already set
    if not st.session_state.edited_slides:
        for s in slides:
            st.session_state.edited_slides[str(s.get("slide_number", 0))] = dict(s)

    for idx, slide in enumerate(slides):
        slide_num = slide.get("slide_number", idx + 1)
        key = str(slide_num)
        # Always work from the edited copy so user edits persist across reruns
        s = st.session_state.edited_slides.get(key, slide)
        layout_type = s.get("layout_type", "bullet_points")

        layout_icons = {
            "title_slide": "", "section_header": "",
            "bullet_points": "", "split_layout": "",
            "stats_callout": "", "conclusion": ""
        }
        icon = ""

        with st.container(border=True):
            st.markdown(
                f"<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:0.8rem;'>"
                f"<span class='slide-badge'>Slide {slide_num} &nbsp;·&nbsp; {layout_type.replace('_',' ').title()}</span>"
                f"</div>",
                unsafe_allow_html=True
            )

            # ── Row: title & subtitle edits ──────────────────────────────────
            c_title, c_sub = st.columns([1.5, 1])
            with c_title:
                new_title = st.text_input("Title", value=s.get("title", ""), key=f"ed_{slide_num}_title")
            with c_sub:
                new_sub = st.text_input("Subtitle / Tag", value=s.get("subtitle", ""), key=f"ed_{slide_num}_sub")

            # ── Layout-specific content fields ───────────────────────────────
            if layout_type == "stats_callout":
                cs, cl = st.columns([1, 2])
                with cs:
                    new_stat_num = st.text_input("Metric", value=s.get("stat_number", ""), key=f"ed_{slide_num}_sn")
                    new_stat_lbl = st.text_input("Metric Label", value=s.get("stat_label", ""), key=f"ed_{slide_num}_sl")
                with cl:
                    new_bullets_raw = st.text_area(
                        "Supporting Points (one per line)",
                        value="\n".join(s.get("bullet_points", [])),
                        height=120, key=f"ed_{slide_num}_bp"
                    )
                new_bullets = [b.strip() for b in new_bullets_raw.split("\n") if b.strip()]
                upd = {**s, "title": new_title, "subtitle": new_sub,
                       "stat_number": new_stat_num, "stat_label": new_stat_lbl, "bullet_points": new_bullets}

            elif layout_type == "split_layout":
                cl, cr = st.columns(2)
                with cl:
                    new_lt = st.text_input("Left Column Title", value=s.get("left_column_title", ""), key=f"ed_{slide_num}_lt")
                    new_lc_raw = st.text_area("Left Points", value="\n".join(s.get("left_column", [])),
                                               height=110, key=f"ed_{slide_num}_lc")
                with cr:
                    new_rt = st.text_input("Right Column Title", value=s.get("right_column_title", ""), key=f"ed_{slide_num}_rt")
                    new_rc_raw = st.text_area("Right Points", value="\n".join(s.get("right_column", [])),
                                               height=110, key=f"ed_{slide_num}_rc")
                upd = {**s, "title": new_title, "subtitle": new_sub,
                       "left_column_title": new_lt,
                       "left_column": [b.strip() for b in new_lc_raw.split("\n") if b.strip()],
                       "right_column_title": new_rt,
                       "right_column": [b.strip() for b in new_rc_raw.split("\n") if b.strip()]}

            else:  # bullet_points / title_slide / section_header / conclusion
                new_bullets_raw = st.text_area(
                    "Content Points (one per line)",
                    value="\n".join(s.get("bullet_points", [])),
                    height=130, key=f"ed_{slide_num}_bp"
                )
                upd = {**s, "title": new_title, "subtitle": new_sub,
                       "bullet_points": [b.strip() for b in new_bullets_raw.split("\n") if b.strip()]}

            # Notes (collapsible to keep UI clean)
            with st.expander("Speaker Notes", expanded=False):
                new_notes = st.text_area("", value=s.get("slide_notes", ""), height=80, key=f"ed_{slide_num}_notes")
                upd["slide_notes"] = new_notes

            # Persist edit back to session
            st.session_state.edited_slides[key] = upd

            # ── Per-slide Regenerate button ───────────────────────────────────
            if st.button(f"Regenerate Slide {slide_num}", key=f"regen_{slide_num}"):
                st.session_state.regenerate_slide = slide_num
                st.session_state.step = "regen_slide"
                st.rerun()

    st.markdown("---")

    # Flush edits into slide_plan before rendering
    st.session_state.slide_plan["slides"] = sorted(st.session_state.edited_slides.values(), key=lambda x: int(x.get("slide_number", 0)))

    btn_l, btn_r = st.columns([2, 1])
    with btn_l:
        if st.button("Approve & Render PowerPoint", key="approve_render"):
            st.session_state.step = "rendering_pptx"
            st.rerun()
    with btn_r:
        if st.button("Start Over", key="start_over"):
            for k in ["step", "slide_plan", "pptx_path", "logs", "edited_slides", "regenerate_slide"]:
                if k in st.session_state:
                    del st.session_state[k]
            st.rerun()

# Screen 3b: Per-Slide Regeneration
elif st.session_state.step == "regen_slide":
    target_slide_num = st.session_state.regenerate_slide
    st.markdown(f"<h3 style='text-align:center;'>Regenerating Slide {target_slide_num}...</h3>", unsafe_allow_html=True)
    spinner_ph = st.empty()
    spinner_ph.markdown("<div class='console-wrapper'>Asking AI to rewrite this slide with fresh content...</div>", unsafe_allow_html=True)

    try:
        from google import genai as _genai
        # pyrefly: ignore [missing-import]
        from google.genai import types as _types
        from config import get_gemini_client, PRIMARY_MODEL
        from agents.slide_planner import SlidePlanSchema, _populate_defaults
        import json as _json

        _client = get_gemini_client()
        current = st.session_state.edited_slides.get(str(target_slide_num), {})
        topic = st.session_state.topic
        layout = current.get("layout_type", "bullet_points")
        reqs = st.session_state.requirements
        report = st.session_state.get("synthesized_report", "")

        regen_prompt = f"""
        You are a Slide Content Specialist. Regenerate the content for slide {target_slide_num} of a presentation on "{topic}".
        Current layout type: "{layout}"
        Additional requirements: "{reqs if reqs else 'None'}"
        
        Use the following research report to extract and formulate factually rich, detailed content for this single slide.
        Do NOT use placeholder text or instructions to the user. Keep titles punchy (max 8 words). Keep bullet points detailed and informative (10-18 words each).
        
        ===== CONTEXT RESEARCH REPORT =====
        {report[:15000]}
        ==================================
        
        For layout_type: "{layout}":
        - If split_layout: left_column and right_column are required. bullet_points must be empty.
        - If stats_callout: stat_number (e.g. '85%' or '$2.1B') and stat_label are required.
        - If bullet_points or conclusion: bullet_points must contain 3-5 rich details.
        """

        from config import call_gemini_with_retry as _call_retry

        config = _types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=SlidePlanSchema,
            temperature=0.2,
        )

        resp = _call_retry(
            client=_client,
            model=PRIMARY_MODEL,
            contents=regen_prompt,
            config=config
        )
        new_slide = _json.loads(resp.text)
        new_slide["slide_number"] = target_slide_num
        new_slide["layout_type"] = layout  # maintain original layout
        
        # Apply defaults and validation
        new_slide = _populate_defaults(new_slide, target_slide_num - 1)
        
        st.session_state.edited_slides[str(target_slide_num)] = new_slide
        st.session_state.slide_plan["slides"] = sorted(st.session_state.edited_slides.values(), key=lambda x: int(x.get("slide_number", 0)))
        spinner_ph.markdown("<div class='console-wrapper' style='color:#00e676;'>Slide regenerated successfully!</div>", unsafe_allow_html=True)
        time.sleep(0.8)
    except Exception as e:
        spinner_ph.markdown(f"<div class='console-wrapper' style='color:#ff5252;'>Regeneration failed: {str(e)}</div>", unsafe_allow_html=True)
        time.sleep(1.5)

    st.session_state.step = "verify_outline"
    st.session_state.regenerate_slide = None
    st.rerun()

# Screen 4: Rendering PPTX
elif st.session_state.step == "rendering_pptx":
    _, col_center, _ = st.columns([1, 4, 1])
    with col_center:
        st.markdown(f"<h3 style='text-align: center;'>Compiling Premium {st.session_state.theme} Presentation</h3>", unsafe_allow_html=True)
        
        terminal_placeholder = st.empty()
        
        try:
            pipeline = PresentationPipeline(gemini_api_key=api_key)
            
            def stream_callback(msg):
                log_message(msg)
                escaped_text = html.escape("\n".join(st.session_state.logs))
                terminal_placeholder.markdown(f"<div class='console-wrapper'>{escaped_text}</div>", unsafe_allow_html=True)
                
            # Inject selected theme into slide plan
            st.session_state.slide_plan["theme"] = st.session_state.theme
            
            # Draw PPTX from final verified/edited outline
            pptx_path = pipeline.build_presentation(st.session_state.slide_plan, log_callback=stream_callback)
            
            st.session_state.pptx_path = pptx_path
            st.session_state.step = "done"
            st.balloons()
            st.rerun()
            
        except Exception as e:
            log_message(f"Error during PPTX drawing: {str(e)}")
            escaped_text = html.escape("\n".join(st.session_state.logs))
            terminal_placeholder.markdown(f"<div class='console-wrapper'>{escaped_text}</div>", unsafe_allow_html=True)
            st.error(f"PPTX assembly failed: {str(e)}")
            if st.button("Return to Outline Review"):
                st.session_state.step = "verify_outline"
                st.rerun()

elif st.session_state.step == "done":
    _, col_center, _ = st.columns([1, 4, 1])
    with col_center:
        with st.container(border=True):
            st.markdown(
                f"<div style='text-align: center;'>"
                f"<h4>Presentation Drafted Successfully!</h4>"
                f"<p style='color: #718096; margin-bottom: 2rem;'>Your 16:9 widescreen presentation has been compiled in standard {st.session_state.theme} styling.</p>"
                f"</div>",
                unsafe_allow_html=True
            )
            
            # Download handler
            pptx_path = st.session_state.pptx_path
            if pptx_path and os.path.exists(pptx_path):
                with open(pptx_path, "rb") as file:
                    file_bytes = file.read()
                    
                st.download_button(
                    label="Download PowerPoint File (.pptx)",
                    data=file_bytes,
                    file_name=os.path.basename(pptx_path),
                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation"
                )
                
            if st.button("Create Another Presentation"):
                st.session_state.step = "input"
                st.session_state.slide_plan = None
                st.session_state.pptx_path = None
                st.session_state.logs = []
                st.rerun()
            
            # Research sources log
            if st.session_state.sources:
                st.markdown("<h5 style='margin-top: 2rem;'>Scraped Reference Sources</h5>", unsafe_allow_html=True)
                for s in st.session_state.sources[:5]:
                    st.markdown(f"- <a href='{s.get('url')}' target='_blank' style='color: #00e676; text-decoration: none;'>{s.get('title')}</a>", unsafe_allow_html=True)
