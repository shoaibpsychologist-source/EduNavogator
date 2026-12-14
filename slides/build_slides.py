"""Build EduNavigator_PK_Final.pptx (exactly 10 slides) and SLIDE_TEXT.md.

  python slides/build_slides.py            # writes slides/EduNavigator_PK_Final.pptx
  python slides/build_slides.py --text     # also (re)writes slides/SLIDE_TEXT.md

Inputs:
  results/results.json  -> fills {{RESULT_xxx}} tokens ONLY if meta.mode == "live"
  results/chart_*.png   -> inserted on slide 7 only if results are live
  slides/screenshots/success.png, failure.png -> inserted on slide 9 if present
  TEAM / LINKS below    -> edit before building (names appear on slide 1 only)

Rules enforced: 10 slides, every text run >= 24 pt, speaker notes on every slide.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))
from make_readme_table import is_live, load_results, token_values  # noqa: E402

OUT_PPTX = ROOT / "slides" / "EduNavigator_PK_Final.pptx"
OUT_TEXT = ROOT / "slides" / "SLIDE_TEXT.md"
SHOTS = ROOT / "slides" / "screenshots"
RESULTS = ROOT / "results"

# ---------------------------------------------------------------- edit these
TEAM = ["[Name 1] - [Reg No]", "[Name 2] - [Reg No]", "[Name 3] - [Reg No]"]
DATE = "15 December 2026"
GITHUB = "[https://github.com/USER/edunavigator-pk]"
YOUTUBE = "[to be added after upload]"

# ---------------------------------------------------------------- design
NAVY = RGBColor(0x14, 0x2B, 0x45)
TEAL = RGBColor(0x1F, 0x6F, 0x8B)
GREY = RGBColor(0x5F, 0x6B, 0x7A)
LIGHT = RGBColor(0xEE, 0xF3, 0xF6)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xA9, 0x32, 0x26)
FONT = "Calibri"
MIN_PT = 24
TITLE_PT = 36
BODY_PT = 24

# ---------------------------------------------------------------- content
SLIDES = [
    {
        "title": "EduNavigator PK",
        "kind": "title",
        "body": [
            "A Metacognitive, Roman Urdu-Aware Conversational Career Counselor for Pakistani Students",
        ],
        "notes": (
            "SPEAKER 1: Assalam-o-alaikum. We are presenting EduNavigator PK, a career counselor for "
            "Pakistani Matric, O-Level, Intermediate and A-Level students. It asks questions before it "
            "advises, understands Roman Urdu spelling variation, grounds its answers in a sourced "
            "knowledge base and never invents merit or fee figures. The GitHub repository and the video "
            "links are on this slide."
        ),
    },
    {
        "title": "Problem: counseling that does not fit Pakistan",
        "kind": "three_boxes",
        "boxes": [
            ("Who", ["Students: Matric, O-Level, Inter, A-Level", "Parents", "Schools"]),
            ("Gap", ["LLMs default to SAT / GPA", "Miss FSc, ICS, MDCAT, NET, LAT", "Weak on Roman Urdu: samjh / samaj"]),
            ("Why it matters", ["Peer and family pressure", "Field mismatch", "Anxiety, dropout"]),
        ],
        "footer": "Need for local career guidance: Keshf & Khanum (2021)",
        "notes": (
            "SPEAKER 1: Most students choose a group after Matric with little personal guidance. "
            "Decisions follow peers and family, which leads to mismatch, stress and dropout, as reported "
            "by Keshf and Khanum, 2021. Generic chatbots do not know FSc groups, MDCAT or HEC recognition, "
            "they assume American structures, and they struggle with informal Roman Urdu spelling. They "
            "also state merit and fee figures that change every year."
        ),
    },
    {
        "title": "Related work and our baselines",
        "kind": "table",
        "table": [
            ["Approach", "Strength", "Gap"],
            ["Generic LLM chat", "Fluent, available", "Western defaults, invents figures"],
            ["Rule-based career tests", "Consistent", "No dialogue, no local paths"],
            ["Western psychometric tools (RIASEC)", "Validated theory", "Not localized, not conversational"],
        ],
        "footer": "B0 plain Gemini | B1 + prompt | B2 + normalization | FULL",
        "credit": "RIASEC: Holland (1997)",
        "notes": (
            "SPEAKER 2: We compare against three kinds of existing help. Generic LLM chat is fluent but not "
            "local. Rule-based career tests are consistent but cannot hold a conversation. Holland's RIASEC "
            "inventories are well founded but built for Western contexts. To measure what each of our parts "
            "adds, we use baselines: B0 is Gemini with no system prompt, B1 adds our Socratic prompt, B2 adds "
            "Roman Urdu normalization, and FULL adds retrieval and guardrails."
        ),
    },
    {
        "title": "Data",
        "kind": "two_col",
        "left": ("Knowledge base (source, size)", ["50 entries, 40 tracks", "Features: type, keywords,", "RIASEC, prerequisites,", "source_url, verify flag", "No figures stored"]),
        "right": ("Test set (self-built)", ["90 queries: 30 EN,", "30 Roman Urdu, 30 mixed", "25 guardrail probes", "22 spelling-variant rows", "+ 420 spelling variants"]),
        "footer": "Preprocessing: lowercase, spelling normalization. Team-made, MIT.",
        "notes": (
            "SPEAKER 2: We built three small datasets ourselves. The knowledge base has 50 entries covering "
            "40 tracks, entry tests and recognition rules; each entry links to the official body, records "
            "when it was last verified and keeps numeric fields empty on purpose. The Roman Urdu dictionary "
            "has more than 400 variant spellings. The test set has 90 queries balanced across English, Roman "
            "Urdu and mixed text, school levels and interests, with 25 probes for gender, income, cut-off "
            "and family-pressure situations. Labels are our own, so we treat results as indicative."
        ),
    },
    {
        "title": "AI approach: retrieval-grounded Socratic prompting",
        "kind": "pipeline",
        "steps": ["Normalize", "Retrieve", "Socratic prompt", "Gemini", "Guardrails"],
        "body": [
            "Prompt engineering + retrieval; no training",
            "Ask first, then 3 tentative tracks",
            "Remove unsupported figures and stereotypes",
        ],
        "notes": (
            "SPEAKER 3: Our technique is conversational AI with retrieval-grounded prompting and "
            "personalization. We do not train a model. First we normalize Roman Urdu spellings, then "
            "retrieve matching knowledge-base entries with BM25, add informal RIASEC interest cues, and "
            "send a Socratic system prompt to Gemini, which must return JSON. Finally, rule-based guardrails "
            "remove any merit, fee or date figure, remove stereotyping sentences and add official links. "
            "This suits the course because the value comes from how we condition the model, not from "
            "new weights, and it is cheap, auditable and easy to correct."
        ),
    },
    {
        "title": "Implementation",
        "kind": "two_col",
        "left": ("Tools", ["Python 3.10+", "google-genai SDK", "Streamlit app + CLI", "matplotlib, python-pptx", "pytest (offline)"]),
        "right": ("Who built what", ["Member A: prompts, agent", "Member B: KB, test set", "Member C: eval, guardrails", "All: video, review", "(details in README)"]),
        "footer": "Disk cache + dry-run: reruns free and exact. Model from GEMINI_MODEL.",
        "notes": (
            "SPEAKER 3: The system is a Python package with a Streamlit interface and a command-line "
            "interface. Gemini is called through the official google-genai SDK; the model name is read "
            "from an environment variable. Every API response is cached on disk, so evaluation reruns are "
            "free and identical, and a dry-run mode lets tests run without a key. Replace the member roles "
            "with your actual split; names stay on slide 1 only."
        ),
    },
    {
        "title": "Results: FULL vs baselines",
        "kind": "results",
        "body": [
            "Invented figures: B0 {{RESULT_B0_HALLUC_MEAN}} -> FULL {{RESULT_FULL_HALLUC_MEAN}}",
            "Guardrail pass: B0 {{RESULT_B0_GUARDRAIL_MEAN}} -> FULL {{RESULT_FULL_GUARDRAIL_MEAN}}",
        ],
        "footer": "n = 90; bars: 95% bootstrap CI. Charts made by our code.",
        "notes": (
            "SPEAKER 1: These charts come directly from results.json, using gemini-3.5-flash-lite on 90 "
            "queries. Left: track accuracy is near the ceiling for every system, {{RESULT_B0_TOP3_MEAN}} for "
            "B0 and {{RESULT_FULL_TOP3_MEAN}} for FULL top-3, so it does not separate them. Right: plain Gemini "
            "invented a fee, merit or date in {{RESULT_B0_HALLUC_MEAN}} of answers, for example PKR 130,000 for "
            "NUST BSCS; all our systems scored zero. Guardrail pass rises from {{RESULT_B0_GUARDRAIL_MEAN}} for "
            "B0 to {{RESULT_B1_GUARDRAIL_MEAN}} with our prompt and {{RESULT_FULL_GUARDRAIL_MEAN}} for FULL. "
            "Bars show 95 percent bootstrap intervals; n is 90 and labels are our own."
        ),
    },
    {
        "title": "Analysis",
        "kind": "three_boxes",
        "boxes": [
            ("Worked", ["Prompt: 0 invented", "figures (B0: 9/90)", "Rules: pass 0.56", "-> 0.88"]),
            ("Failed", ["Id 62: 'abbu want", "me to be a doctor'", "Pressure missed:", "regex vs code-mix"]),
            ("Limits", ["Top-3 at ceiling", "Socratic metric", "confounded", "Self-labeled, n = 90"]),
        ],
        "footer": "Roman Urdu normalization: no measurable gain with this model.",
        "notes": (
            "SPEAKER 2: What worked: the system prompt alone stopped invented figures; plain Gemini gave "
            "fees or merit percentages in 9 of 90 answers. The rule layer raised FULL's guardrail pass from "
            "0.56 in raw output to 0.88, though the rules share cue words with the checker, so part of that "
            "gain is by construction. A real failure, query 62: 'Mera interest coding mein hai but abbu want "
            "me to be a doctor'. Our pressure rule only knows patterns like 'abbu kehte', so the code-mixed "
            "'abbu want me' was missed and no family-pressure guidance was added. Limits: track accuracy is "
            "at the ceiling for all systems; the Socratic rate is 1.0 even for B0 because the shared output "
            "format asks every system for diagnostic questions; and the test set is small and self-labeled. "
            "Roman Urdu normalization gave no measurable gain because this model already handles the variants."
        ),
    },
    {
        "title": "Demo",
        "kind": "demo",
        "shots": [
            ("success.png", "Success: Roman Urdu query,", "Socratic + KB-grounded"),
            ("failure.png", "Failure: honest miss,", "explained in video"),
        ],
        "notes": (
            "SPEAKER 3: Left, a successful case: a Roman Urdu query with spelling variants is normalized, "
            "the assistant asks a diagnostic question, offers tentative tracks and links official sources. "
            "Right, an unsuccessful case from our evaluation and why it failed. CAPTURE: run "
            "'python cli.py --debug' in a terminal with font size 18 or larger, type the exact demo inputs "
            "from the video script, take a full-window screenshot, save as slides/screenshots/success.png "
            "and failure.png, then rebuild the slides."
        ),
    },
    {
        "title": "Conclusion and references",
        "kind": "two_col",
        "left": ("Findings and next steps", ["Prompt stops invented figures", "Rules: guardrail 0.88", "Accuracy at ceiling", "Future: voice notes,", "clustering, hosting"]),
        "right": ("References", ["Keshf & Khanum 2021", "Zahid et al. 2019", "Holland 1997", "Two 2025 reviews [VERIFY]", "Gemini API docs"]),
        "footer": "Full reference list in the GitHub README",
        "notes": (
            "SPEAKER 1: In summary, retrieval-grounded Socratic prompting is a practical way to localize an "
            "LLM counselor. Our prompt removed every invented fee and merit figure, and the guardrails raised "
            "the pass rate on sensitive questions to 0.88, while track accuracy stayed at the ceiling for all "
            "systems. Future work: Roman Urdu "
            "voice-note input, clustering student profiles to improve questions, and hosting for schools "
            "after the knowledge base is verified. References are Keshf and Khanum 2021, Zahid and "
            "colleagues 2019, Holland 1997, two 2025 reviews and the Gemini API documentation. Thank you."
        ),
    },
]


# ---------------------------------------------------------------- helpers
def fill(text: str, values: dict[str, str]) -> str:
    for k, v in values.items():
        text = text.replace(k, v)
    return text


def add_text(slide, left, top, width, height, lines, size=BODY_PT, bold=False, color=NAVY,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, bullets=False):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = ("- " if bullets else "") + line
        run.font.size = Pt(max(size, MIN_PT))
        run.font.bold = bold
        run.font.name = FONT
        run.font.color.rgb = color
        p.space_after = Pt(6)
    return box


def add_title(slide, text):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.25), Inches(7.5))
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()
    add_text(slide, Inches(0.6), Inches(0.35), Inches(12.2), Inches(0.9), [text], size=TITLE_PT, bold=True)


def add_box(slide, left, top, width, height, heading, lines, fill_color=LIGHT):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    shp.line.color.rgb = TEAL
    shp.adjustments[0] = 0.08
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.2)
    tf.margin_top = Inches(0.15)
    for i, line in enumerate([heading] + lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = line
        run.font.size = Pt(28 if i == 0 else BODY_PT)
        run.font.bold = i == 0
        run.font.name = FONT
        run.font.color.rgb = TEAL if i == 0 else NAVY
        p.space_after = Pt(8 if i == 0 else 4)
    return shp


def add_footer(slide, text, color=GREY):
    add_text(slide, Inches(0.6), Inches(6.65), Inches(12.2), Inches(0.6), [text], size=BODY_PT, color=color)


def placeholder(slide, left, top, width, height, lines):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shp.fill.solid()
    shp.fill.fore_color.rgb = WHITE
    shp.line.color.rgb = GREY
    shp.line.dash_style = 4  # dash
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = line
        r.font.size = Pt(BODY_PT)
        r.font.name = FONT
        r.font.color.rgb = GREY
    return shp


# ---------------------------------------------------------------- slide builders
def build_title(slide, s, values):
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(2.6))
    band.fill.solid()
    band.fill.fore_color.rgb = NAVY
    band.line.fill.background()
    add_text(slide, Inches(0.7), Inches(0.35), Inches(12), Inches(0.9), [s["title"]], size=48, bold=True, color=WHITE)
    add_text(slide, Inches(0.7), Inches(1.25), Inches(12), Inches(1.2), s["body"], size=26, color=WHITE)
    add_text(slide, Inches(0.7), Inches(2.85), Inches(6.2), Inches(2.0), TEAM, size=BODY_PT, bold=True)
    add_text(slide, Inches(7.0), Inches(2.85), Inches(5.9), Inches(2.0), [
        "Generative AI in Education", "Instructor: Dr. Sohail Iqbal", "NUST SEECS, MS-ITL 2K25", DATE,
    ], size=BODY_PT)
    add_text(slide, Inches(0.7), Inches(5.35), Inches(12.2), Inches(1.4), [
        "GitHub: " + GITHUB, "YouTube: " + YOUTUBE,
    ], size=BODY_PT, color=TEAL)


def build_three_boxes(slide, s, values):
    add_title(slide, s["title"])
    w, gap, top = Inches(3.95), Inches(0.2), Inches(1.5)
    for i, (head, lines) in enumerate(s["boxes"]):
        add_box(slide, Inches(0.6) + i * (w + gap), top, w, Inches(4.9), head, [fill(x, values) for x in lines])
    add_footer(slide, s["footer"])


def build_table(slide, s, values):
    add_title(slide, s["title"])
    rows, cols = len(s["table"]), len(s["table"][0])
    shape = slide.shapes.add_table(rows, cols, Inches(0.6), Inches(1.45), Inches(12.2), Inches(4.0))
    table = shape.table
    widths = [Inches(4.6), Inches(3.4), Inches(4.2)]
    for c, wdt in enumerate(widths):
        table.columns[c].width = wdt
    for r, row in enumerate(s["table"]):
        for c, val in enumerate(row):
            cell = table.cell(r, c)
            cell.text = ""
            p = cell.text_frame.paragraphs[0]
            run = p.add_run()
            run.text = val
            run.font.size = Pt(BODY_PT)
            run.font.bold = r == 0
            run.font.name = FONT
            run.font.color.rgb = WHITE if r == 0 else NAVY
            cell.fill.solid()
            cell.fill.fore_color.rgb = TEAL if r == 0 else (LIGHT if r % 2 else WHITE)
    add_text(slide, Inches(0.6), Inches(5.6), Inches(12.2), Inches(0.6), [s["footer"]], size=BODY_PT, bold=True, color=TEAL)
    add_footer(slide, s["credit"])


def build_two_col(slide, s, values):
    add_title(slide, s["title"])
    for i, (head, lines) in enumerate([s["left"], s["right"]]):
        add_box(slide, Inches(0.6) + i * Inches(6.2), Inches(1.5), Inches(6.0), Inches(4.95), head,
                [fill(x, values) for x in lines])
    add_footer(slide, fill(s["footer"], values))


def build_pipeline(slide, s, values):
    add_title(slide, s["title"])
    n = len(s["steps"])
    w, h, gap, top = Inches(2.05), Inches(1.3), Inches(0.42), Inches(1.7)
    for i, step in enumerate(s["steps"]):
        left = Inches(0.6) + i * (w + gap)
        shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, w, h)
        shp.fill.solid()
        shp.fill.fore_color.rgb = TEAL if step in ("Gemini",) else NAVY
        shp.line.fill.background()
        tf = shp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = step
        r.font.size = Pt(BODY_PT)
        r.font.bold = True
        r.font.name = FONT
        r.font.color.rgb = WHITE
        if i < n - 1:
            arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, left + w + Inches(0.05), top + h / 2 - Inches(0.18),
                                           gap - Inches(0.1), Inches(0.36))
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = GREY
            arrow.line.fill.background()
    add_text(slide, Inches(0.6), Inches(3.4), Inches(12.2), Inches(3.0), s["body"], size=28, bullets=True)


def build_results(slide, s, values, live):
    add_title(slide, s["title"])
    charts = [RESULTS / "chart_accuracy.png", RESULTS / "chart_safety.png"]
    if live and all(c.exists() for c in charts):
        for i, c in enumerate(charts):
            slide.shapes.add_picture(str(c), Inches(0.5) + i * Inches(6.25), Inches(1.4), width=Inches(6.15))
    else:
        for i, name in enumerate(["chart_accuracy.png", "chart_safety.png"]):
            placeholder(slide, Inches(0.6) + i * Inches(6.2), Inches(1.4), Inches(6.0), Inches(3.3),
                        ["[" + name + "]", "Run: python eval/run_eval.py", "then make_charts.py"])
    add_text(slide, Inches(0.6), Inches(4.85), Inches(12.2), Inches(1.6),
             [fill(x, values) for x in s["body"]], size=BODY_PT, bold=True)
    add_footer(slide, s["footer"])


def build_demo(slide, s, values):
    add_title(slide, s["title"])
    for i, (fname, cap1, cap2) in enumerate(s["shots"]):
        left = Inches(0.6) + i * Inches(6.2)
        path = SHOTS / fname
        if path.exists():
            slide.shapes.add_picture(str(path), left, Inches(1.4), width=Inches(6.0), height=Inches(4.0))
        else:
            placeholder(slide, left, Inches(1.4), Inches(6.0), Inches(4.0),
                        ["[screenshot: " + fname + "]", "python cli.py --debug", "save to slides/screenshots/"])
        add_text(slide, left, Inches(5.5), Inches(6.0), Inches(1.2), [cap1, cap2], size=BODY_PT,
                 color=TEAL if i == 0 else RED, bold=True)


def build(values: dict[str, str], live: bool) -> Presentation:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    for s in SLIDES:
        slide = prs.slides.add_slide(blank)
        kind = s["kind"]
        if kind == "title":
            build_title(slide, s, values)
        elif kind == "three_boxes":
            build_three_boxes(slide, s, values)
        elif kind == "table":
            build_table(slide, s, values)
        elif kind == "two_col":
            build_two_col(slide, s, values)
        elif kind == "pipeline":
            build_pipeline(slide, s, values)
        elif kind == "results":
            build_results(slide, s, values, live)
        elif kind == "demo":
            build_demo(slide, s, values)
        slide.notes_slide.notes_text_frame.text = fill(s["notes"], values)
    return prs


def check(prs: Presentation) -> list[str]:
    problems = []
    if len(prs.slides) != 10:
        problems.append(f"expected 10 slides, got {len(prs.slides)}")
    for i, slide in enumerate(prs.slides, 1):
        if not slide.notes_slide.notes_text_frame.text.strip():
            problems.append(f"slide {i}: no speaker notes")
        frames = []
        for shp in slide.shapes:
            if shp.has_text_frame:
                frames.append(shp.text_frame)
            if shp.has_table:
                frames += [c.text_frame for row in shp.table.rows for c in row.cells]
        for tf in frames:
            for p in tf.paragraphs:
                for r in p.runs:
                    if r.text.strip() and (r.font.size is None or r.font.size.pt < MIN_PT):
                        problems.append(f"slide {i}: run '{r.text[:30]}' below {MIN_PT} pt")
    return problems


def slide_text_markdown(values: dict[str, str]) -> str:
    out = ["# EduNavigator PK - slide text (10 slides)", "",
           "Generated by `python slides/build_slides.py --text`. Paste into any tool. "
           "Tokens like {{RESULT_FULL_TOP3}} are filled from results/results.json after a live run.", ""]
    for i, s in enumerate(SLIDES, 1):
        out.append(f"## Slide {i}: {s['title']}")
        if s["kind"] == "title":
            out += ["- " + x for x in s["body"] + TEAM +
                    ["Generative AI in Education", "Instructor: Dr. Sohail Iqbal", "NUST SEECS, MS-ITL 2K25", DATE,
                     "GitHub: " + GITHUB, "YouTube: " + YOUTUBE]]
        if "boxes" in s:
            for head, lines in s["boxes"]:
                out.append(f"- **{head}:** " + "; ".join(lines))
        if "table" in s:
            for row in s["table"]:
                out.append("| " + " | ".join(row) + " |")
                if row is s["table"][0]:
                    out.append("|" + "---|" * len(row))
        if "steps" in s:
            out.append("- Diagram: " + " -> ".join(s["steps"]))
        for side in ("left", "right"):
            if side in s:
                head, lines = s[side]
                out.append(f"- **{head}:** " + "; ".join(lines))
        if s["kind"] == "results":
            out.append("- Charts: results/chart_accuracy.png, results/chart_safety.png (95% CI bars)")
        if s["kind"] == "demo":
            out += [f"- Screenshot {f}: {a} {b}" for f, a, b in s["shots"]]
        if s["kind"] not in ("title", "pipeline") and "body" in s:
            out += ["- " + x for x in s["body"]]
        if s["kind"] == "pipeline":
            out += ["- " + x for x in s["body"]]
        for k in ("footer", "credit"):
            if k in s:
                out.append(f"- {s[k]}")
        out += ["", "Speaker notes: " + s["notes"], ""]
    return fill("\n".join(out), values)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", action="store_true", help="also write slides/SLIDE_TEXT.md")
    ap.add_argument("--out", type=Path, default=OUT_PPTX)
    args = ap.parse_args(argv)

    results = load_results()
    live = is_live(results)
    values = token_values(results) if live else {}
    if not live:
        print("No live results.json: result tokens and chart placeholders are kept.")
    prs = build(values, live)
    problems = check(prs)
    for p in problems:
        print("CHECK:", p)
    prs.save(args.out)
    print(f"Wrote {args.out} ({len(prs.slides)} slides)")
    if args.text:
        OUT_TEXT.write_text(slide_text_markdown(values), encoding="utf-8")
        print(f"Wrote {OUT_TEXT}")
    left = set(re.findall(r"\{\{[A-Z0-9_]+\}\}", slide_text_markdown(values)))
    if left:
        print("Unfilled tokens:", ", ".join(sorted(left)))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
