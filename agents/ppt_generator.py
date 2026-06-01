"""
ppt_generator.py — Premium Sleek Dark Tech PPTX builder.

Core design decisions:
- Every text element uses a standalone textbox (not a shape's text frame),
  which allows auto-sizing and prevents invisible text clipping.
- Content areas are sized generously to handle long bullet text.
- Font sizes are calibrated so 5 bullets always fit within the content zone.
- All coordinates are measured in 13.333 × 7.5 inch widescreen canvas.
"""
import os
import logging
from typing import Dict, Any, List, Optional

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from lxml import etree

logger = logging.getLogger(__name__)

# ── Palette ───────────────────────────────────────────────────────────────────
BG       = RGBColor(10,  13,  20)   # near-black navy
CARD     = RGBColor(20,  25,  40)   # dark card surface
GREEN    = RGBColor(0,  230, 115)   # neon accent
WHITE    = RGBColor(255, 255, 255)
SILVER   = RGBColor(200, 208, 220)  # body text
STEEL    = RGBColor(120, 140, 165)  # muted label text

THEMES = {
    "Sleek Dark Tech": {
        "bg": RGBColor(10, 13, 20),
        "card": RGBColor(20, 25, 40),
        "accent": RGBColor(0, 230, 115),
        "text": RGBColor(255, 255, 255),
        "body": RGBColor(200, 208, 220),
        "muted": RGBColor(120, 140, 165),
        "fh": "Trebuchet MS",
        "fb": "Calibri"
    },
    "Midnight Ocean": {
        "bg": RGBColor(8, 15, 30),
        "card": RGBColor(15, 28, 54),
        "accent": RGBColor(0, 191, 255),
        "text": RGBColor(255, 255, 255),
        "body": RGBColor(210, 225, 245),
        "muted": RGBColor(110, 135, 175),
        "fh": "Arial Black",
        "fb": "Calibri"
    },
    "Warm Editorial": {
        "bg": RGBColor(248, 245, 238),
        "card": RGBColor(240, 233, 220),
        "accent": RGBColor(210, 85, 45),
        "text": RGBColor(30, 25, 20),
        "body": RGBColor(70, 60, 50),
        "muted": RGBColor(140, 120, 105),
        "fh": "Georgia",
        "fb": "Calibri"
    },
    "Corporate Clean": {
        "bg": RGBColor(242, 245, 248),
        "card": RGBColor(255, 255, 255),
        "accent": RGBColor(25, 95, 220),
        "text": RGBColor(20, 30, 48),
        "body": RGBColor(68, 78, 92),
        "muted": RGBColor(132, 142, 160),
        "fh": "Arial",
        "fb": "Arial"
    }
}

# ── Fonts ─────────────────────────────────────────────────────────────────────
FH = "Trebuchet MS"   # headings
FB = "Calibri"        # body

# ── Canvas ────────────────────────────────────────────────────────────────────
W = Inches(13.333)
H = Inches(7.5)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _rect(slide, left, top, width, height, fill: RGBColor,
          border: Optional[RGBColor] = None, border_pt: float = 0,
          rounded: bool = False) -> Any:
    """Draw a filled rectangle / rounded-rectangle shape."""
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, left, top, width, height)
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    return sh


def _textbox(slide, left, top, width, height) -> Any:
    """Add a plain textbox (no fill, no border, word-wrap on)."""
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    return tb


def _para(tf, text: str, font_name: str, size_pt: float, bold: bool,
          color: RGBColor, align=PP_ALIGN.LEFT,
          space_before: float = 0, space_after: float = 0,
          first: bool = False) -> Any:
    """Add (or reuse first) paragraph to a text frame and style it."""
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.text = text
    p.alignment = align
    p.space_before = Pt(space_before)
    p.space_after  = Pt(space_after)
    run = p.runs[0] if p.runs else p.add_run()
    run.text = text
    p.clear()          # clear any auto-text first
    run2 = p.add_run()
    run2.text = text
    run2.font.name  = font_name
    run2.font.size  = Pt(size_pt)
    run2.font.bold  = bold
    run2.font.color.rgb = color
    return p


def _add_para(tf, text: str, font_name: str, size_pt: float, bold: bool,
              color: RGBColor, align=PP_ALIGN.LEFT,
              space_before: float = 0, space_after: float = 8) -> Any:
    """Always appends a new paragraph."""
    p = tf.add_paragraph()
    p.alignment    = align
    p.space_before = Pt(space_before)
    p.space_after  = Pt(space_after)
    run = p.add_run()
    run.text = text
    run.font.name  = font_name
    run.font.size  = Pt(size_pt)
    run.font.bold  = bold
    run.font.color.rgb = color
    return p


def _write_textbox(slide, left, top, width, height,
                   lines: list) -> None:
    """
    lines = list of dicts:
      { text, font, size, bold, color, align, space_before, space_after }
    First line initialises the frame; subsequent lines add paragraphs.
    """
    tb = _textbox(slide, left, top, width, height)
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, ln in enumerate(lines):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.alignment    = ln.get("align", PP_ALIGN.LEFT)
        p.space_before = Pt(ln.get("space_before", 0))
        p.space_after  = Pt(ln.get("space_after",  6))
        r = p.add_run()
        r.text = ln["text"]
        r.font.name  = ln.get("font",  FB)
        r.font.size  = Pt(ln.get("size", 14))
        r.font.bold  = ln.get("bold",  False)
        r.font.color.rgb = ln.get("color", SILVER)


def _bullet_lines(bullets: List[str], font_size: float = 16,
                  gap: float = 10) -> list:
    """Convert a bullet list to _write_textbox line dicts."""
    return [
        {
            "text": f"•  {b}",
            "font": FB, "size": font_size, "bold": False,
            "color": SILVER, "space_after": gap,
        }
        for b in bullets if b.strip()
    ]


# ── Main Generator ────────────────────────────────────────────────────────────

class PPTGeneratorAgent:
    def __init__(self, output_dir: str = "outputs"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    # ── Public run ────────────────────────────────────────────────────────────

    def run(self, slide_data: Dict[str, Any], log_callback=None) -> str:
        # Rebind globals dynamically based on chosen theme
        theme_name = slide_data.get("theme", "Sleek Dark Tech")
        if theme_name in THEMES:
            t = THEMES[theme_name]
            global BG, CARD, GREEN, WHITE, SILVER, STEEL, FH, FB
            BG = t["bg"]
            CARD = t["card"]
            GREEN = t["accent"]
            WHITE = t["text"]
            SILVER = t["body"]
            STEEL = t["muted"]
            FH = t["fh"]
            FB = t["fb"]

        if log_callback:
            log_callback(f"[Theme] PPT Generator: Building presentation using '{theme_name}' theme...")

        topic      = slide_data.get("topic", "Presentation")
        slides_lst = slide_data.get("slides", [])

        prs = Presentation()
        prs.slide_width  = W
        prs.slide_height = H
        blank = prs.slide_layouts[6]

        builders = {
            "title_slide":   self._title_slide,
            "section_header":self._section_header,
            "bullet_points": self._bullet_slide,
            "split_layout":  self._split_slide,
            "stats_callout": self._stats_slide,
            "conclusion":    self._conclusion_slide,
        }

        for info in slides_lst:
            slide = prs.slides.add_slide(blank)
            self._bg(slide)
            notes = info.get("slide_notes", "")
            if notes:
                slide.notes_slide.notes_text_frame.text = notes

            lt = info.get("layout_type", "bullet_points")
            fn = builders.get(lt, self._bullet_slide)

            try:
                fn(slide, info)
            except Exception as e:
                logger.error(f"Slide build error [{lt}]: {e}")
                self._bullet_slide(slide, info)   # graceful fallback

        safe_name = "".join(c if c.isalnum() or c in " _-" else "_"
                            for c in topic)[:40].strip()
        filename = f"{safe_name.lower().replace(' ', '_')}_presentation.pptx"
        out_path = os.path.join(self.output_dir, filename)
        prs.save(out_path)

        if log_callback:
            log_callback(f"[Saved] Presentation written to: {out_path}")
        return out_path

    # ── Background ────────────────────────────────────────────────────────────

    def _bg(self, slide):
        _rect(slide, 0, 0, W, H, BG)

    # ── Shared header (title + accent stripe) ────────────────────────────────

    def _header(self, slide, title: str, subtitle: str = "") -> float:
        """
        Draws the left accent stripe + title row.
        Returns the Y coordinate where content should start.
        """
        stripe_h = Inches(0.9)
        _rect(slide, Inches(0.55), Inches(0.45), Inches(0.07), stripe_h, GREEN)

        # Subtitle tag above title
        y = Inches(0.42)
        if subtitle:
            _write_textbox(slide, Inches(0.82), y, Inches(11.8), Inches(0.35), [
                {"text": subtitle.upper(), "font": FH, "size": 10.5,
                 "bold": True, "color": STEEL, "space_after": 0},
            ])
            y += Inches(0.32)

        # Main title
        _write_textbox(slide, Inches(0.82), y, Inches(11.8), Inches(0.7), [
            {"text": title, "font": FH, "size": 26, "bold": True,
             "color": WHITE, "space_after": 0},
        ])

        # Thin separator line
        _rect(slide, Inches(0.55), Inches(1.5), Inches(12.2), Inches(0.025), GREEN)

        return Inches(1.65)   # content starts here

    # ── Layout builders ───────────────────────────────────────────────────────

    def _title_slide(self, slide, info: dict):
        title    = info.get("title", "")
        subtitle = info.get("subtitle", "")

        # Decorative left accent bar
        _rect(slide, Inches(0.55), Inches(1.8), Inches(0.12), Inches(4.0), GREEN)

        # Green label
        _write_textbox(slide, Inches(0.95), Inches(2.0), Inches(11.5), Inches(0.4), [
            {"text": "MANA AGENT  ·  AI-POWERED RESEARCH", "font": FH,
             "size": 11, "bold": True, "color": GREEN, "space_after": 0},
        ])

        # Big title — allow up to 2 lines
        _write_textbox(slide, Inches(0.95), Inches(2.55), Inches(11.5), Inches(1.8), [
            {"text": title, "font": FH, "size": 44, "bold": True,
             "color": WHITE, "space_after": 0},
        ])

        # Subtitle
        if subtitle:
            _write_textbox(slide, Inches(0.95), Inches(4.55), Inches(11.5), Inches(0.6), [
                {"text": subtitle, "font": FB, "size": 18, "bold": False,
                 "color": SILVER, "space_after": 0},
            ])

        # Bottom neon bar
        _rect(slide, Inches(0.95), Inches(6.15), Inches(3.5), Inches(0.055), GREEN)

    # ─────────────────────────────────────────────────────────────────────────

    def _section_header(self, slide, info: dict):
        title    = info.get("title", "")
        subtitle = info.get("subtitle", "")

        # Central banner card
        _rect(slide, Inches(1.2), Inches(2.2), Inches(10.9), Inches(3.0),
              CARD, GREEN, 1.2, rounded=True)

        lines = []
        if subtitle:
            lines.append({"text": subtitle.upper(), "font": FH, "size": 12,
                          "bold": True, "color": GREEN, "align": PP_ALIGN.CENTER,
                          "space_after": 14})
        lines.append({"text": title, "font": FH, "size": 34, "bold": True,
                      "color": WHITE, "align": PP_ALIGN.CENTER, "space_after": 0})

        _write_textbox(slide, Inches(1.4), Inches(2.8), Inches(10.5), Inches(2.0), lines)

    # ─────────────────────────────────────────────────────────────────────────

    def _bullet_slide(self, slide, info: dict):
        title   = info.get("title", "")
        sub     = info.get("subtitle", "")
        bullets = [b for b in info.get("bullet_points", []) if b.strip()]
        content_y = self._header(slide, title, sub)

        # Limit to 6 bullets to prevent overflow
        bullets = bullets[:6]
        if not bullets:
            bullets = ["Content for this slide is being prepared."]

        # Scale font size down if many bullets
        fs = 17 if len(bullets) <= 4 else (15 if len(bullets) == 5 else 14)
        gap = 12 if len(bullets) <= 4 else 8

        available_h = H - content_y - Inches(0.3)
        _write_textbox(slide, Inches(0.85), content_y,
                       Inches(11.6), available_h,
                       _bullet_lines(bullets, font_size=fs, gap=gap))

    # ─────────────────────────────────────────────────────────────────────────

    def _split_slide(self, slide, info: dict):
        title  = info.get("title", "")
        sub    = info.get("subtitle", "")
        lt     = info.get("left_column_title",  "Pillar A")
        lb     = [b for b in info.get("left_column",  []) if b.strip()]
        rt     = info.get("right_column_title", "Pillar B")
        rb     = [b for b in info.get("right_column", []) if b.strip()]

        # Auto-balance if one side empty
        if lb and not rb:
            mid = (len(lb) + 1) // 2
            lb, rb = lb[:mid], lb[mid:] or ["Supporting context."]
        elif rb and not lb:
            mid = (len(rb) + 1) // 2
            lb, rb = rb[:mid], rb[mid:] or ["Supporting context."]
        elif not lb and not rb:
            bp = [b for b in info.get("bullet_points", []) if b.strip()]
            if bp:
                mid = (len(bp) + 1) // 2
                lb, rb = bp[:mid], bp[mid:]
            else:
                lb = rb = ["Content to be provided."]

        content_y = self._header(slide, title, sub)
        card_w    = Inches(5.8)
        card_h    = H - content_y - Inches(0.25)
        gap       = Inches(0.37)

        # Cap bullets to avoid card overflow
        lb = lb[:5];  rb = rb[:5]
        fs = 13 if max(len(lb), len(rb)) >= 4 else 14

        for i, (col_title, col_bullets, x_pos, title_color) in enumerate([
            (lt, lb, Inches(0.55),  GREEN),
            (rt, rb, Inches(0.55) + card_w + gap, WHITE),
        ]):
            # Card background
            _rect(slide, x_pos, content_y, card_w, card_h,
                  CARD, GREEN, 1.2, rounded=True)

            # Column title inside card (as separate textbox for reliable rendering)
            _write_textbox(slide, x_pos + Inches(0.28), content_y + Inches(0.2),
                           card_w - Inches(0.56), Inches(0.45), [
                {"text": col_title or f"Pillar {chr(65+i)}",
                 "font": FH, "size": 16, "bold": True,
                 "color": title_color, "space_after": 0},
            ])

            # Thin sub-divider
            _rect(slide,
                  x_pos + Inches(0.28),
                  content_y + Inches(0.72),
                  card_w - Inches(0.56),
                  Inches(0.018), GREEN)

            # Bullets
            _write_textbox(slide,
                           x_pos + Inches(0.28),
                           content_y + Inches(0.82),
                           card_w - Inches(0.56),
                           card_h - Inches(1.1),
                           _bullet_lines(col_bullets, font_size=fs, gap=8))

    # ─────────────────────────────────────────────────────────────────────────

    def _stats_slide(self, slide, info: dict):
        title      = info.get("title", "")
        sub        = info.get("subtitle", "")
        stat_num   = info.get("stat_number", "—")
        stat_lbl   = info.get("stat_label",  "Key Metric")
        bullets    = [b for b in info.get("bullet_points", []) if b.strip()][:5]

        content_y  = self._header(slide, title, sub)
        card_h     = H - content_y - Inches(0.25)
        stat_w     = Inches(4.2)
        body_w     = Inches(8.0)
        body_x     = Inches(0.55) + stat_w + Inches(0.38)

        # Stat card (left)
        _rect(slide, Inches(0.55), content_y, stat_w, card_h,
              CARD, GREEN, 1.8, rounded=True)

        # Big number — vertically centred inside card
        num_y = content_y + (card_h / 2) - Inches(0.8)
        _write_textbox(slide, Inches(0.55), num_y, stat_w, Inches(1.1), [
            {"text": stat_num, "font": FH, "size": 62, "bold": True,
             "color": GREEN, "align": PP_ALIGN.CENTER, "space_after": 0},
        ])
        _write_textbox(slide, Inches(0.55), num_y + Inches(1.15),
                       stat_w, Inches(0.55), [
            {"text": stat_lbl, "font": FB, "size": 15, "bold": True,
             "color": WHITE, "align": PP_ALIGN.CENTER, "space_after": 0},
        ])

        # Evidence panel (right)
        _write_textbox(slide, body_x, content_y, body_w, Inches(0.38), [
            {"text": "EVIDENCE & CONTEXT", "font": FH, "size": 11.5,
             "bold": True, "color": STEEL, "space_after": 0},
        ])
        _rect(slide, body_x, content_y + Inches(0.42), body_w, Inches(0.02), GREEN)

        fs = 15 if len(bullets) <= 4 else 13
        _write_textbox(slide, body_x, content_y + Inches(0.52),
                       body_w, card_h - Inches(0.6),
                       _bullet_lines(bullets or ["Key supporting evidence."],
                                     font_size=fs, gap=10))

    # ─────────────────────────────────────────────────────────────────────────

    def _conclusion_slide(self, slide, info: dict):
        title   = info.get("title", "")
        sub     = info.get("subtitle", "")
        bullets = [b for b in info.get("bullet_points", []) if b.strip()][:6]

        content_y = self._header(slide, title, sub)
        card_h    = H - content_y - Inches(0.25)

        # Full-width conclusion card
        _rect(slide, Inches(0.55), content_y, Inches(12.23), card_h,
              CARD, GREEN, 1.2, rounded=True)

        # Section label
        _write_textbox(slide, Inches(0.9), content_y + Inches(0.22),
                       Inches(11.5), Inches(0.38), [
            {"text": "KEY TAKEAWAYS & NEXT STEPS", "font": FH, "size": 12,
             "bold": True, "color": GREEN, "space_after": 0},
        ])
        _rect(slide, Inches(0.9), content_y + Inches(0.65),
              Inches(11.5), Inches(0.02), STEEL)

        fs = 16 if len(bullets) <= 4 else 14
        _write_textbox(slide, Inches(0.9), content_y + Inches(0.75),
                       Inches(11.5), card_h - Inches(1.0),
                       _bullet_lines(bullets or ["Conclusion coming soon."],
                                     font_size=fs, gap=10))
