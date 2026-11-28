#!/usr/bin/env python3
"""
Generate the comprehensive architecture & working overview PDF.

Run with the interpreter that has ReportLab installed (Homebrew Python 3.14
on this machine):

    python3 scripts/generate_architecture_pdf.py

Diagrams are produced by scripts/generate_architecture_diagrams.py.
"""

import os
from datetime import date

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, CondPageBreak, Flowable, Frame, Image, KeepTogether,
    NextPageTemplate, PageBreak, PageTemplate, Paragraph, Preformatted, Spacer,
    Table, TableStyle,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIAGRAMS = os.path.join(ROOT, "docs", "diagrams")
OUTPUT = os.path.join(ROOT, "Psychological_Stress_AI_Architecture_and_Working.pdf")
FONT_DIR = os.path.join(
    ROOT, "venv", "lib", "python3.9", "site-packages",
    "matplotlib", "mpl-data", "fonts", "ttf",
)

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
NAVY = HexColor("#0B1220")
INK = HexColor("#1E293B")
SLATE = HexColor("#334155")
MUTED = HexColor("#64748B")
LINE = HexColor("#E2E8F0")
SOFT = HexColor("#F8FAFC")
INDIGO = HexColor("#4F46E5")
INDIGO_L = HexColor("#EEF2FF")
INDIGO_M = HexColor("#C7D2FE")
CYAN = HexColor("#0891B2")
CYAN_L = HexColor("#ECFEFF")
EMERALD = HexColor("#059669")
EMERALD_L = HexColor("#ECFDF5")
AMBER = HexColor("#D97706")
AMBER_L = HexColor("#FFFBEB")
ROSE = HexColor("#E11D48")
ROSE_L = HexColor("#FFF1F2")
VIOLET = HexColor("#7C3AED")
VIOLET_L = HexColor("#F5F3FF")
WHITE = colors.white
W = 17.0 * cm

# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------
_FONTS = [
    ("Body", "DejaVuSans.ttf"),
    ("Body-Bold", "DejaVuSans-Bold.ttf"),
    ("Body-Oblique", "DejaVuSans-Oblique.ttf"),
    ("Body-BoldOblique", "DejaVuSans-BoldOblique.ttf"),
    ("Mono", "DejaVuSansMono.ttf"),
    ("Mono-Bold", "DejaVuSansMono-Bold.ttf"),
]
for _name, _file in _FONTS:
    pdfmetrics.registerFont(TTFont(_name, os.path.join(FONT_DIR, _file)))
pdfmetrics.registerFontFamily(
    "Body", normal="Body", bold="Body-Bold",
    italic="Body-Oblique", boldItalic="Body-BoldOblique",
)

# ---------------------------------------------------------------------------
# Paragraph styles
# ---------------------------------------------------------------------------
S = {}
S["body"] = ParagraphStyle(
    "body", fontName="Body", fontSize=9.4, leading=14.0, textColor=INK,
    alignment=TA_JUSTIFY, spaceAfter=6,
)
S["body_left"] = ParagraphStyle(
    "body_left", parent=S["body"], alignment=TA_LEFT,
)
S["h1"] = ParagraphStyle(
    "H1", fontName="Body-Bold", fontSize=19, leading=23, textColor=NAVY,
    spaceBefore=0, spaceAfter=3,
)
S["h2"] = ParagraphStyle(
    "H2", fontName="Body-Bold", fontSize=12.6, leading=16, textColor=INDIGO,
    spaceBefore=12, spaceAfter=5,
)
S["h3"] = ParagraphStyle(
    "H3", fontName="Body-Bold", fontSize=10.2, leading=13.5, textColor=NAVY,
    spaceBefore=8, spaceAfter=3,
)
S["bullet"] = ParagraphStyle(
    "bullet", parent=S["body"], leftIndent=13, bulletIndent=2,
    spaceAfter=2.5, alignment=TA_LEFT, bulletFontName="Body-Bold",
)
S["num"] = ParagraphStyle(
    "num", parent=S["bullet"], leftIndent=17, bulletIndent=2,
)
S["caption"] = ParagraphStyle(
    "caption", fontName="Body-Oblique", fontSize=8.0, leading=11,
    textColor=MUTED, alignment=TA_CENTER, spaceBefore=4, spaceAfter=8,
)
S["table_head"] = ParagraphStyle(
    "table_head", fontName="Body-Bold", fontSize=7.6, leading=9.8,
    textColor=WHITE, alignment=TA_LEFT,
)
S["cell"] = ParagraphStyle(
    "cell", fontName="Body", fontSize=7.6, leading=10.1, textColor=INK,
)
S["cell_bold"] = ParagraphStyle(
    "cell_bold", parent=S["cell"], fontName="Body-Bold",
)
S["cell_center"] = ParagraphStyle(
    "cell_center", parent=S["cell"], alignment=TA_CENTER,
)
S["path"] = ParagraphStyle(
    "path", fontName="Mono", fontSize=6.7, leading=8.8, textColor=INK,
    wordWrap="CJK",
)
S["code_pre"] = ParagraphStyle(
    "code_pre", fontName="Mono", fontSize=7.0, leading=9.4, textColor=INK,
)
S["callout_title"] = ParagraphStyle(
    "callout_title", fontName="Body-Bold", fontSize=8.6, leading=11,
    textColor=NAVY,
)
S["callout_body"] = ParagraphStyle(
    "callout_body", fontName="Body", fontSize=8.2, leading=11.6, textColor=SLATE,
)
S["metric"] = ParagraphStyle(
    "metric", fontName="Body", fontSize=7.4, leading=20, textColor=MUTED,
    alignment=TA_CENTER,
)
S["toc1"] = ParagraphStyle(
    "toc1", fontName="Body-Bold", fontSize=9.0, leading=14.0, textColor=NAVY,
    spaceBefore=3,
)
S["toc2"] = ParagraphStyle(
    "toc2", fontName="Body", fontSize=8.1, leading=11.2, textColor=SLATE,
    leftIndent=14,
)
S["cover_kicker"] = ParagraphStyle(
    "cover_kicker", fontName="Body-Bold", fontSize=9, leading=12,
    textColor=INDIGO_M,
)
S["cover_title"] = ParagraphStyle(
    "cover_title", fontName="Body-Bold", fontSize=33, leading=38,
    textColor=WHITE,
)
S["cover_sub"] = ParagraphStyle(
    "cover_sub", fontName="Body", fontSize=17, leading=23,
    textColor=INDIGO_M,
)
S["cover_desc"] = ParagraphStyle(
    "cover_desc", fontName="Body", fontSize=10.2, leading=16,
    textColor=HexColor("#CBD5E1"),
)
S["cover_meta"] = ParagraphStyle(
    "cover_meta", fontName="Body", fontSize=8.4, leading=13,
    textColor=HexColor("#94A3B8"),
)
S["cover_meta_b"] = ParagraphStyle(
    "cover_meta_b", fontName="Body-Bold", fontSize=9.2, leading=14,
    textColor=WHITE,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def para(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items, style="bullet"):
    return [Paragraph(item, S[style], bulletText="•") for item in items]


def numbered(items):
    return [Paragraph(item, S["num"], bulletText=f"{i}.") for i, item in enumerate(items, 1)]


def cell(value, style="cell"):
    if isinstance(value, Paragraph):
        return value
    return Paragraph(str(value), S[style])


def table(headers, rows, widths, first_col_bold=False, header_bg=NAVY,
          font_size=None, center_cols=(), zebra=True):
    data = [[Paragraph(str(h), S["table_head"]) for h in headers]]
    for row in rows:
        data.append([
            cell(v, "cell_bold" if (first_col_bold and i == 0) else "cell")
            for i, v in enumerate(row)
        ])
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE),
        ("BOX", (0, 0), (-1, -1), 0.6, HexColor("#CBD5E1")),
    ]
    if zebra:
        cmds.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, SOFT]))
    for c in center_cols:
        cmds.append(("ALIGN", (c, 1), (c, -1), "CENTER"))
    t.setStyle(TableStyle(cmds))
    return t


def callout(title, body, accent=INDIGO, bg=INDIGO_L):
    t = Table(
        [[Paragraph(f"<b>{title}</b>", S["callout_title"]),
          Paragraph(body, S["callout_body"])]],
        colWidths=[3.9 * cm, 13.1 * cm],
    )
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3, accent),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def metric_cards(items):
    cells = []
    for value, label in items:
        cells.append(Paragraph(
            f"<font size='17' color='{INDIGO.hexval()}'><b>{value}</b></font>"
            f"<br/><font size='7.1' color='{MUTED.hexval()}'>{label}</font>",
            S["metric"],
        ))
    t = Table([cells], colWidths=[W / len(items)] * len(items))
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def code_block(text):
    pre = Preformatted(text.strip("\n"), S["code_pre"])
    t = Table([[pre]], colWidths=[W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HexColor("#F1F5F9")),
        ("BOX", (0, 0), (-1, -1), 0.5, HexColor("#CBD5E1")),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def figure(filename, caption, max_width=W, max_height=12.4 * cm):
    path = os.path.join(DIAGRAMS, filename)
    iw, ih = ImageReader(path).getSize()
    width, height = max_width, max_width * ih / iw
    if height > max_height:
        height = max_height
        width = height * iw / ih
    img = Image(path, width=width, height=height)
    img.hAlign = "CENTER"
    return KeepTogether([
        Spacer(1, 3), img, Spacer(1, 2),
        Paragraph(caption, S["caption"]),
    ])


def h2(text):
    return Paragraph(text, S["h2"])


def h3(text):
    return Paragraph(text, S["h3"])


def start_section(story, title, first=False):
    if not first:
        story.append(CondPageBreak(8.0 * cm))
    story.append(Paragraph(title, S["h1"]))
    story.append(HRFlowable(width="100%", thickness=1.1, color=INDIGO,
                            spaceBefore=1, spaceAfter=9))


class SetSection(Flowable):
    """Zero-height marker that sets the running header for the current page."""

    def __init__(self, doc, title):
        super().__init__()
        self.doc = doc
        self.title = title

    def wrap(self, avail_width, avail_height):
        return (0, 0)

    def draw(self):
        self.doc.current_section = self.title


# ---------------------------------------------------------------------------
# Document template
# ---------------------------------------------------------------------------
class ArchitectureDoc(BaseDocTemplate):
    def __init__(self, filename, **kw):
        super().__init__(
            filename, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
            topMargin=2.3 * cm, bottomMargin=1.9 * cm,
            title="Psychological Stress AI — Architecture & Working Overview",
            author="Psychological Stress AI",
            subject="Full architecture, end-to-end workflow, API, security and operations",
            creator="ReportLab",
            **kw,
        )
        self.current_section = "Contents"
        self._heading = 0
        cover = Frame(0, 0, A4[0], A4[1], id="cover",
                      leftPadding=2.2 * cm, rightPadding=2.2 * cm,
                      topPadding=2.2 * cm, bottomPadding=2.2 * cm)
        body = Frame(2 * cm, 1.9 * cm, A4[0] - 4 * cm, A4[1] - 4.2 * cm, id="body")
        self.addPageTemplates([
            PageTemplate(id="Cover", frames=[cover], onPage=draw_cover),
            PageTemplate(id="Body", frames=[body], onPage=draw_body,
                         onPageEnd=draw_body_header),
        ])

    def afterFlowable(self, flowable):
        if not isinstance(flowable, Paragraph):
            return
        style = flowable.style.name
        if style not in ("H1", "H2"):
            return
        level = 0 if style == "H1" else 1
        text = flowable.getPlainText()
        self._heading += 1
        key = f"heading-{self._heading}"
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level=level, closed=False)
        self.notify("TOCEntry", (level, text, self.page))
        if level == 0:
            self.current_section = text


def draw_cover(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
    canvas.setFillColor(INDIGO)
    canvas.rect(0, A4[1] - 0.55 * cm, A4[0], 0.55 * cm, fill=1, stroke=0)
    canvas.setFillAlpha(0.07)
    canvas.setFillColor(INDIGO_M)
    canvas.circle(A4[0] - 2.6 * cm, A4[1] - 4.2 * cm, 7.2 * cm, fill=1, stroke=0)
    canvas.circle(1.6 * cm, 3.4 * cm, 5.4 * cm, fill=1, stroke=0)
    canvas.setFillAlpha(1)
    canvas.setFillColor(INDIGO)
    canvas.rect(0, 0, A4[0] / 3, 0.16 * cm, fill=1, stroke=0)
    canvas.setFillColor(CYAN)
    canvas.rect(A4[0] / 3, 0, A4[0] / 3, 0.16 * cm, fill=1, stroke=0)
    canvas.setFillColor(EMERALD)
    canvas.rect(2 * A4[0] / 3, 0, A4[0] / 3, 0.16 * cm, fill=1, stroke=0)
    canvas.restoreState()


def draw_body(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.line(2 * cm, 1.55 * cm, A4[0] - 2 * cm, 1.55 * cm)
    canvas.setFont("Body", 6.9)
    canvas.setFillColor(MUTED)
    canvas.drawString(2 * cm, 1.05 * cm, "Architecture & Working Overview · v1.0")
    canvas.drawRightString(A4[0] - 2 * cm, 1.05 * cm, f"Page {doc.page}")
    canvas.restoreState()


def draw_body_header(canvas, doc):
    """Draw the running header after the page body so the section is current."""
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.6)
    canvas.line(2 * cm, A4[1] - 1.65 * cm, A4[0] - 2 * cm, A4[1] - 1.65 * cm)
    canvas.setFont("Body-Bold", 7.1)
    canvas.setFillColor(INDIGO)
    canvas.drawString(2 * cm, A4[1] - 1.42 * cm, "PSYCHOLOGICAL STRESS AI")
    canvas.setFont("Body", 7.1)
    canvas.setFillColor(MUTED)
    section = doc.current_section[:72]
    canvas.drawRightString(A4[0] - 2 * cm, A4[1] - 1.42 * cm, section)
    canvas.restoreState()


def cover_story():
    story = [
        Spacer(1, 2.7 * cm),
        Paragraph("TECHNICAL DOCUMENTATION &nbsp;·&nbsp; 2026", S["cover_kicker"]),
        Spacer(1, 0.35 * cm),
        Paragraph("Psychological<br/>Stress AI", S["cover_title"]),
        Spacer(1, 0.18 * cm),
        Paragraph("Architecture &amp; Working Overview", S["cover_sub"]),
        Spacer(1, 0.25 * cm),
        HRFlowable(width="34%", thickness=2.2, color=INDIGO,
                   spaceBefore=4, spaceAfter=16, hAlign="LEFT"),
        Paragraph(
            "A complete, end-to-end explanation of how the platform turns a "
            "PSS-10 assessment, voice, facial signals, and wearable data into an "
            "explainable stress estimate and evidence-based coping recommendations.",
            S["cover_desc"],
        ),
        Spacer(1, 6.2 * cm),
        Paragraph("Version 1.0 &nbsp;·&nbsp; November 2026", S["cover_meta_b"]),
        Spacer(1, 0.15 * cm),
        Paragraph("Next.js 14 &nbsp;·&nbsp; FastAPI &nbsp;·&nbsp; XGBoost &nbsp;·&nbsp; SHAP / LIME &nbsp;·&nbsp; RAG", S["cover_meta"]),
        Paragraph("Prepared for engineering, product, clinical, and operations stakeholders", S["cover_meta"]),
    ]
    return story


def document_info(doc):
    story = [SetSection(doc, "Document Information"),
             Paragraph("Document Information", S["h1"]),
             HRFlowable(width="100%", thickness=1.1, color=INDIGO,
                        spaceBefore=1, spaceAfter=9)]
    rows = [
        ("Document title", "Psychological Stress AI — Architecture &amp; Working Overview"),
        ("Document type", "Technical architecture, workflow, and operations reference"),
        ("Version / date", "1.0 &nbsp;·&nbsp; November 2026"),
        ("Status", "Current-state documentation of the working application"),
        ("Audience", "Engineers, architects, data scientists, product, clinical safety, and operations"),
        ("Scope", "Frontend, backend, ML/XAI, RAG, data model, API, security, deployment, and testing"),
        ("Source of truth", "Source code, OpenAPI schema, <font face='Mono'>eval_metrics.json</font>, and the running system"),
        ("Metrics source", "<font face='Mono'>ml_engine/models/eval_metrics.json</font> (held-out test set)"),
        ("Test status", "132 automated tests passing; frontend production build succeeds"),
        ("Classification", "Internal technical documentation"),
    ]
    story.append(table(["Field", "Value"], rows, [3.5 * cm, 13.5 * cm], first_col_bold=True))
    story.append(Spacer(1, 0.5 * cm))
    story.append(h2("How to use this document"))
    story.extend(bullets([
        "<b>New to the project?</b> Read sections 1–3 for the product, user journey, and high-level architecture.",
        "<b>Working on the backend or ML?</b> Sections 5–9 cover request handling, data, the prediction pipeline, and multimodal fusion.",
        "<b>Integrating a client?</b> Section 12 is the API reference; section 11 explains the existing frontend client.",
        "<b>Operating or reviewing the system?</b> Sections 13–15 cover security, deployment, and testing.",
        "Every diagram is reproducible from <font face='Mono'>scripts/generate_architecture_diagrams.py</font>; this PDF is generated by <font face='Mono'>scripts/generate_architecture_pdf.py</font>.",
    ]))
    story.append(Spacer(1, 0.3 * cm))
    story.append(callout(
        "Scope and accuracy",
        "This document describes the application as it exists in the repository and as verified against "
        "the running local instance. Model metrics are the recorded held-out test results, not training "
        "scores. Where a capability is heuristic, provisional, or not yet production-hardened, the document "
        "says so explicitly.",
        accent=EMERALD, bg=EMERALD_L,
    ))
    return story


def contents_page(doc):
    toc_title = ParagraphStyle("TOCTitle", parent=S["h1"])
    toc = TableOfContents()
    toc.levelStyles = [S["toc1"], S["toc2"]]
    toc.dotsMinLevel = 0
    return [SetSection(doc, "Contents"),
            Paragraph("Contents", toc_title),
            HRFlowable(width="100%", thickness=1.1, color=INDIGO,
                       spaceBefore=1, spaceAfter=12),
            toc]


def executive_summary():
    story = []
    start_section(story, "1. Executive Summary", first=True)
    story.append(para(
        "<b>Psychological Stress AI</b> is a full-stack, multi-modal, explainable application for "
        "psychological stress self-assessment. A signed-in user completes the 10-item Perceived Stress "
        "Scale (PSS-10), adds physiological and lifestyle measurements, and can optionally contribute a "
        "voice recording, a webcam face scan, and wearable readings. The backend scores the questionnaire, "
        "runs a trained gradient-boosted model, explains the result with SHAP and LIME, and retrieves "
        "evidence-based coping interventions with a Retrieval-Augmented Generation (RAG) engine."
    ))
    story.append(para(
        "The system is deliberately <b>honest about uncertainty</b>. Missing modalities are excluded rather "
        "than replaced with neutral values; heuristic voice and facial confidences are labelled as "
        "uncalibrated; fused multimodal results are marked provisional; and no output is presented as a "
        "medical diagnosis. Raw audio and webcam frames are never stored — only derived numeric results and "
        "explicit references."
    ))
    story.append(Spacer(1, 0.2 * cm))
    story.append(metric_cards([
        ("4", "stress classes"),
        ("25", "model features"),
        ("12", "RAG interventions"),
        ("9", "database tables"),
        ("132", "tests passing"),
    ]))
    story.append(Spacer(1, 0.35 * cm))
    story.append(h2("What happens in one assessment"))
    story.extend(numbered([
        "The user signs in and receives a short-lived access token plus a refresh token.",
        "The <b>Stress Check</b> page collects the PSS-10 items, heart rate, HRV, sleep, activity, workload, screen time, breaks, mood, and anxiety. Unanswered items receive neutral defaults.",
        "The backend computes the official PSS-10 total (reverse-scoring items 4, 5, 7, and 8) and persists the assessment.",
        "A prediction request builds the 25-feature vector, imputes and scales it, and runs the selected XGBoost classifier to produce a class (Low / Moderate / High / Severe) and class probabilities.",
        "SHAP explains which features pushed this specific prediction up or down; LIME adds a local surrogate rule list. The global importance view aggregates mean absolute SHAP over a 200-row sample.",
        "The RAG engine retrieves the top three of twelve evidence-based interventions, boosted by matching SHAP drivers, stress level, and — when available — facial emotion.",
        "The UI renders the score, confidence, plain-language drivers, coping cards, and longitudinal trends.",
    ]))
    story.append(h2("Key architectural facts"))
    facts = [
        ("Frontend", "Next.js 14.1 (App Router), React 18, TypeScript, TailwindCSS, Recharts, Framer Motion"),
        ("Backend", "FastAPI, async Python 3.9+, Pydantic v2, async SQLAlchemy 2.0, Uvicorn"),
        ("Machine learning", "XGBoost selected from XGBoost / RandomForest / GradientBoosting; 25 features; 4 classes"),
        ("Explainability", "SHAP (TreeExplainer with KernelExplainer fallback), LIME, and cached mean |SHAP| global importance"),
        ("Retrieval", "TF-IDF + cosine similarity over 12 curated interventions in 12 categories"),
        ("Data", "SQLite for local development; PostgreSQL 15 for Docker/production; 9 tables"),
        ("Authentication", "JWT HS256, access token 7 days, refresh token 30 days, bcrypt cost 12"),
    ]
    story.append(table(["Area", "Current implementation"], facts, [3.6 * cm, 13.4 * cm], first_col_bold=True))
    story.append(para(
        "Deployment is a two-process local setup or a three-container Docker Compose stack; quality is "
        "backed by 132 automated tests and a verified frontend production build.",
        "body_left",
    ))
    story.append(h2("Design principles"))
    story.append(callout(
        "Five rules that shape the implementation",
        "1. <b>Explain by default</b> — every prediction carries local SHAP and LIME evidence. "
        "2. <b>Never fabricate evidence</b> — missing inputs are excluded, not zero-filled; heuristic confidences are labelled. "
        "3. <b>Privacy by minimization</b> — no raw audio, no webcam frames, no conversation transcripts persisted; audit logs contain metadata only. "
        "4. <b>Secure by construction</b> — object ownership is checked on every read; foreign records return 404, not 403. "
        "5. <b>Degrade gracefully</b> — if model artifacts are absent, a transparent rule-based fallback is used and clearly labelled.",
        accent=INDIGO, bg=INDIGO_L,
    ))
    return story


def product_overview():
    story = []
    start_section(story, "2. Product Overview & User Journey")
    story.append(para(
        "The product is organized around a simple loop: <b>measure → understand → act → track</b>. "
        "A user can complete a full questionnaire-based assessment in a few minutes, or bring in "
        "voice, face, and wearable signals for a broader picture. The interface avoids clinical jargon; "
        "technical feature names are translated into plain-language labels in the frontend."
    ))
    story.append(h2("2.1 Who uses the application"))
    rows = [
        ("User", "Registers, signs in, completes assessments, views results and explanations, uses coping recommendations, tracks trends, runs face/voice scans, chats with the companion.",
         "Full access to own data. Cannot see other users' records."),
        ("Clinician", "Role exists and is stored on the account for future care-team workflows.",
         "Currently the same route access as a user; there are no patient-sharing or caseload routes yet."),
        ("Admin", "Views system-wide analytics, manages user accounts, reviews audit logs.",
         "Admin-only routes are protected by <font face='Mono'>verify_admin</font>."),
    ]
    story.append(table(["Persona", "What they do", "Current access"], rows,
                       [2.2 * cm, 9.2 * cm, 5.6 * cm], first_col_bold=True))
    story.append(h2("2.2 Feature map"))
    rows = [
        ("Stress Check", "PSS-10 questionnaire plus physiology, sleep, workload, mood, notes, and optional tracker values.", "Assessment + prediction + XAI + RAG"),
        ("My Results", "History of assessments and predictions with confidence and class probabilities.", "Prediction history"),
        ("Why This Score", "Local SHAP drivers, LIME rules, and model-level global importance.", "Explainability"),
        ("Coping Help", "Top-3 matched interventions with protocol, duration, difficulty, and evidence base.", "RAG retrieval"),
        ("My Trends", "Averages, stress distribution, timeline, facial and multimodal summaries.", "Analytics"),
        ("Face Stress Scan", "Live webcam expression reading mapped to a 0–100 stress score.", "Facial pipeline"),
        ("Talk to Companion", "Supportive conversation with optional stress context and guided activities.", "Conversation engine"),
        ("Fitness Tracker", "Manual or device-style ingestion of HR, HRV, sleep, activity, and workload.", "Tracker + assessment"),
        ("Admin Panel", "User management, role/status changes, and audit log review.", "Admin"),
        ("Settings", "Profile, password, and account preferences.", "User account"),
    ]
    story.append(table(["Feature", "What the user sees", "Backend capability"], rows,
                       [3.0 * cm, 9.4 * cm, 4.6 * cm], first_col_bold=True))
    story.append(h2("2.3 The end-to-end user journey"))
    story.append(figure("fig_user_journey.png",
                        "Figure 2.1 — Primary user journey, with optional parallel entry points for face, voice, and wearable data."))
    story.append(h2("2.4 Page map"))
    rows = [
        ("<font face='Mono'>/</font>", "Public landing page"),
        ("<font face='Mono'>/login</font>, <font face='Mono'>/register</font>", "Authentication"),
        ("<font face='Mono'>/dashboard</font>", "Home: latest level, trends, quick actions"),
        ("<font face='Mono'>/assessment</font>", "Stress Check form"),
        ("<font face='Mono'>/predictions</font>", "Assessment and prediction history"),
        ("<font face='Mono'>/explainability</font>", "SHAP, LIME, and global importance"),
        ("<font face='Mono'>/rag-coping</font>", "Coping intervention cards"),
        ("<font face='Mono'>/analytics</font>", "Trends and distributions"),
        ("<font face='Mono'>/facial</font>", "Webcam face scan"),
        ("<font face='Mono'>/conversation</font>", "Companion chat"),
        ("<font face='Mono'>/tracker</font>", "Wearable/manual readings"),
        ("<font face='Mono'>/admin</font>", "Admin panel"),
        ("<font face='Mono'>/settings</font>", "Profile and password"),
    ]
    story.append(table(["Route", "Purpose"], rows, [5.0 * cm, 12.0 * cm], first_col_bold=False))
    story.append(h2("2.5 Plain-language layer"))
    story.append(para(
        "The frontend keeps a translation layer in <font face='Mono'>src/lib/labels.ts</font>. Raw model "
        "features such as <font face='Mono'>hrv_sdnn</font> become “Heart rhythm calmness”, "
        "<font face='Mono'>composite_strain_index</font> becomes “Overall strain”, and LIME rules are rendered "
        "as friendly sentences. Stress levels carry short explanations — for example, “Stress is building up. "
        "Try one of the coping exercises below.” This layer is presentation only; it never changes the "
        "underlying score."
    ))
    return story


def high_level_architecture():
    story = []
    start_section(story, "3. High-Level Architecture")
    story.append(para(
        "The platform is a <b>modular monolith with a service layer</b>, deployed as two processes in "
        "development and three containers in Docker. The API is stateless with respect to HTTP: every "
        "request carries a bearer token, and the database is the source of truth. Trained ML artifacts are "
        "loaded once per backend process and shared read-only across requests. This keeps deployment simple "
        "while preserving clear seams for future service extraction."
    ))
    story.append(figure("fig_architecture.png",
                        "Figure 3.1 — High-level architecture: Next.js client, FastAPI application, relational data store, and in-process ML/AI artifacts."))
    story.append(h2("3.1 Technology stack"))
    rows = [
        ("Client", "Next.js 14.1, React 18, TypeScript, TailwindCSS, Recharts, Framer Motion, Axios", "Pages, forms, charts, live face/voice UI"),
        ("API", "FastAPI, Pydantic v2, Uvicorn", "Typed REST endpoints, validation, OpenAPI docs"),
        ("Auth", "python-jose (JWT HS256), bcrypt cost 12", "Registration, login, refresh, RBAC"),
        ("Persistence", "SQLAlchemy 2.0 async, aiosqlite, asyncpg", "ORM models, sessions, transactions"),
        ("ML", "scikit-learn 1.6.1, XGBoost 2.1.4, joblib", "Preprocessing, model training and inference"),
        ("XAI", "SHAP, LIME", "Local and global explanations"),
        ("RAG", "scikit-learn TF-IDF, cosine similarity", "Intervention retrieval"),
        ("Vision", "OpenCV (Haar cascade), ONNX Runtime, FER+ model", "Facial expression → stress score"),
        ("Audio", "librosa, NumPy, optional ffmpeg", "Voice features and acoustic scoring"),
        ("Speech-to-text", "faster-whisper (local) or OpenAI Whisper (cloud)", "Server-side transcription fallback"),
        ("Reporting", "Python csv", "CSV export of assessment history"),
        ("Testing", "pytest, pytest-asyncio, httpx", "132 automated tests"),
    ]
    story.append(table(["Layer", "Technology", "Responsibility"], rows,
                       [2.4 * cm, 8.2 * cm, 6.4 * cm], first_col_bold=True))
    story.append(h2("3.2 Why this shape"))
    story.extend(bullets([
        "<b>One deployable backend</b> keeps transactions, ownership checks, and audit writes in one place; there is no distributed transaction to reason about.",
        "<b>Async I/O</b> lets the API serve database and network work concurrently; CPU-heavy facial inference is moved off the event loop with <font face='Mono'>asyncio.to_thread</font>.",
        "<b>In-process model artifacts</b> avoid a network hop per prediction and keep SHAP/LIME fast. The trade-off is memory per worker, documented in section 14.",
        "<b>Typed contracts</b> (Pydantic + TypeScript interfaces) keep the browser and API aligned and generate OpenAPI documentation automatically.",
        "<b>Stateless HTTP</b> makes horizontal scaling possible; the one stateful exception is the in-memory conversation/session store, which is called out in the limitations.",
    ]))
    story.append(h2("3.3 Runtime topology"))
    story.append(para(
        "In local development the browser talks to Next.js on port 3000 and Axios calls FastAPI on port 8000. "
        "FastAPI opens an async SQLAlchemy session per request against SQLite (or PostgreSQL) and loads ML "
        "artifacts from <font face='Mono'>ml_engine/models/</font>. In Docker Compose, the frontend and backend "
        "run in separate containers and PostgreSQL runs in a third; the backend reaches the database over the "
        "Compose network. The API is stateless, so multiple Uvicorn workers can sit behind a reverse proxy."
    ))
    return story


def repository_organization():
    story = []
    start_section(story, "4. Repository & Code Organization")
    story.append(para(
        "The repository separates the browser application, the API, the reusable ML engine, tests, and "
        "operational assets. The backend is layered so that HTTP concerns never leak into business logic, "
        "and the ML engine can be imported by both training scripts and the API."
    ))
    story.append(h2("4.1 Top-level layout"))
    rows = [
        ("<font face='Mono'>backend/</font>", "FastAPI application: API routers, schemas, services, ORM models, core configuration."),
        ("<font face='Mono'>frontend/</font>", "Next.js App Router pages, shared components, auth context, API client, label translations."),
        ("<font face='Mono'>ml_engine/</font>", "Dataset generation, preprocessing, feature engineering, training, evaluation, SHAP/LIME, RAG, facial pipeline."),
        ("<font face='Mono'>tests/</font>", "Backend integration/regression tests and ML pipeline tests (132 collected)."),
        ("<font face='Mono'>database/</font>", "PostgreSQL schema bootstrap (<font face='Mono'>init.sql</font>)."),
        ("<font face='Mono'>docs/</font>", "Generated architecture diagrams and supporting documentation."),
        ("<font face='Mono'>scripts/</font>", "Diagram and PDF generators, operational helpers."),
        ("<font face='Mono'>docker-compose.yml</font>", "Frontend, backend, and PostgreSQL services."),
        ("<font face='Mono'>start.sh</font>", "Local development entry point (backend, frontend, train, seed, facial, production workers)."),
    ]
    story.append(table(["Path", "Contents"], rows, [3.9 * cm, 13.1 * cm]))
    story.append(h2("4.2 Backend layering"))
    rows = [
        ("API endpoints", "<font face='Mono'>backend/app/api/v1/endpoints/</font>", "HTTP routing, dependencies, status codes, audit calls."),
        ("Schemas", "<font face='Mono'>backend/app/schemas/</font>", "Pydantic request/response contracts and field validation."),
        ("Services", "<font face='Mono'>backend/app/services/</font>", "Business logic: auth, assessments, ML, RAG, voice, facial, multimodal, tracker, analytics, reports, audit."),
        ("Models", "<font face='Mono'>backend/app/models/</font>", "SQLAlchemy ORM tables and relationships."),
        ("Core", "<font face='Mono'>backend/app/core/</font>", "Settings, async engine/session, JWT and password hashing."),
        ("Dependencies", "<font face='Mono'>backend/app/api/v1/deps.py</font>", "Shared guards such as <font face='Mono'>verify_admin</font>."),
    ]
    story.append(table(["Layer", "Location", "Responsibility"], rows,
                       [2.5 * cm, 6.3 * cm, 8.2 * cm], first_col_bold=True))
    story.append(para(
        "The call direction is always <b>endpoint → service → model</b>. Endpoints parse input and translate "
        "exceptions; services own authorization-sensitive queries and transactions; models describe storage. "
        "This is why an ownership check can be applied consistently and why the audit service can be called "
        "from any endpoint without importing HTTP details."
    ))
    story.append(h2("4.3 ML engine modules"))
    rows = [
        ("<font face='Mono'>data/generate_synthetic_stress_dataset.py</font>", "Generates the 3,000-row synthetic dataset with four stress classes."),
        ("<font face='Mono'>src/feature_engineering.py</font>", "Derives the four engineered features."),
        ("<font face='Mono'>src/data_preprocessing.py</font>", "Median imputation, RobustScaler, stratified split, artifact persistence."),
        ("<font face='Mono'>src/model_trainer.py</font>", "Trains and cross-validates RandomForest, GradientBoosting, and XGBoost; selects the best."),
        ("<font face='Mono'>src/model_evaluator.py</font>", "Computes accuracy, macro precision/recall/F1, ROC-AUC, confusion matrix, and per-class metrics."),
        ("<font face='Mono'>src/explainable_ai.py</font>", "SHAP TreeExplainer/KernelExplainer and LIME local explanations."),
        ("<font face='Mono'>src/rag_engine.py</font>", "TF-IDF index, cosine similarity, driver/emotion/level boosts."),
        ("<font face='Mono'>predict.py</font>", "Inference entry point: load artifacts, engineer, scale, predict, explain, retrieve."),
        ("<font face='Mono'>facial/fer_detector.py</font>", "Haar face detection + FER+ ONNX emotion classification + stress mapping."),
    ]
    story.append(table(["Module", "Role"], rows, [7.1 * cm, 9.9 * cm]))
    story.append(h2("4.4 Frontend structure"))
    rows = [
        ("<font face='Mono'>src/app/*/page.tsx</font>", "One route per feature page; client components for interactive flows."),
        ("<font face='Mono'>src/components/</font>", "Reusable UI: Sidebar, Navbar, GlassCard, StatCard, StressGauge, ShapBarChart, LimeImpactList, RagInterventionCard, VoicePanel, MultimodalPanel, ConversationBot."),
        ("<font face='Mono'>src/lib/api.ts</font>", "Axios client, token storage, request interceptor, one-retry 401 refresh, typed API methods."),
        ("<font face='Mono'>src/lib/auth.tsx</font>", "AuthProvider, route protection, user refresh, logout."),
        ("<font face='Mono'>src/lib/labels.ts</font>", "Plain-language feature, rule, category, and stress-level labels."),
        ("<font face='Mono'>src/lib/liveData.ts</font>", "Helpers for live face/voice session data."),
        ("<font face='Mono'>src/lib/localTranscription.ts</font>", "Browser transcription fallback helpers."),
    ]
    story.append(table(["Location", "Responsibility"], rows, [5.4 * cm, 11.6 * cm]))
    story.append(h2("4.5 Conventions"))
    story.extend(bullets([
        "Python uses <font face='Mono'>snake_case</font>; React components use <font face='Mono'>PascalCase</font>; API paths are plural nouns under <font face='Mono'>/api/v1</font>.",
        "Primary keys are UUID v4 strings; timestamps are stored with timezone information and serialized as ISO-8601.",
        "Every user-owned table carries <font face='Mono'>user_id</font> with an index; every query that returns user data filters on it.",
        "Request validation lives in Pydantic schemas; business rules and ownership checks live in services.",
        "Security-relevant events are recorded through <font face='Mono'>AuditService.record</font>, never through ad-hoc inserts.",
    ]))
    return story


def request_lifecycle():
    story = []
    start_section(story, "5. Request Lifecycle, Authentication & Authorization")
    story.append(para(
        "Every authenticated interaction follows the same path. The frontend attaches a bearer token, "
        "FastAPI validates the token and loads the user, the endpoint validates input and ownership, the "
        "service performs the work, and the response is rendered by the page. Failures are mapped to a small, "
        "consistent set of HTTP statuses."
    ))
    story.append(figure("fig_request_lifecycle.png",
                        "Figure 5.1 — Request lifecycle and the four failure branches the client handles explicitly."))
    story.append(h2("5.1 Authentication flow"))
    story.extend(numbered([
        "<b>Register</b> — the email is checked for uniqueness, the password is hashed with bcrypt cost 12, and the user is created with role <font face='Mono'>user</font>. A token pair is returned immediately.",
        "<b>Login</b> — the password is verified against bcrypt (with backward-compatible legacy SHA-256 verification), the account must be active, and a new access/refresh pair is issued.",
        "<b>Access</b> — the client sends <font face='Mono'>Authorization: Bearer &lt;access&gt;</font>. The dependency decodes the JWT, requires <font face='Mono'>type=access</font>, loads the subject, and rejects missing, deactivated, or deleted accounts.",
        "<b>Refresh</b> — on a 401 the Axios interceptor calls <font face='Mono'>POST /auth/refresh</font> once, stores the new pair, and retries the original request once. If refresh fails, the session is cleared and the user is sent to <font face='Mono'>/login</font>.",
        "<b>Logout</b> — the client clears the access token, refresh token, and cached user from local storage.",
    ]))
    story.append(h2("5.2 Token and password details"))
    rows = [
        ("Algorithm", "HS256 (HMAC-SHA256) with a shared secret"),
        ("Access token lifetime", "7 days (10,080 minutes) by default"),
        ("Refresh token lifetime", "30 days (43,200 minutes) by default"),
        ("Access claims", "<font face='Mono'>sub</font>, <font face='Mono'>exp</font>, <font face='Mono'>type=access</font>, <font face='Mono'>jti</font>"),
        ("Refresh claims", "<font face='Mono'>sub</font>, <font face='Mono'>exp</font>, <font face='Mono'>type=refresh</font>, <font face='Mono'>jti</font>"),
        ("Token separation", "An access token cannot be used at the refresh endpoint and vice versa."),
        ("Password hashing", "bcrypt, cost factor 12 (<font face='Mono'>2^12</font> rounds)"),
        ("Storage", "Browser <font face='Mono'>localStorage</font> (access, refresh, cached user)"),
    ]
    story.append(table(["Property", "Value"], rows, [4.2 * cm, 12.8 * cm], first_col_bold=True))
    story.append(Spacer(1, 0.25 * cm))
    story.append(callout(
        "Token storage trade-off",
        "Storing tokens in <font face='Mono'>localStorage</font> keeps the SPA simple and works with the "
        "current Axios interceptor, but it is readable by any JavaScript running on the origin. A production "
        "hardening step is to move refresh tokens to <font face='Mono'>HttpOnly; Secure; SameSite</font> cookies "
        "and keep only a short-lived access token in memory.",
        accent=AMBER, bg=AMBER_L,
    ))
    story.append(h2("5.3 Authorization matrix"))
    rows = [
        ("Public", "Health, register, login, refresh, OpenAPI/Swagger"),
        ("Authenticated user", "Own profile, own assessments, own predictions, own XAI, RAG, facial, voice, conversation, multimodal, tracker, CSV report, user analytics"),
        ("Admin", "List users, update any user (role, active, verified, name), audit logs, system analytics"),
        ("Clinician", "Role is persisted and accepted by admin updates; no clinician-only routes exist yet"),
    ]
    story.append(table(["Scope", "Allowed operations"], rows, [3.8 * cm, 13.2 * cm], first_col_bold=True))
    story.append(h2("5.4 Ownership and ID handling"))
    story.extend(bullets([
        "Every user-owned record is fetched by ID and then checked against the authenticated <font face='Mono'>user_id</font>.",
        "A missing record and a foreign record both return <b>404 Not Found</b>. This prevents an attacker from using status codes to probe whether an ID exists.",
        "Session IDs for voice, conversation, and synchronized multimodal sessions are bound to the creating user in memory; foreign session IDs are treated as unknown.",
        "Admin routes are guarded by <font face='Mono'>verify_admin</font>, which requires <font face='Mono'>role == \"admin\"</font>.",
        "Deactivated accounts are rejected at the dependency layer before any endpoint logic runs.",
    ]))
    story.append(h2("5.5 Error model"))
    rows = [
        ("400 Bad Request", "Semantically invalid request (e.g. empty conversation message, no multimodal input)."),
        ("401 Unauthorized", "Missing, malformed, expired, wrong-type, or user-deleted token."),
        ("403 Forbidden", "Deactivated account or missing admin privilege."),
        ("404 Not Found", "Missing record, foreign record, or unknown session — deliberately indistinguishable."),
        ("422 Unprocessable Entity", "Pydantic field validation failure (range, length, enum)."),
        ("500 Internal Server Error", "Unhandled exception; the global handler returns a generic message and logs the stack trace."),
    ]
    story.append(table(["Status", "Meaning"], rows, [3.5 * cm, 13.5 * cm], first_col_bold=True))
    story.append(para(
        "FastAPI's default error body is <font face='Mono'>{\"detail\": ...}</font>. Validation errors use the "
        "standard 422 structure with a list of field locations and messages. The global 500 handler never "
        "leaks exception text to the client."
    ))
    story.append(h2("5.6 Audit logging"))
    story.append(para(
        "Security-relevant events are written through a dedicated short-lived database session. This means "
        "an entry survives even when the main request later fails (for example, a rejected login), and an "
        "audit failure never changes the outcome of the request. Only metadata is stored — never passwords, "
        "raw audio, transcripts, or free-text answers."
    ))
    rows = [
        ("Account", "USER_REGISTERED, LOGIN_SUCCESS, LOGIN_FAILED, TOKEN_REFRESHED, TOKEN_REFRESH_FAILED, PASSWORD_CHANGED, PROFILE_UPDATED"),
        ("Assessment & ML", "ASSESSMENT_CREATED, PREDICTION_RUN, RAG_QUERY"),
        ("Modalities", "FACIAL_ANALYZED, VOICE_ANALYZED, VOICE_SESSION_STARTED, MULTIMODAL_ASSESSED"),
        ("Sessions", "MULTIMODAL_SESSION_CREATED, MULTIMODAL_SESSION_FINALIZED, MULTIMODAL_SESSION_CANCELLED, CONVERSATION_STARTED, CONVERSATION_ENDED"),
        ("Tracker", "TRACKER_READING_INGESTED, TRACKER_ASSESSMENT_CREATED"),
        ("Administration", "ADMIN_USER_UPDATED"),
    ]
    story.append(table(["Area", "Recorded actions"], rows, [3.4 * cm, 13.6 * cm], first_col_bold=True))
    return story


def data_model():
    story = []
    start_section(story, "6. Data Model & Persistence")
    story.append(para(
        "The schema is intentionally compact: nine tables cover identity, questionnaire data, predictions, "
        "explanations, RAG logs, facial readings, multimodal results, tracker history, and audit events. "
        "Flexible payloads (SHAP drivers, LIME rules, class probabilities, modality details) are stored as "
        "JSON; everything used for filtering, ownership, or ordering is a first-class column."
    ))
    story.append(figure("fig_data_model.png",
                        "Figure 6.1 — Entity overview: every user-owned table carries a user_id; predictions, explanations, and RAG logs form a chain from assessment to recommendation."))
    story.append(h2("6.1 Table reference"))
    rows = [
        ("<b>users</b>", "Identity and access", "id, email (unique), full_name, hashed_password, role, is_active, is_verified, avatar_url, timestamps", "Root of all ownership."),
        ("<b>stress_assessments</b>", "Questionnaire + physiology snapshot", "10 PSS items, total_pss, heart_rate, hrv_sdnn, sleep, activity, workload, screen time, breaks, sentiment, anxiety, notes", "user_id → users; 1–N predictions."),
        ("<b>predictions</b>", "Model output", "predicted_class_id, stress_level, confidence_score, class_probabilities (JSON)", "assessment_id → assessments; 1–1 explanation log; 1–N RAG logs."),
        ("<b>explainability_logs</b>", "Stored local explanations", "shap_top_drivers (JSON), lime_rules (JSON)", "prediction_id → predictions; user_id → users."),
        ("<b>rag_coping_logs</b>", "Retrieval audit", "query_text, retrieved_interventions (JSON)", "prediction_id (optional) → predictions; user_id → users."),
        ("<b>facial_analyses</b>", "Face scan result", "dominant_emotion, emotion_probabilities, stress_score, stress_level, confidence_score, model, face_detected, num_faces, source", "user_id → users; optional source for multimodal."),
        ("<b>multimodal_assessments</b>", "Fused result", "overall_score, overall_category, confidence, fusion_method/version, available/missing modalities, modality_results, factors, limitations, transcript", "user_id → users; optional assessment_id and facial_reading_id."),
        ("<b>tracker_readings</b>", "Immutable wearable history", "source, device_name, recorded_at, HR, HRV, sleep, activity, workload, screen time, breaks, sentiment, anxiety", "user_id → users; append-only."),
        ("<b>audit_logs</b>", "Security trail", "user_id (nullable), action, ip_address, details (JSON), created_at", "No hard FK; retains events even if a user is removed."),
    ]
    story.append(table(["Table", "Purpose", "Key columns", "Relationships"], rows,
                       [3.0 * cm, 3.3 * cm, 7.1 * cm, 3.6 * cm]))
    story.append(h2("6.2 Persistence rules"))
    story.extend(bullets([
        "<b>One async session per request.</b> The dependency yields a session, the endpoint/service commits or rolls back, and the session closes.",
        "<b>UUID string keys.</b> IDs are generated in Python before insert, which keeps them portable across SQLite and PostgreSQL.",
        "<b>JSON for variable shapes.</b> Class probabilities, SHAP drivers, LIME rules, modality results, and retrieved interventions do not need a rigid relational schema.",
        "<b>Append-only history.</b> Tracker readings and audit logs are inserted, never updated in place. Assessments and predictions are also immutable snapshots.",
        "<b>Ownership columns are indexed.</b> Every user-owned table has an indexed <font face='Mono'>user_id</font>; timeline queries also index <font face='Mono'>created_at</font>.",
    ]))
    story.append(h2("6.3 Storage engines"))
    rows = [
        ("Local development", "SQLite via <font face='Mono'>aiosqlite</font>", "<font face='Mono'>sqlite+aiosqlite:///./stress_ai.db</font>; zero-setup, single file."),
        ("Docker / production", "PostgreSQL 15 via <font face='Mono'>asyncpg</font>", "Schema bootstrapped from <font face='Mono'>database/init.sql</font>; named <font face='Mono'>pgdata</font> volume."),
        ("Connection pool", "SQLAlchemy async engine", "<font face='Mono'>pool_size=10</font>, <font face='Mono'>max_overflow=20</font>, <font face='Mono'>pool_pre_ping=True</font>."),
    ]
    story.append(table(["Environment", "Engine", "Notes"], rows, [3.4 * cm, 5.2 * cm, 8.4 * cm], first_col_bold=True))
    story.append(h2("6.4 Privacy and retention"))
    rows = [
        ("Raw audio", "Never stored", "Decoded in memory, analyzed, then dropped."),
        ("Webcam frames", "Never stored", "Decoded in memory; only the derived emotion probabilities and stress score are persisted."),
        ("Conversation", "In-memory only", "Sessions expire after 30 idle minutes and are dropped; no transcript table."),
        ("Voice transcript", "Optional, in multimodal record", "Stored only when the user supplies or requests transcription for a multimodal assessment."),
        ("Assessment notes", "Stored", "User-entered free text; treated as sensitive and returned only to the owner."),
        ("Audit logs", "Metadata only", "Action, user ID, IP, and small details; no passwords, audio, transcripts, or answers."),
    ]
    story.append(table(["Data", "Retention", "Detail"], rows, [3.4 * cm, 4.2 * cm, 9.4 * cm], first_col_bold=True))
    return story


def assessment_pipeline():
    story = []
    start_section(story, "7. Assessment → Prediction → Explanation → Coping")
    story.append(para(
        "This is the core workflow of the application. It begins with a questionnaire submission and ends "
        "with a ranked set of coping interventions. Each stage is deterministic given the same inputs and "
        "model artifacts, and each intermediate result is persisted or returned so the user can inspect it."
    ))
    story.append(figure("fig_ml_pipeline.png",
                        "Figure 7.1 — The prediction pipeline: assessment, feature engineering, preprocessing, classifier, local explanations, global importance, and RAG retrieval."))
    story.append(h2("7.1 Step 1 — PSS-10 scoring"))
    story.append(para(
        "The PSS-10 asks ten questions about the past month, each scored 0–4. Items 4, 5, 7, and 8 are "
        "positively worded and must be reverse-scored. The backend computes the total itself; the client "
        "cannot submit a precomputed total."
    ))
    story.append(code_block(
        "reverse_items = [q4, q5, q7, q8]\n"
        "normal_items  = [q1, q2, q3, q6, q9, q10]\n\n"
        "total_pss = sum(normal_items) + sum(4 - item for item in reverse_items)\n"
        "# range: 0–40"
    ))
    story.append(para(
        "All questionnaire fields are optional. Unanswered items are filled with the neutral value <b>2</b> "
        "before scoring, so a completely blank form produces <font face='Mono'>total_pss = 20</font> rather "
        "than a missing value. Physiological and workload fields also have neutral defaults, which keeps the "
        "25-feature vector complete for the model. The assessment is stored with the actual submitted values "
        "and the computed total."
    ))
    story.append(h2("7.2 Input fields and defaults"))
    rows = [
        ("PSS-10 items", "q1 … q10", "0–4", "2", "Questionnaire; reverse 4, 5, 7, 8"),
        ("Heart rate", "heart_rate", "40–160 bpm", "72", "Physiological"),
        ("HRV (SDNN)", "hrv_sdnn", "10–150 ms", "55", "Autonomic indicator"),
        ("Sleep duration", "sleep_hours", "1–14 h", "7.0", "Recovery"),
        ("Sleep efficiency", "sleep_efficiency", "20–100 %", "85", "Recovery quality"),
        ("Physical activity", "physical_activity_min", "0–300 min", "30", "Movement"),
        ("Work hours", "work_hours", "0–20 h", "8.0", "Workload"),
        ("Screen time", "screen_time_hours", "0–20 h", "6.0", "Workload"),
        ("Breaks", "breaks_per_day", "0–20", "4", "Recovery opportunity"),
        ("Sentiment", "sentiment_score", "−1 … +1", "0.2", "Mood balance"),
        ("Anxiety", "anxiety_score", "0–10", "4.0", "Self-report"),
        ("Notes", "notes", "free text", "none", "Optional context"),
    ]
    story.append(table(["Input", "Field", "Range", "Default", "Meaning"], rows,
                       [3.4 * cm, 4.2 * cm, 3.0 * cm, 2.0 * cm, 4.4 * cm], first_col_bold=True))
    story.append(para(
        "The assessment schema also accepts <font face='Mono'>tracker_*</font> variants for real-time "
        "wearable values. When present, they take precedence over the manually entered values; explicit "
        "<font face='Mono'>None</font> checks preserve legitimate zero values such as zero breaks per day."
    ))
    story.append(h2("7.3 Step 2 — Feature engineering"))
    rows = [
        ("<font face='Mono'>hrv_to_hr_ratio</font>", "hrv_sdnn / (heart_rate + 1e−5)", "Autonomic balance: higher HRV relative to heart rate is generally better."),
        ("<font face='Mono'>sleep_deficiency_index</font>", "max(0, 8 − sleep_hours) × 0.7 + ((100 − sleep_efficiency)/100) × 3.0", "Sleep debt plus efficiency loss."),
        ("<font face='Mono'>work_stress_factor</font>", "(work_hours + screen_time_hours) / (max(1, breaks_per_day) × 2.0)", "Overload relative to recovery opportunities."),
        ("<font face='Mono'>composite_strain_index</font>", "(total_pss/40)×0.35 + (anxiety/10)×0.25 + (1 − (sentiment+1)/2)×0.20 + sleep_deficiency×0.20", "Bio-psychosocial strain summary."),
    ]
    story.append(table(["Engineered feature", "Formula", "Interpretation"], rows,
                       [4.5 * cm, 7.7 * cm, 4.8 * cm], first_col_bold=True))
    story.append(para(
        "Together with the 10 PSS items, total PSS, 10 physiological/workload/mood inputs, and these four "
        "derived features, the model receives a <b>25-dimensional vector</b>."
    ))
    story.append(h2("7.4 Step 3 — Preprocessing"))
    story.extend(bullets([
        "<b>Median imputation</b> fills any missing numeric value using the training median.",
        "<b>RobustScaler</b> centers and scales using median and interquartile range, reducing the influence of outliers.",
        "<b>Stratified split</b> preserves the class distribution between training and test sets (75/25).",
        "The fitted imputer and scaler are persisted as <font face='Mono'>preprocessor.joblib</font> and reused at inference; the same transformation is applied to every request.",
    ]))
    story.append(h2("7.5 Step 4 — Model selection"))
    story.append(para(
        "Three tree-based classifiers are trained and compared with 5-fold stratified cross-validation. "
        "The selection metric is macro F1, which weights each stress class equally and avoids the majority "
        "class dominating the choice."
    ))
    rows = [
        ("RandomForest", "150 trees, max depth 10, min samples split 4", "0.8234"),
        ("GradientBoosting", "Sequential boosted trees", "0.8231"),
        ("XGBoost", "Gradient-boosted trees with regularization", "<b>0.8246</b> (selected)"),
    ]
    story.append(table(["Candidate", "Configuration", "Mean CV macro F1"], rows,
                       [4.2 * cm, 8.8 * cm, 4.0 * cm], first_col_bold=True, center_cols=(2,)))
    story.append(para(
        "The dataset contains <b>3,000 synthetic rows</b> with class distribution 450 Low, 1,500 Moderate, "
        "750 High, and 300 Severe. The held-out test set is 600 rows: 90 / 300 / 150 / 60."
    ))
    story.append(h2("7.6 Step 5 — Held-out performance"))
    rows = [
        ("Accuracy", "86.33%"),
        ("Macro precision", "86.02%"),
        ("Macro recall", "83.17%"),
        ("Macro F1", "84.45%"),
        ("ROC-AUC (macro, one-vs-rest)", "97.43%"),
    ]
    story.append(table(["Metric", "Value"], rows, [7.0 * cm, 10.0 * cm], first_col_bold=True))
    story.append(Spacer(1, 0.2 * cm))
    story.append(para("<b>Confusion matrix (rows = actual, columns = predicted):</b>", "body_left"))
    cm_rows = [
        ("Actual Low", "72", "18", "0", "0"),
        ("Actual Moderate", "12", "272", "16", "0"),
        ("Actual High", "0", "16", "128", "6"),
        ("Actual Severe", "0", "0", "14", "46"),
    ]
    story.append(table(["", "Pred. Low", "Pred. Moderate", "Pred. High", "Pred. Severe"], cm_rows,
                       [3.8 * cm, 3.0 * cm, 3.6 * cm, 3.2 * cm, 3.4 * cm],
                       first_col_bold=True, center_cols=(1, 2, 3, 4)))
    rows = [
        ("Low", "90", "80.00%"),
        ("Moderate", "300", "90.67%"),
        ("High", "150", "85.33%"),
        ("Severe", "60", "76.67%"),
    ]
    story.append(table(["Class", "Support", "Per-class accuracy"], rows,
                       [5.0 * cm, 5.0 * cm, 7.0 * cm], first_col_bold=True, center_cols=(1, 2)))
    story.append(para(
        "Severe stress is the hardest class (76.67%), which is expected given its smaller support (60 test "
        "rows) and the ordinal boundary with High. The model is a decision-support signal, not a diagnostic "
        "instrument; the UI always presents confidence and explanations alongside the label."
    ))
    story.append(h2("7.7 Step 6 — Prediction output"))
    story.append(para(
        "The predictor returns a class ID, the stress label, the probability of the predicted class "
        "(<font face='Mono'>confidence_score</font>), and the full probability distribution. The prediction "
        "row is committed, then the SHAP/LIME log is committed separately. The API response can include the "
        "explanation and RAG payload inline; the detail endpoint reconstructs them from storage."
    ))
    story.append(code_block(
        "{\n"
        "  \"predicted_class_id\": 3,\n"
        "  \"stress_level\": \"Severe\",\n"
        "  \"confidence_score\": 0.999,\n"
        "  \"class_probabilities\": {\n"
        "    \"Low\": 0.0, \"Moderate\": 0.0001,\n"
        "    \"High\": 0.0008, \"Severe\": 0.999\n"
        "  }\n"
        "}"
    ))
    story.append(h2("7.8 Step 7 — SHAP and LIME"))
    story.append(para(
        "<b>SHAP</b> answers “how much did each feature move this prediction?” The engine prefers "
        "<font face='Mono'>shap.TreeExplainer</font> for tree models and falls back to "
        "<font face='Mono'>KernelExplainer</font> for models it cannot explain exactly. For a multi-class "
        "model, it extracts the SHAP values for the predicted class, sanitizes non-finite values, and ranks "
        "features by absolute impact. Each driver is labelled <font face='Mono'>increases_stress</font> or "
        "<font face='Mono'>reduces_stress</font>."
    ))
    story.append(para(
        "<b>LIME</b> fits a local linear surrogate around the instance and returns up to seven if-then rules. "
        "The rules are computed in the model's scaled feature space; the frontend maps feature names to "
        "plain-language labels and uses the rule direction to describe whether a factor is raised or low. "
        "The numeric thresholds are therefore model-space values, not raw clinical units — a limitation "
        "documented in section 16."
    ))
    story.append(h2("7.9 Step 8 — Global feature importance"))
    story.append(para(
        "The global view is not a single local explanation relabelled. It computes <b>mean absolute SHAP</b> "
        "across a 200-row sample of the training distribution, aggregates over all classes, and caches the "
        "result for the lifetime of the predictor. The API exposes it at "
        "<font face='Mono'>GET /api/v1/explainability/global</font>."
    ))
    rows = [
        ("total_pss", "32.59%"),
        ("composite_strain_index", "15.91%"),
        ("anxiety_score", "15.54%"),
        ("hrv_sdnn", "8.29%"),
        ("hrv_to_hr_ratio", "7.94%"),
        ("sleep_hours", "2.60%"),
        ("sleep_efficiency", "2.47%"),
        ("sleep_deficiency_index", "1.70%"),
        ("work_stress_factor", "1.38%"),
        ("sentiment_score", "1.30%"),
    ]
    story.append(table(["Feature", "Share of mean |SHAP|"], rows,
                       [8.0 * cm, 9.0 * cm], first_col_bold=True))
    story.append(para(
        "The top five features account for roughly 80% of model-level importance. This matches the domain "
        "design: perceived stress, composite strain, anxiety, HRV, and the HRV/heart-rate ratio carry most "
        "of the signal."
    ))
    story.append(h2("7.10 Step 9 — RAG coping retrieval"))
    story.append(para(
        "The RAG engine builds a TF-IDF index over each intervention's title, category, summary, and target "
        "drivers. At query time it forms a text query from the stress level, the top SHAP driver names, the "
        "optional user query, and the optional facial emotion, then ranks by cosine similarity with additive "
        "boosts."
    ))
    story.append(code_block(
        "score = cosine_similarity(query, intervention)\n"
        "      + 0.25 × (number of matching SHAP drivers)\n"
        "      + 0.40 × (facial emotion matches target_emotions)\n"
        "      + 0.15 × (stress level matches stress_levels)\n\n"
        "top_k = 3"
    ))
    rows = [
        ("KB-CBT-01", "Cognitive Reframing for Perceived Overwhelm", "Cognitive Behavioral Therapy (CBT)"),
        ("KB-ANS-02", "Box Breathing & Vagus Nerve Stimulation", "Autonomic Nervous System Regulation"),
        ("KB-SLP-03", "Circadian Synchronization & Non-Sleep Deep Rest", "Sleep Hygiene & Recovery"),
        ("KB-WRK-04", "Pomodoro Ultradian Rhythm & Micro-Rest Breaks", "Workload & Screen Ergonomics"),
        ("KB-ACT-05", "Aerobic Somatic Tension Release", "Physical Activity & Somatic Discharge"),
        ("KB-MND-06", "Mindful Body Scan & Emotional Labeling", "Mindfulness & Affective Regulation"),
        ("KB-ANG-07", "Cool-Down Protocol for Anger & Irritability", "Anger Regulation"),
        ("KB-FEA-08", "Grounding & Worry Containment for Fear", "Fear & Anxiety Regulation"),
        ("KB-SAD-09", "Behavioural Activation for Low Mood", "Sadness & Mood Elevation"),
        ("KB-SUR-10", "Sensory Downtime After Overstimulation", "Surprise & Overstimulation Recovery"),
        ("KB-DIS-11", "Somatic Release for Disgust & Tension", "Disgust & Somatic Release"),
        ("KB-HAP-12", "Savoring & Positive Emotion Amplification", "Positive Emotion Preservation"),
    ]
    story.append(table(["ID", "Intervention", "Category"], rows,
                       [2.2 * cm, 9.0 * cm, 5.8 * cm], first_col_bold=True))
    story.append(h2("7.11 Worked example"))
    story.append(para(
        "The following example uses the sample input in <font face='Mono'>ml_engine/predict.py</font>: PSS "
        "total 28, heart rate 88.5 bpm, HRV 32 ms, 5 hours of sleep, 70% sleep efficiency, 15 minutes of "
        "activity, 11 work hours, 9.5 screen hours, 1 break, sentiment −0.45, and anxiety 8/10."
    ))
    rows = [
        ("Prediction", "Severe (class 3)"),
        ("Confidence", "99.9%"),
        ("Probabilities", "Low 0.0000 · Moderate 0.0001 · High 0.0008 · Severe 0.9990"),
        ("Top SHAP drivers", "total_pss (+1.949), composite_strain_index (+1.137), anxiety_score (+0.949), hrv_sdnn (+0.754), hrv_to_hr_ratio (+0.502)"),
        ("Top RAG matches", "Box Breathing & Vagus Nerve Stimulation (1.064); Cognitive Reframing for Perceived Overwhelm (0.735); Grounding & Worry Containment for Fear (0.728)"),
    ]
    story.append(table(["Result", "Value"], rows, [3.6 * cm, 13.4 * cm], first_col_bold=True))
    story.append(Spacer(1, 0.2 * cm))
    story.append(callout(
        "Reading the example correctly",
        "The model is confident about this pattern because the inputs sit deep in the Severe region of the "
        "synthetic training distribution. That does not make it a clinical diagnosis. The explanation shows "
        "which features drove the score; the coping cards offer next steps; and the limitations in section 16 "
        "explain why a single assessment should not be treated as a verdict.",
        accent=ROSE, bg=ROSE_L,
    ))
    story.append(h2("7.12 What the user sees"))
    rows = [
        ("My Results", "Stress label, confidence, probability bars, assessment context."),
        ("Why This Score", "Top SHAP drivers with direction, LIME rules in plain language, global importance chart."),
        ("Coping Help", "Top-3 intervention cards with category, summary, protocol, duration, difficulty, and evidence base."),
        ("My Trends", "Timeline of assessments and predictions, averages, and distribution."),
    ]
    story.append(table(["Page", "Content"], rows, [4.0 * cm, 13.0 * cm], first_col_bold=True))
    return story


def multimodal_assessment():
    story = []
    start_section(story, "8. Multimodal Assessment")
    story.append(para(
        "The multimodal layer combines the questionnaire, voice, and facial pipelines into one provisional "
        "estimate. It does not replace any of them: each modality is scored independently, its own confidence "
        "is preserved, and the fusion explicitly reports which inputs were available and which were missing."
    ))
    story.append(figure("fig_multimodal.png",
                        "Figure 8.1 — Availability gate and confidence×decisiveness fusion. Missing modalities are excluded, never zero-filled."))
    story.append(h2("8.1 The three modalities"))
    rows = [
        ("Questionnaire", "Perceived stress over the past month", "PSS-10 total / 40 → 0–1; official bands Low ≤13, Moderate ≤26, High >26", "Instrument confidence; ML prediction is corroboration, not a separate vote."),
        ("Voice", "Acoustic tone and words in the moment", "Acoustic score + language score fused inside one modality → 0–1", "Heuristic confidence from audio quality and evidence strength."),
        ("Facial", "Expression in the moment", "FER+ emotion probabilities → weighted stress score 0–100 → 0–1", "Maximum emotion probability as confidence."),
    ]
    story.append(table(["Modality", "Construct", "Score", "Confidence"], rows,
                       [2.6 * cm, 4.6 * cm, 6.6 * cm, 3.2 * cm], first_col_bold=True))
    story.append(para(
        "Voice's internal acoustic+text fusion counts as <b>one</b> modality; the two signals are not "
        "double-counted at the outer fusion. The questionnaire recalls the past month while voice and face "
        "capture the current moment — related but distinct constructs, preserved as separate interpretations."
    ))
    story.append(h2("8.2 Fusion mathematics"))
    story.append(code_block(
        "For each available modality i:\n"
        "  weight_i = max(0.05, confidence_i) × (0.5 + |score_i − 0.5| × 2)\n\n"
        "Normalize weights to sum to 1.\n"
        "If 2+ modalities: clamp any weight above 0.70 and redistribute the excess.\n\n"
        "fused_score = Σ weight_i × score_i\n"
        "fused_confidence = clamp(Σ weight_i × confidence_i, 0.15, 0.95)"
    ))
    story.append(para(
        "The decisiveness term rewards modalities that take a clear position (far from 0.5) and prevents a "
        "low-confidence neutral reading from cancelling strong evidence elsewhere. The 70% clamp ensures that "
        "when multiple modalities contribute, no single one can dominate completely."
    ))
    story.append(h2("8.3 Fused bands"))
    rows = [
        ("Low", "score < 0.33"),
        ("Moderate", "0.33 ≤ score < 0.60"),
        ("High", "0.60 ≤ score < 0.80"),
        ("Severe", "score ≥ 0.80"),
    ]
    story.append(table(["Band", "Rule"], rows, [5.0 * cm, 12.0 * cm], first_col_bold=True))
    story.append(h2("8.4 Availability and honesty rules"))
    story.extend(bullets([
        "Only modalities with a real score enter the fusion. Missing inputs are recorded in <font face='Mono'>missing_modalities</font> and excluded — never replaced with 0 or 0.5.",
        "A single-modality result is explicitly labelled “Based on voice only — add other inputs for a fuller picture.”",
        "Voice and facial confidences are heuristic, not calibrated probabilities; the fused result is labelled provisional/experimental.",
        "The response includes per-modality detail, contributing factors, explicit limitations, and a non-diagnostic note.",
        "No raw audio or webcam frame is persisted by the multimodal layer; it stores references, numeric results, and an optional transcript.",
    ]))
    story.append(h2("8.5 Synchronized session API"))
    story.append(para(
        "In addition to the one-shot <font face='Mono'>POST /multimodal/assess</font>, the backend supports a "
        "synchronized session so a client can collect modalities over time and preview the fused result before "
        "finalizing. Sessions are in-memory, owned by the creating user, and dropped when finalized or cancelled."
    ))
    rows = [
        ("POST <font face='Mono'>/multimodal/sessions</font>", "Create a collecting session."),
        ("GET <font face='Mono'>/multimodal/sessions/{id}</font>", "Read session state and modality status."),
        ("POST <font face='Mono'>…/voice</font>", "Score voice and store the slot."),
        ("POST <font face='Mono'>…/face</font>", "Score a fresh frame or attach a stored facial reading."),
        ("POST <font face='Mono'>…/questionnaire</font>", "Score an existing assessment."),
        ("GET <font face='Mono'>…/live</font>", "Provisional fused view without persisting."),
        ("POST <font face='Mono'>…/finalize</font>", "Fuse, explain, recommend, and persist one record."),
        ("DELETE <font face='Mono'>/multimodal/sessions/{id}</font>", "Cancel and drop the session."),
    ]
    story.append(table(["Endpoint", "Purpose"], rows, [8.0 * cm, 9.0 * cm]))
    story.append(h2("8.6 What is persisted"))
    story.append(para(
        "A finalized record in <font face='Mono'>multimodal_assessments</font> contains the fused score, "
        "category, confidence, fusion method/version, available and missing modalities, per-modality results, "
        "contributing factors, limitations, and optional assessment/facial references plus the voice transcript. "
        "Recommendations are recomputed from the stored category and transcript when the detail view is opened, "
        "so they always match the original run without duplicating the knowledge base in the row."
    ))
    return story


def modality_modules():
    story = []
    start_section(story, "9. Voice, Facial, Conversation & Tracker Modules")
    story.append(para(
        "These modules add signals beyond the questionnaire. They share a common philosophy: process in "
        "memory, persist only derived results, state confidence honestly, and keep the API responsive by "
        "moving CPU-heavy work off the event loop."
    ))
    story.append(h2("9.1 Voice stress analysis"))
    story.extend(numbered([
        "<b>Decode</b> — accept base64 audio (optionally a data URL), decode to PCM; use ffmpeg as a fallback for browser formats that librosa cannot read directly.",
        "<b>Voice activity detection</b> — measure level and speech presence; silence or steady noise returns an explicitly insufficient result rather than a fabricated score.",
        "<b>Feature extraction</b> — pitch (mean, standard deviation, range, variation), energy (mean, standard deviation), speech/silence ratio, zero-crossing rate, spectral centroid/bandwidth/rolloff, 13 MFCCs, jitter, and shimmer.",
        "<b>Acoustic scoring</b> — nine weighted indicators produce a 0–1 score; a guarded sad-tone lift catches low-arousal, flat delivery without letting background hiss trigger it.",
        "<b>Language scoring</b> — the same contextual analyzer handles typed or transcribed words: keyword families, negation/context, severe phrases, help-seeking, and an emotion hint.",
        "<b>Fusion</b> — acoustic and text scores are combined with confidence × decisiveness; the text weight is clamped to 30–70% so neither signal vanishes.",
        "<b>Output</b> — score, level (Low <0.33, Moderate <0.60, High otherwise), confidence, features, transcript, VAD details, explanation, and RAG suggestions.",
    ]))
    rows = [
        ("Pitch variation", "0.15", "Range relative to mean pitch"),
        ("Pitch mean", "0.15", "Elevated pitch relative to 300 Hz"),
        ("Energy variability", "0.15", "Standard deviation / mean energy"),
        ("Speech/silence ratio", "0.10", "Proportion of low-energy frames"),
        ("Zero-crossing rate", "0.10", "Noisiness / tension proxy"),
        ("Spectral centroid", "0.08", "Brightness of the voice spectrum"),
        ("MFCC 1", "0.07", "Gross spectral envelope"),
        ("Jitter", "0.10", "Pitch-period instability"),
        ("Shimmer", "0.10", "Amplitude instability"),
    ]
    story.append(table(["Acoustic indicator", "Weight", "What it captures"], rows,
                       [5.0 * cm, 2.5 * cm, 9.5 * cm], first_col_bold=True, center_cols=(1,)))
    story.append(para(
        "Voice is available through <font face='Mono'>POST /voice/analyze</font> for a single recording and "
        "through <font face='Mono'>/voice/start</font>, <font face='Mono'>/voice/turn</font>, and "
        "<font face='Mono'>/voice/session/{id}</font> for a guided conversation. The session manager is "
        "in-memory, TTL-bound, and owned by the authenticated user."
    ))
    story.append(h2("9.2 Speech-to-text providers"))
    rows = [
        ("<font face='Mono'>none</font>", "No provider configured", "Endpoint returns 503; it never invents a transcript."),
        ("<font face='Mono'>local</font>", "faster-whisper on the server", "No API key; audio never leaves the host; model downloads once."),
        ("<font face='Mono'>openai</font>", "OpenAI Whisper API", "Requires <font face='Mono'>STT_OPENAI_API_KEY</font>; key stays in backend env."),
    ]
    story.append(table(["Provider", "Implementation", "Behaviour"], rows,
                       [2.8 * cm, 5.2 * cm, 9.0 * cm], first_col_bold=True))
    story.append(para(
        "Transcription is a fallback for browsers whose Web Speech API is unavailable or blocked. Audio is "
        "transcribed in memory and dropped; nothing is written to disk. The frontend records with "
        "MediaRecorder and uploads a multipart form."
    ))
    story.append(h2("9.3 Facial expression analysis"))
    story.extend(numbered([
        "<b>Decode</b> — accept a base64 image (JPEG/PNG), enforce a 4 MB limit, and decode with OpenCV.",
        "<b>Detect</b> — downscale to at most 640 px, equalize the grayscale image, and run the bundled Haar cascade; keep the largest face.",
        "<b>Classify</b> — crop with a 15% margin, resize to 64×64, and run the FER+ ONNX model to get eight emotion probabilities. The model expects raw 0–255 float input, not normalized values.",
        "<b>Map to stress</b> — compute the probability-weighted sum of the emotion stress priors (0–100), then band it: Low <35, Moderate <60, High <80, Severe ≥80.",
        "<b>Persist</b> — store the dominant emotion, probabilities, score, level, confidence (maximum probability), model name, face count, and source. Frames are never stored.",
    ]))
    rows = [
        ("happiness", "8"), ("neutral", "30"), ("surprise", "48"), ("contempt", "56"),
        ("sadness", "66"), ("fear", "75"), ("disgust", "81"), ("anger", "88"),
    ]
    story.append(table(["Emotion", "Stress prior (0–100)", "Emotion", "Stress prior (0–100)"],
                       [(rows[i][0], rows[i][1], rows[i+1][0], rows[i+1][1]) for i in range(0, 8, 2)],
                       [4.2 * cm, 4.3 * cm, 4.2 * cm, 4.3 * cm], center_cols=(1, 3)))
    story.append(para(
        "Inference runs through <font face='Mono'>asyncio.to_thread</font> on a shared, thread-safe analyzer "
        "singleton, so a slow frame does not block the event loop. The pipeline is stateless per call and can "
        "scale across Uvicorn workers. Endpoints: <font face='Mono'>POST /facial/analyze</font> and "
        "<font face='Mono'>GET /facial/history</font>."
    ))
    story.append(h2("9.4 Conversation companion"))
    story.append(para(
        "The companion is a supportive, non-clinical chat experience. Sessions live in memory with a 30-minute "
        "idle TTL and are bound to the authenticated user. Each session remembers turns, user-stated facts, "
        "preferences (for example, “just want to talk, no advice”), recent phrasings to avoid repetition, and "
        "an optional stress context passed by the client."
    ))
    story.append(para(
        "Response generation has two paths with the same contract: an optional OpenAI-compatible LLM when "
        "<font face='Mono'>CONVERSATION_LLM_API_KEY</font> is configured, and a deterministic offline "
        "compositional generator that works without keys or network. Stress context only adapts tone and "
        "suggestions; it never dictates the reply, and uncertain predictions are treated as unknown. The "
        "module includes safety checks and a non-diagnostic stance."
    ))
    rows = [
        ("POST <font face='Mono'>/conversation/start</font>", "Create a session and return a warm greeting."),
        ("POST <font face='Mono'>/conversation/message</font>", "One user message → supportive reply, optional activity, updated facts."),
        ("GET <font face='Mono'>/conversation/{id}</font>", "History and remembered facts for the owner."),
        ("DELETE <font face='Mono'>/conversation/{id}</font>", "End warmly and drop the session."),
    ]
    story.append(table(["Endpoint", "Purpose"], rows, [7.2 * cm, 9.8 * cm]))
    story.append(h2("9.5 Wearable tracker"))
    story.append(para(
        "The tracker accepts timestamped snapshots from a wearable or manual entry. Readings are immutable "
        "history rows: a new reading is always a new row, never an in-place merge. The same call can optionally "
        "create an assessment, in which case the tracker metrics are copied into the assessment's physiological "
        "and workload columns and the PSS items are filled with neutral defaults (total 20)."
    ))
    rows = [
        ("POST <font face='Mono'>/tracker/ingest</font>", "Store one reading; returns the saved row."),
        ("POST <font face='Mono'>/tracker/ingest-with-assessment</font>", "Store a reading and create a neutral-default assessment."),
        ("GET <font face='Mono'>/tracker/history</font>", "Recent readings, newest first, owned by the caller."),
        ("GET <font face='Mono'>/tracker/latest</font>", "Most recent reading or null."),
    ]
    story.append(table(["Endpoint", "Purpose"], rows, [8.0 * cm, 9.0 * cm]))
    story.append(h2("9.6 Reports"))
    story.append(para(
        "The CSV report exports the user's assessment history with assessment ID, date, PSS total, heart rate, "
        "HRV, sleep, activity, work, screen time, sentiment, and anxiety. It is generated in memory and returned "
        "as a download; no report file is persisted on the server."
    ))
    return story


def analytics_admin():
    story = []
    start_section(story, "10. Analytics, Admin & Audit")
    story.append(para(
        "Analytics turn stored assessments, predictions, facial readings, and multimodal records into "
        "user-facing trends and system-wide operational metrics. The admin panel exposes user management and "
        "the audit trail without exposing other users' health data."
    ))
    story.append(h2("10.1 User analytics"))
    rows = [
        ("total_assessments", "Count of the user's assessments."),
        ("latest_stress_level", "Most recent predicted class."),
        ("average_pss_score / average_hrv_sdnn / average_sleep_hours", "Simple averages across assessments."),
        ("stress_distribution", "Counts by predicted class."),
        ("timeline_trends", "Date, level, PSS, HR, HRV, sleep, confidence."),
        ("Facial summary", "Total analyses, latest emotion/level/score, distribution."),
        ("Multimodal summary", "Total records, latest id/modalities/category/score/time, trend series."),
    ]
    story.append(table(["Field", "Meaning"], rows, [7.3 * cm, 9.7 * cm], first_col_bold=True))
    story.append(h2("10.2 Admin analytics"))
    rows = [
        ("total_users", "All registered accounts."),
        ("total_assessments / total_predictions", "System-wide counts."),
        ("total_facial_analyses", "System-wide face scans."),
        ("system_stress_breakdown", "Predicted class distribution across all users."),
        ("active_users_7d", "Users with activity in the last seven days."),
        ("model_performance_summary", "Loaded from <font face='Mono'>eval_metrics.json</font>: accuracy, precision, recall, F1, ROC-AUC, confusion matrix."),
    ]
    story.append(table(["Field", "Meaning"], rows, [6.2 * cm, 10.8 * cm], first_col_bold=True))
    story.append(h2("10.3 Admin panel capabilities"))
    rows = [
        ("List users", "Paginated account list with email, name, role, active, verified, and creation date."),
        ("Update user", "Change role (admin / clinician / user), active status, verification status, and full name."),
        ("Audit logs", "Newest-first event stream with action filter, user email, IP address, and JSON details."),
        ("System analytics", "Aggregate counts, stress breakdown, active users, and model performance."),
    ]
    story.append(table(["Capability", "Detail"], rows, [4.4 * cm, 12.6 * cm], first_col_bold=True))
    story.append(para(
        "Admin routes never return another user's assessments, predictions, explanations, or multimodal "
        "records. The panel is operational, not a clinical review interface. A future clinician workflow would "
        "need explicit patient-sharing grants rather than broad admin access."
    ))
    story.append(h2("10.4 Audit trail design"))
    story.extend(bullets([
        "Each event is written in its own short-lived session, so a failed request can still leave a record.",
        "The audit writer never raises into the caller; a logging failure cannot break authentication or a prediction.",
        "IP address is taken from <font face='Mono'>X-Forwarded-For</font> (first hop) when present, otherwise the socket peer.",
        "Details are deliberately small metadata dictionaries — IDs, levels, sources, and changed fields.",
        "The admin endpoint supports filtering by exact action name and pagination via <font face='Mono'>skip</font>/<font face='Mono'>limit</font>.",
    ]))
    return story


def frontend_architecture():
    story = []
    start_section(story, "11. Frontend Architecture")
    story.append(para(
        "The frontend is a Next.js 14 App Router application written in TypeScript. Pages are client "
        "components because the experience is highly interactive: forms, live webcam capture, audio recording, "
        "charts, and chat. All data access goes through a single typed Axios client, and route protection is "
        "handled by an auth context that reads the locally stored session."
    ))
    story.append(h2("11.1 Route structure"))
    rows = [
        ("Public", "<font face='Mono'>/</font>, <font face='Mono'>/login</font>, <font face='Mono'>/register</font>", "Landing, sign-in, sign-up."),
        ("Protected", "<font face='Mono'>/dashboard</font>", "Latest level, quick actions, recent trends."),
        ("Protected", "<font face='Mono'>/assessment</font>", "PSS-10 and physiology form; submits then runs prediction."),
        ("Protected", "<font face='Mono'>/predictions</font>", "Assessment/prediction history and detail."),
        ("Protected", "<font face='Mono'>/explainability</font>", "SHAP bars, LIME rules, global importance."),
        ("Protected", "<font face='Mono'>/rag-coping</font>", "Intervention cards and query controls."),
        ("Protected", "<font face='Mono'>/analytics</font>", "Trends, distributions, facial/multimodal summaries."),
        ("Protected", "<font face='Mono'>/facial</font>", "Webcam capture and live emotion display."),
        ("Protected", "<font face='Mono'>/conversation</font>", "Companion chat and activities."),
        ("Protected", "<font face='Mono'>/tracker</font>", "Manual/device-style tracker ingestion."),
        ("Admin", "<font face='Mono'>/admin</font>", "Users, roles, status, audit logs."),
        ("Protected", "<font face='Mono'>/settings</font>", "Profile, password, preferences."),
    ]
    story.append(table(["Access", "Route", "Purpose"], rows,
                       [2.2 * cm, 5.2 * cm, 9.6 * cm], first_col_bold=True))
    story.append(h2("11.2 Auth context and route protection"))
    story.append(para(
        "<font face='Mono'>AuthProvider</font> loads the cached user from <font face='Mono'>localStorage</font>, "
        "calls <font face='Mono'>GET /auth/me</font> to validate the session, and exposes "
        "<font face='Mono'>user</font>, <font face='Mono'>loading</font>, <font face='Mono'>logout</font>, and "
        "<font face='Mono'>refreshUser</font>. Public paths are <font face='Mono'>/</font>, "
        "<font face='Mono'>/login</font>, and <font face='Mono'>/register</font>; any other path redirects to "
        "login when there is no valid session. The admin page additionally checks <font face='Mono'>role == \"admin\"</font>."
    ))
    story.append(h2("11.3 API client and silent refresh"))
    story.extend(bullets([
        "The base URL comes from <font face='Mono'>NEXT_PUBLIC_API_URL</font> (default <font face='Mono'>http://localhost:8000/api/v1</font>).",
        "A request interceptor reads the access token and sets <font face='Mono'>Authorization: Bearer …</font>.",
        "A response interceptor catches 401, calls <font face='Mono'>POST /auth/refresh</font> once, and retries the original request once.",
        "Refresh is de-duplicated through a shared promise, so concurrent 401s do not trigger multiple refresh calls.",
        "If refresh fails, the session is cleared and the original error is rejected; the auth provider redirects to login.",
        "Auth calls themselves are excluded from the retry loop to avoid recursion.",
        "The retry path handles both <font face='Mono'>AxiosHeaders</font> (via <font face='Mono'>.set()</font>) and plain header objects.",
    ]))
    story.append(h2("11.4 Shared components"))
    rows = [
        ("Sidebar / Navbar", "Navigation, active route highlighting, user menu, logout."),
        ("GlassCard / StatCard", "Consistent surfaces and headline metrics."),
        ("StressGauge", "Visual stress level and score."),
        ("ShapBarChart", "Signed feature contributions with direction."),
        ("LimeImpactList", "Local rules translated into plain-language sentences."),
        ("RagInterventionCard", "Title, category, summary, protocol, duration, difficulty, evidence."),
        ("VoicePanel", "Recording, VAD/level feedback, transcript, acoustic result."),
        ("MultimodalPanel", "Modality availability, fused result, factors, limitations."),
        ("ConversationBot", "Chat turns, typing state, activities, safety-aware replies."),
    ]
    story.append(table(["Component", "Role"], rows, [4.6 * cm, 12.4 * cm], first_col_bold=True))
    story.append(h2("11.5 UX and accessibility principles"))
    story.extend(bullets([
        "<b>Plain language first.</b> Technical feature names and LIME rules are translated; levels carry a short explanation.",
        "<b>Progressive disclosure.</b> The headline score is visible first; drivers, probabilities, and limitations are available on demand.",
        "<b>Honest empty states.</b> Missing modalities, unavailable transcription, and insufficient audio are explained rather than silently scored.",
        "<b>Consistent visual language.</b> Dark slate background, indigo accents, rounded glass cards, and color-coded stress levels.",
        "<b>No clinical claims.</b> The UI frames results as self-awareness support and encourages professional help when stress is severe.",
    ]))
    story.append(h2("11.6 Build and rendering"))
    story.append(para(
        "The production build (<font face='Mono'>npm run build</font>) completes successfully. Pages that need "
        "browser APIs (webcam, MediaRecorder, localStorage) are client components; the root layout wraps the "
        "application in <font face='Mono'>AuthProvider</font> and applies the dark theme. The app talks directly "
        "to the API from the browser, so CORS must include the frontend origin."
    ))
    return story


def api_reference():
    story = []
    start_section(story, "12. API Reference")
    story.append(para(
        "The API is versioned under <font face='Mono'>/api/v1</font> and documented live at "
        "<font face='Mono'>/docs</font> (Swagger UI) and <font face='Mono'>/redoc</font>. All endpoints except "
        "health, register, login, and refresh require a bearer access token. The catalog below lists "
        "<b>50 routes</b>: 49 under <font face='Mono'>/api/v1</font> plus the root health check."
    ))
    story.append(h2("12.1 Conventions"))
    rows = [
        ("Base URL", "<font face='Mono'>http://localhost:8000/api/v1</font> (development)"),
        ("Auth header", "<font face='Mono'>Authorization: Bearer &lt;access_token&gt;</font>"),
        ("Content type", "<font face='Mono'>application/json</font> except audio/image multipart uploads"),
        ("IDs", "UUID strings"),
        ("Timestamps", "ISO-8601 with timezone"),
        ("Errors", "<font face='Mono'>{\"detail\": ...}</font>; 422 uses FastAPI's validation structure"),
        ("Pagination", "<font face='Mono'>skip</font> / <font face='Mono'>limit</font> or <font face='Mono'>limit</font> query parameters, depending on the endpoint"),
    ]
    story.append(table(["Property", "Value"], rows, [3.4 * cm, 13.6 * cm], first_col_bold=True))

    story.append(h2("12.2 Authentication and users"))
    rows = [
        ("POST", "/auth/register", "Create an account and return a token pair."),
        ("POST", "/auth/login", "Authenticate and return access + refresh tokens."),
        ("POST", "/auth/refresh", "Exchange a refresh token for a new pair."),
        ("GET", "/auth/me", "Return the current user."),
        ("GET", "/users/", "Admin: list users."),
        ("PUT", "/users/me", "Update own name/avatar."),
        ("POST", "/users/me/password", "Change own password."),
    ]
    story.append(api_table(rows))

    story.append(h2("12.3 Assessments, predictions, XAI, and RAG"))
    rows = [
        ("POST", "/assessments/", "Create a PSS-10 assessment; computes total server-side."),
        ("GET", "/assessments/", "List the caller's assessments."),
        ("GET", "/assessments/{assessment_id}", "Get one owned assessment."),
        ("POST", "/predictions/", "Run the model for an owned assessment; returns prediction + XAI + RAG."),
        ("GET", "/predictions/", "List the caller's predictions."),
        ("GET", "/predictions/{prediction_id}", "Prediction detail with stored XAI and RAG."),
        ("GET", "/explainability/global", "Cached mean |SHAP| global importance."),
        ("GET", "/explainability/{prediction_id}", "Stored SHAP drivers and LIME rules."),
        ("POST", "/rag/", "Retrieve coping interventions for an optional prediction/query/emotion."),
    ]
    story.append(api_table(rows))

    story.append(h2("12.4 Multimodal, voice, facial, conversation, tracker"))
    rows = [
        ("POST", "/multimodal/assess", "One-shot questionnaire + voice + face fusion."),
        ("GET", "/multimodal/", "List the caller's unified assessments."),
        ("GET", "/multimodal/{record_id}", "Get one unified assessment."),
        ("POST", "/multimodal/sessions", "Create a synchronized session."),
        ("GET", "/multimodal/sessions/{id}", "Session state and modality status."),
        ("DELETE", "/multimodal/sessions/{id}", "Cancel and drop the session."),
        ("POST", "/multimodal/sessions/{id}/voice", "Submit voice to a session."),
        ("POST", "/multimodal/sessions/{id}/face", "Submit a face frame or reading."),
        ("POST", "/multimodal/sessions/{id}/questionnaire", "Submit an assessment."),
        ("GET", "/multimodal/sessions/{id}/live", "Provisional fused view."),
        ("POST", "/multimodal/sessions/{id}/finalize", "Finalize and persist."),
        ("POST", "/voice/analyze", "Analyze one audio recording."),
        ("POST", "/voice/start", "Start a guided voice session."),
        ("POST", "/voice/turn", "Process one voice turn."),
        ("GET", "/voice/session/{session_id}", "Voice session status."),
        ("POST", "/voice/transcribe", "Server-side speech-to-text fallback."),
        ("GET", "/voice/transcribe/status", "STT provider status."),
        ("POST", "/facial/analyze", "Analyze a base64 image frame."),
        ("GET", "/facial/history", "List the caller's facial readings."),
        ("POST", "/conversation/start", "Start a companion session."),
        ("POST", "/conversation/message", "Send one message."),
        ("GET", "/conversation/{session_id}", "History and remembered facts."),
        ("DELETE", "/conversation/{session_id}", "End the session."),
        ("POST", "/tracker/ingest", "Store one tracker reading."),
        ("POST", "/tracker/ingest-with-assessment", "Store a reading and create an assessment."),
        ("GET", "/tracker/history", "Recent tracker readings."),
        ("GET", "/tracker/latest", "Most recent tracker reading."),
    ]
    story.append(api_table(rows))

    story.append(h2("12.5 Analytics, admin, reports, health"))
    rows = [
        ("GET", "/analytics/user", "User dashboard metrics and trends."),
        ("GET", "/analytics/admin", "Admin: system-wide metrics and model performance."),
        ("GET", "/admin/users", "Admin: list users."),
        ("PATCH", "/admin/users/{user_id}", "Admin: role/active/verified/name update."),
        ("GET", "/admin/audit-logs", "Admin: audit events with optional action filter."),
        ("GET", "/reports/csv", "Download the caller's assessment history as CSV."),
        ("GET", "/health", "Service health (outside /api/v1)."),
    ]
    story.append(api_table(rows))

    story.append(h2("12.6 Example: create an assessment"))
    story.append(code_block(
        "POST /api/v1/assessments/\n"
        "Authorization: Bearer <access>\n"
        "Content-Type: application/json\n\n"
        "{\n"
        "  \"pss_q1\": 3, \"pss_q2\": 4, \"pss_q3\": 3, \"pss_q4\": 1,\n"
        "  \"pss_q5\": 1, \"pss_q6\": 3, \"pss_q7\": 1, \"pss_q8\": 2,\n"
        "  \"pss_q9\": 4, \"pss_q10\": 3,\n"
        "  \"heart_rate\": 88.5, \"hrv_sdnn\": 32.0,\n"
        "  \"sleep_hours\": 5.0, \"sleep_efficiency\": 70.0,\n"
        "  \"physical_activity_min\": 15, \"work_hours\": 11.0,\n"
        "  \"screen_time_hours\": 9.5, \"breaks_per_day\": 1,\n"
        "  \"sentiment_score\": -0.45, \"anxiety_score\": 8.0\n"
        "}"
    ))
    story.append(para(
        "The response includes the generated assessment ID and the server-computed "
        "<font face='Mono'>total_pss</font>. For this input the reverse-scored total is 28. The client then "
        "calls <font face='Mono'>POST /predictions/</font> with that assessment ID."
    ))
    story.append(h2("12.7 Example: prediction response"))
    story.append(code_block(
        "{\n"
        "  \"id\": \"…\", \"assessment_id\": \"…\", \"user_id\": \"…\",\n"
        "  \"predicted_class_id\": 3, \"stress_level\": \"Severe\",\n"
        "  \"confidence_score\": 0.999,\n"
        "  \"class_probabilities\": {\n"
        "    \"Low\": 0.0, \"Moderate\": 0.0001,\n"
        "    \"High\": 0.0008, \"Severe\": 0.999\n"
        "  },\n"
        "  \"shap_explanation\": {\"predicted_class\": \"Severe\", \"top_drivers\": [ … ]},\n"
        "  \"lime_explanation\": {\"predicted_class\": \"Severe\", \"lime_rules\": [ … ]},\n"
        "  \"rag_interventions\": [ … ]\n"
        "}"
    ))
    story.append(h2("12.8 Example: tracker ingest"))
    story.append(code_block(
        "POST /api/v1/tracker/ingest-with-assessment\n"
        "{\n"
        "  \"source\": \"fitbit\",\n"
        "  \"device_name\": \"Charge 6\",\n"
        "  \"heart_rate\": 78, \"hrv_sdnn\": 48,\n"
        "  \"sleep_hours\": 6.5, \"sleep_efficiency\": 82,\n"
        "  \"physical_activity_min\": 25, \"work_hours\": 9,\n"
        "  \"screen_time_hours\": 7.5, \"breaks_per_day\": 2,\n"
        "  \"sentiment_score\": 0.1, \"anxiety_score\": 5\n"
        "}"
    ))
    story.append(para(
        "This stores an immutable tracker reading and creates an assessment with neutral PSS defaults "
        "(total 20). The response returns both the reading and the assessment ID, with a message telling the "
        "user to complete the full Stress Check for a real PSS-10 score."
    ))
    return story


def api_table(rows):
    data = [[Paragraph("Method", S["table_head"]), Paragraph("Path", S["table_head"]),
             Paragraph("Purpose", S["table_head"])]]
    for method, path, purpose in rows:
        data.append([
            Paragraph(f"<b>{method}</b>", S["cell_center"]),
            Paragraph(path, S["path"]),
            Paragraph(purpose, S["cell"]),
        ])
    t = Table(data, colWidths=[1.6 * cm, 6.6 * cm, 8.8 * cm], repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, SOFT]),
    ]))
    return t


def security_privacy():
    story = []
    start_section(story, "13. Security, Privacy & Safety")
    story.append(para(
        "The application handles sensitive health-adjacent data, so security is treated as a product "
        "property rather than a deployment afterthought. The controls below are implemented in the current "
        "codebase and exercised by regression tests; the residual risks are stated explicitly so operators "
        "know what still needs hardening before a public production launch."
    ))
    story.append(h2("13.1 Implemented controls"))
    rows = [
        ("Authentication", "JWT HS256 access/refresh pair; refresh tokens are type-separated and rotated on every refresh.", "Every protected route"),
        ("Password storage", "bcrypt cost 12 with per-password salt; legacy SHA-256 hashes still verify and can be upgraded.", "users.hashed_password"),
        ("Account state", "Inactive accounts are rejected at the dependency layer; deleted users cannot use a still-valid token.", "get_current_user"),
        ("Authorization", "Role check for admin routes; ownership check on every user-owned record and session.", "Endpoints + services"),
        ("IDOR resistance", "Foreign and missing IDs both return 404 so existence cannot be probed.", "All detail routes"),
        ("Input validation", "Pydantic v2 enforces ranges, lengths, enums, and content types; image uploads capped at 4 MB.", "All schemas"),
        ("SQL injection", "SQLAlchemy parameterized queries only; no string-built SQL in application code.", "Data layer"),
        ("XSS", "React escapes rendered text by default; no unsanitized HTML injection from API data.", "Frontend"),
        ("CORS", "Explicit origin allow-list from configuration; credentials not required for bearer auth.", "FastAPI middleware"),
        ("Error hygiene", "Global 500 handler returns a generic message; stack traces go to server logs only.", "main.py"),
        ("Audit trail", "Security events recorded with user, action, IP, and small metadata; write failures never break requests.", "AuditService"),
        ("Data minimization", "Raw audio and webcam frames are processed in memory and never persisted.", "Voice / facial"),
        ("Secret handling", "Secrets come from environment variables; no credentials are committed to the repository.", "core/config.py"),
    ]
    story.append(table(["Control", "Implementation", "Where"], rows,
                       [3.0 * cm, 10.6 * cm, 3.4 * cm], first_col_bold=True))
    story.append(h2("13.2 Threat model and residual risk"))
    rows = [
        ("Stolen access token", "Bearer token in localStorage; 7-day lifetime.", "Medium", "Shorten access lifetime, move refresh to HttpOnly cookies, add device binding/revocation."),
        ("Brute-force login", "bcrypt is slow but there is no rate limiter or lockout.", "Medium", "Add per-IP and per-account rate limits, exponential backoff, and alerting on LOGIN_FAILED spikes."),
        ("Account enumeration", "Registration reveals whether an email exists; login errors are generic.", "Low", "Use uniform registration responses and email verification."),
        ("Privilege escalation", "Role changes are admin-only, but the JWT carries no role claim — role is read from the DB each request.", "Low", "Keep DB-backed role checks; add audit review for role changes."),
        ("Model inversion / inference", "Prediction endpoints accept only the caller's own assessment IDs.", "Low", "Add per-user query quotas if the API becomes public."),
        ("Sensitive data at rest", "SQLite file and PostgreSQL volume are unencrypted by default.", "Medium", "Use encrypted volumes/TDE and restrict filesystem access."),
        ("Prompt injection (LLM companion)", "Optional LLM path; system prompt constrains role but is not a hard security boundary.", "Low", "Keep the deterministic offline generator as default; filter and cap model output."),
        ("Denial of service", "CPU-heavy facial inference is off-loop, but no request size/time limits beyond image cap.", "Medium", "Add reverse-proxy body limits, timeouts, and worker concurrency caps."),
        ("Supply chain", "Dependencies pinned in requirements/package files; no automated vulnerability scan in CI.", "Medium", "Enable Dependabot/audit in CI and pin hashes."),
        ("Default secret", "SECRET_KEY has a development default.", "High if unchanged", "Fail startup in production when the default key is detected."),
    ]
    story.append(table(["Threat", "Current posture", "Risk", "Recommended hardening"], rows,
                       [3.0 * cm, 6.4 * cm, 1.9 * cm, 5.7 * cm], first_col_bold=True))
    story.append(h2("13.3 Privacy rules"))
    story.extend(bullets([
        "<b>Collect the minimum.</b> Only fields needed for scoring and explanation are requested; notes are optional.",
        "<b>Process media in memory.</b> Audio and frames exist only for the duration of a request; only derived numeric results are stored.",
        "<b>Do not log content.</b> Audit entries contain IDs, levels, sources, and changed field names — never transcripts, answers, or audio.",
        "<b>Owner-only reads.</b> There is no endpoint that returns another user's assessment, prediction, explanation, facial reading, or multimodal record.",
        "<b>Explicit session ownership.</b> Voice, conversation, and synchronized multimodal sessions are bound to the creating user and expire.",
        "<b>No third-party call by default.</b> The offline companion and local STT path need no external service; cloud STT/LLM are opt-in via environment variables.",
        "<b>Export and deletion.</b> CSV export is available to the owner; account deletion is an operational database action today, not a self-service route.",
    ]))
    story.append(h2("13.4 Clinical safety stance"))
    story.append(callout(
        "Not a medical device",
        "The application is a self-awareness and decision-support tool. It does not diagnose, treat, or "
        "replace professional care. Outputs are probabilistic and based on synthetic training data. Severe "
        "results and safety-related language direct the user toward professional help; the companion avoids "
        "clinical claims and does not provide crisis intervention. A real clinical deployment would require "
        "validation on the target population, clinician oversight, a crisis-escalation protocol, and "
        "regulatory review.",
        accent=ROSE, bg=ROSE_L,
    ))
    story.append(h2("13.5 Known limitations"))
    rows = [
        ("Token storage", "Access and refresh tokens live in localStorage and are readable by same-origin JavaScript."),
        ("No rate limiting / MFA", "Neither is implemented in the application; both belong at the gateway or a future auth service."),
        ("Clinician role", "Stored and assignable, but no patient-sharing or caseload routes exist yet."),
        ("Default SECRET_KEY", "Must be replaced in any shared or production environment."),
        ("SQLite", "Fine for local development and tests; not appropriate for concurrent production load."),
        ("LIME feature space", "Rules are computed on scaled features, so thresholds are not raw clinical units."),
        ("Synthetic training data", "Metrics describe the synthetic distribution, not real-world clinical accuracy."),
        ("In-memory sessions", "Conversation, voice, and multimodal session state is per-process and lost on restart."),
    ]
    story.append(table(["Area", "Limitation"], rows, [4.2 * cm, 12.8 * cm], first_col_bold=True))
    return story


def deployment_operations():
    story = []
    start_section(story, "14. Deployment & Operations")
    story.append(para(
        "The system supports two supported run modes: a two-process local development setup and a "
        "three-container Docker Compose stack. Both use the same application code and configuration "
        "contract; only the database URL, origins, and worker count differ."
    ))
    story.append(figure("fig_deployment.png",
                        "Figure 14.1 — Deployment topology: browser → Next.js → FastAPI → PostgreSQL, with ML artifacts mounted read-only into the API container."))
    story.append(h2("14.1 Local development"))
    story.append(code_block(
        "# 1. Backend (from repository root)\n"
        "python3 -m venv venv\n"
        "source venv/bin/activate\n"
        "pip install -r backend/requirements.txt\n"
        "uvicorn backend.app.main:app --reload --port 8000\n\n"
        "# 2. Frontend (second terminal)\n"
        "cd frontend\n"
        "npm install\n"
        "npm run dev          # http://localhost:3000\n\n"
        "# 3. Optional: train artifacts and seed demo data\n"
        "python ml_engine/src/train.py\n"
        "python backend/seed.py"
    ))
    story.append(para(
        "The database file is created automatically on first startup. The API serves Swagger at "
        "<font face='Mono'>http://localhost:8000/docs</font>. The frontend reads "
        "<font face='Mono'>NEXT_PUBLIC_API_URL</font> and defaults to the local API."
    ))
    story.append(h2("14.2 Docker Compose"))
    story.append(code_block(
        "docker compose up --build\n\n"
        "# services:\n"
        "#   db        postgres:15  (volume: pgdata, init: database/init.sql)\n"
        "#   backend   uvicorn on 8000, depends_on db healthy\n"
        "#   frontend  next start on 3000, NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1"
    ))
    story.append(para(
        "The backend waits for the PostgreSQL health check before starting. ML artifacts are baked into "
        "the image (or mounted) so the predictor can load them at startup. The Compose network provides "
        "service-name DNS; only the frontend and backend ports are published."
    ))
    story.append(h2("14.3 Configuration"))
    rows = [
        ("<font face='Mono'>DATABASE_URL</font>", "SQLAlchemy async URL", "<font face='Mono'>sqlite+aiosqlite:///./stress_ai.db</font>"),
        ("<font face='Mono'>SECRET_KEY</font>", "JWT signing secret", "development default — change in production"),
        ("<font face='Mono'>ALGORITHM</font>", "JWT algorithm", "HS256"),
        ("<font face='Mono'>ACCESS_TOKEN_EXPIRE_MINUTES</font>", "Access lifetime", "10080 (7 days)"),
        ("<font face='Mono'>REFRESH_TOKEN_EXPIRE_MINUTES</font>", "Refresh lifetime", "43200 (30 days)"),
        ("<font face='Mono'>BACKEND_CORS_ORIGINS</font>", "Allowed browser origins", "http://localhost:3000"),
        ("<font face='Mono'>STT_PROVIDER</font>", "Speech-to-text backend", "none | local | openai"),
        ("<font face='Mono'>STT_OPENAI_API_KEY</font>", "OpenAI key for STT", "unset"),
        ("<font face='Mono'>CONVERSATION_LLM_API_KEY</font>", "OpenAI-compatible key", "unset (offline generator used)"),
        ("<font face='Mono'>CONVERSATION_LLM_BASE_URL</font>", "LLM endpoint", "unset"),
        ("<font face='Mono'>CONVERSATION_LLM_MODEL</font>", "Model name", "unset"),
        ("<font face='Mono'>NEXT_PUBLIC_API_URL</font>", "Browser API base", "http://localhost:8000/api/v1"),
    ]
    story.append(table(["Variable", "Purpose", "Default"], rows,
                       [5.0 * cm, 6.0 * cm, 6.0 * cm], first_col_bold=False))
    story.append(h2("14.4 Production checklist"))
    story.extend(numbered([
        "Set a strong random <font face='Mono'>SECRET_KEY</font>; never ship the development default.",
        "Use PostgreSQL with encrypted storage and automated backups; run <font face='Mono'>database/init.sql</font> once.",
        "Restrict <font face='Mono'>BACKEND_CORS_ORIGINS</font> to the real frontend origin(s).",
        "Terminate TLS at a reverse proxy and forward <font face='Mono'>X-Forwarded-For</font> for audit IPs.",
        "Run multiple Uvicorn workers behind the proxy; size memory for one model + SHAP/LIME per worker.",
        "Add rate limiting and request-size limits at the gateway; add MFA for admin accounts.",
        "Move refresh tokens to <font face='Mono'>HttpOnly; Secure; SameSite</font> cookies and shorten access lifetime.",
        "Ship model artifacts with a version tag and record the version in deployment metadata.",
        "Enable log aggregation, uptime checks on <font face='Mono'>/health</font>, and alerts on 5xx and LOGIN_FAILED spikes.",
        "Schedule dependency and container vulnerability scans.",
    ]))
    story.append(h2("14.5 Scaling notes"))
    rows = [
        ("API throughput", "Stateless HTTP; add Uvicorn workers or replicas behind a load balancer.", "Conversation/voice/multimodal sessions are in-memory per process — sticky sessions or a shared store are required for multi-replica session continuity."),
        ("Model memory", "Each worker loads the classifier, preprocessor, SHAP explainer, and TF-IDF index once.", "Budget roughly a few hundred MB per worker; avoid unbounded worker counts on small hosts."),
        ("Database", "SQLite serializes writes; PostgreSQL supports concurrent sessions.", "Use PostgreSQL for anything beyond single-user development."),
        ("Facial inference", "Moved off the event loop; ONNX Runtime uses available CPU threads.", "Consider a dedicated inference service if face scans become high-volume."),
        ("RAG", "TF-IDF index is small and in-process.", "A vector database is only needed if the knowledge base grows substantially."),
    ]
    story.append(table(["Concern", "Approach", "Caveat"], rows,
                       [3.0 * cm, 7.4 * cm, 6.6 * cm], first_col_bold=True))
    story.append(h2("14.6 Troubleshooting"))
    rows = [
        ("401 on every request", "Token expired or SECRET_KEY changed after issuance.", "Sign in again; keep SECRET_KEY stable across restarts."),
        ("CORS error in browser", "Origin not in BACKEND_CORS_ORIGINS.", "Add the exact scheme/host/port and restart the API."),
        ("Model artifacts missing", "Predictor falls back to rule-based scoring.", "Run the training pipeline; check ml_engine/models/."),
        ("Facial model not loading", "ONNX file missing or incompatible runtime.", "Reinstall onnxruntime; verify the model path and input shape."),
        ("STT returns 503", "STT_PROVIDER is none or the key is absent.", "Configure local faster-whisper or an OpenAI key."),
        ("Slow first prediction", "Lazy SHAP/TF-IDF initialization.", "Warm the predictor at startup or accept the one-time cost."),
        ("Database locked (SQLite)", "Concurrent writes.", "Use PostgreSQL or reduce write concurrency."),
    ]
    story.append(table(["Symptom", "Likely cause", "Fix"], rows,
                       [4.4 * cm, 6.2 * cm, 6.4 * cm], first_col_bold=True))
    return story


def testing_quality():
    story = []
    start_section(story, "15. Testing & Quality Assurance")
    story.append(para(
        "The test suite is the contract that keeps the hardening work from regressing. It combines "
        "backend integration tests (real FastAPI app, real database session, mocked external services), "
        "security regression tests for previously fixed vulnerabilities, and ML pipeline tests for feature "
        "engineering, preprocessing, model behavior, explanations, and RAG."
    ))
    story.append(metric_cards([
        ("132", "tests passing"),
        ("13", "test modules"),
        ("0", "known failures"),
        ("100%", "frontend build"),
    ]))
    story.append(h2("15.1 Test inventory"))
    rows = [
        ("<font face='Mono'>test_assessments.py</font>", "7", "PSS scoring, reverse items, ownership, validation."),
        ("<font face='Mono'>test_audio_pipeline.py</font>", "10", "Decoding, VAD, acoustic features, scoring, insufficient audio."),
        ("<font face='Mono'>test_auth.py</font>", "7", "Register, login, refresh, token types, inactive users."),
        ("<font face='Mono'>test_conversation.py</font>", "33", "Session lifecycle, ownership, safety, offline responses, facts, preferences."),
        ("<font face='Mono'>test_facial.py</font>", "5", "Frame validation, detection, emotion mapping, persistence."),
        ("<font face='Mono'>test_hardening.py</font>", "9", "IDOR fixes, unowned sessions, inactive-token rejection, tracker, audit, admin update."),
        ("<font face='Mono'>test_multimodal_session.py</font>", "5", "Synchronized sessions, ownership, finalize/cancel."),
        ("<font face='Mono'>test_multimodal.py</font>", "10", "Availability gating, fusion weights, bands, honesty rules."),
        ("<font face='Mono'>test_rag.py</font>", "4", "Retrieval, boosts, top-k, empty query."),
        ("<font face='Mono'>test_security_regression.py</font>", "5", "Cross-user access, 404 semantics, admin guards."),
        ("<font face='Mono'>test_stress_engine.py</font>", "9", "Feature engineering formulas, defaults, model prediction."),
        ("<font face='Mono'>test_transcribe.py</font>", "7", "Provider selection, missing key, status endpoint."),
        ("<font face='Mono'>test_ml_pipeline.py</font>", "21", "Dataset shape, preprocessing, training, metrics, SHAP/LIME, RAG KB."),
        ("<b>Total</b>", "<b>132</b>", "<b>All passing</b>"),
    ]
    story.append(table(["Module", "Tests", "Focus"], rows,
                       [5.6 * cm, 1.8 * cm, 9.6 * cm], first_col_bold=False, center_cols=(1,)))
    story.append(h2("15.2 Commands"))
    story.append(code_block(
        "# Backend + ML suite\n"
        "source venv/bin/activate\n"
        "pytest -q\n\n"
        "# Single module\n"
        "pytest tests/backend/test_hardening.py -v\n\n"
        "# Frontend production build\n"
        "cd frontend && npm run build\n\n"
        "# Live smoke check\n"
        "curl -s http://localhost:8000/health"
    ))
    story.append(h2("15.3 Coverage matrix"))
    rows = [
        ("PSS-10 scoring", "Reverse items, blank defaults, server-side total", "test_assessments, test_hardening"),
        ("Authentication", "Register, login, refresh, token type separation, inactive account", "test_auth, test_hardening"),
        ("Authorization / IDOR", "Ownership, 404 for foreign IDs, admin guard", "test_security_regression, test_hardening"),
        ("Prediction", "Feature vector, model output, confidence, probabilities", "test_stress_engine, test_ml_pipeline"),
        ("Explainability", "SHAP drivers, LIME rules, global importance", "test_ml_pipeline"),
        ("RAG", "Retrieval, boosts, top-k", "test_rag, test_ml_pipeline"),
        ("Voice", "Decode, VAD, features, fusion, sessions", "test_audio_pipeline, test_transcribe"),
        ("Facial", "Validation, detection, emotion mapping, persistence", "test_facial"),
        ("Multimodal", "Availability gate, fusion math, bands, sessions", "test_multimodal, test_multimodal_session"),
        ("Conversation", "Lifecycle, ownership, safety, facts, preferences", "test_conversation"),
        ("Tracker", "Immutable ingest, assessment creation, zero preservation", "test_hardening"),
        ("Admin", "User update fields, audit log access", "test_hardening"),
        ("Audit", "Event write on failed login, metadata-only", "test_hardening"),
        ("Frontend", "TypeScript compile and production build", "npm run build"),
    ]
    story.append(table(["Area", "What is verified", "Tests"], rows,
                       [3.2 * cm, 8.6 * cm, 5.2 * cm], first_col_bold=True))
    story.append(h2("15.4 Quality practices"))
    story.extend(bullets([
        "<b>Regression-first fixes.</b> Every audit finding has a test that fails before the fix and passes after.",
        "<b>Real app, isolated data.</b> Backend tests exercise the actual routes and dependency graph against a test database; external providers are mocked.",
        "<b>Deterministic ML checks.</b> Tests assert feature formulas, artifact shapes, metric keys, and explanation structure rather than exact model scores.",
        "<b>Honesty assertions.</b> Multimodal and voice tests verify that missing inputs are excluded and insufficient evidence is reported, not scored.",
        "<b>Build gate.</b> A frontend production build is part of the definition of done, catching type and bundling regressions that unit tests miss.",
    ]))
    return story


def limitations_roadmap():
    story = []
    start_section(story, "16. Limitations & Roadmap")
    story.append(para(
        "The application is functional end to end, but it is an honest prototype rather than a validated "
        "clinical product. This section separates what is deliberately out of scope today from what should "
        "be built next, so readers can judge fitness for their intended use."
    ))
    story.append(h2("16.1 Current limitations"))
    rows = [
        ("Model validity", "Trained on synthetic data; metrics do not establish clinical accuracy.", "High"),
        ("Ordinal structure", "Classes are treated as independent labels rather than an ordered severity scale.", "Medium"),
        ("LIME thresholds", "Rules are computed in scaled feature space, so thresholds are not raw units.", "Medium"),
        ("Voice/facial confidence", "Heuristic and uncalibrated; not comparable to a probability.", "Medium"),
        ("Single-timepoint fusion", "Questionnaire covers a month, voice/face capture a moment; fusion is provisional by design.", "Medium"),
        ("In-memory sessions", "Conversation, voice, and multimodal sessions are per-process and lost on restart.", "Medium"),
        ("No self-service deletion", "Account/data deletion is an operator action, not a user-facing flow.", "Medium"),
        ("Clinician workflow", "Role exists but there are no sharing, caseload, or review routes.", "Medium"),
        ("No MFA / rate limiting", "Auth hardening is left to the gateway or a future auth service.", "High for public deployment"),
        ("Token storage", "localStorage is readable by same-origin JavaScript.", "Medium"),
        ("SQLite default", "Not suitable for concurrent production traffic.", "Low for local, High for production"),
        ("Observability", "Structured application logs exist; no metrics, tracing, or dashboards bundled.", "Medium"),
    ]
    story.append(table(["Limitation", "Detail", "Priority"], rows,
                       [3.6 * cm, 11.0 * cm, 2.4 * cm], first_col_bold=True, center_cols=(2,)))
    story.append(h2("16.2 Roadmap"))
    rows = [
        ("Near term", "Replace the default SECRET_KEY check, add rate limiting, move refresh tokens to HttpOnly cookies, add MFA for admins.", "Security"),
        ("Near term", "Add a shared session store (Redis) so voice/conversation/multimodal sessions survive restarts and multiple replicas.", "Reliability"),
        ("Near term", "Add structured metrics/tracing and alerting; wire /health into uptime monitoring.", "Operations"),
        ("Next", "Validate the model on a consented real-world dataset; recalibrate probabilities; report subgroup performance.", "Science"),
        ("Next", "Model severity as an ordinal target or add a regression head; recalibrate confidence.", "Science"),
        ("Next", "Compute LIME in raw feature space or translate thresholds back to clinical units.", "Explainability"),
        ("Next", "Build clinician sharing grants, caseload views, and a review workflow with explicit consent.", "Product"),
        ("Later", "Add self-service data export and deletion, consent management, and retention policies.", "Privacy"),
        ("Later", "Add longitudinal drift monitoring and model versioning in the API response.", "MLOps"),
        ("Later", "Add multilingual questionnaires and localized coping content.", "Product"),
    ]
    story.append(table(["Horizon", "Initiative", "Area"], rows,
                       [2.4 * cm, 12.2 * cm, 2.4 * cm], first_col_bold=True))
    story.append(h2("16.3 What would make this production-ready"))
    story.extend(numbered([
        "A clinical validation study with a pre-registered protocol and clinician adjudication.",
        "A security review covering auth, session management, rate limiting, and secret handling.",
        "A privacy review with a lawful basis, consent flows, retention schedule, and data subject rights.",
        "Operational readiness: PostgreSQL, backups, monitoring, incident response, and on-call ownership.",
        "A crisis-escalation protocol with vetted local resources and human hand-off.",
    ]))
    story.append(callout(
        "Bottom line",
        "The engineering is complete enough to demonstrate, test, and extend. The remaining gaps are "
        "mostly about evidence, clinical governance, and production operations — not about missing core "
        "functionality.",
        accent=EMERALD, bg=EMERALD_L,
    ))
    return story


def glossary():
    story = []
    start_section(story, "17. Glossary")
    rows = [
        ("PSS-10", "Perceived Stress Scale, 10-item version. Scores 0–40; items 4, 5, 7, and 8 are reverse-scored."),
        ("HRV / SDNN", "Heart-rate variability, measured as the standard deviation of normal-to-normal intervals; a autonomic recovery indicator."),
        ("SHAP", "SHapley Additive exPlanations. Game-theoretic attribution of a prediction to each feature."),
        ("LIME", "Local Interpretable Model-agnostic Explanations. A local surrogate model expressed as if-then rules."),
        ("RAG", "Retrieval-Augmented Generation. Here, TF-IDF retrieval of curated interventions conditioned on the prediction."),
        ("XAI", "Explainable AI — the SHAP/LIME/global-importance layer."),
        ("IDOR", "Insecure Direct Object Reference. Accessing another user's record by guessing its ID; prevented by ownership checks."),
        ("JWT", "JSON Web Token. Signed bearer credential carrying subject, expiry, type, and a unique ID."),
        ("RBAC", "Role-Based Access Control. Admin routes require the admin role."),
        ("FER+", "Facial Expression Recognition model with eight emotion classes, run via ONNX Runtime."),
        ("VAD", "Voice Activity Detection. Distinguishes speech from silence/noise before scoring."),
        ("MFCC", "Mel-Frequency Cepstral Coefficients. Compact spectral description of audio."),
        ("RobustScaler", "Scaling using median and interquartile range, resistant to outliers."),
        ("Macro F1", "Unweighted mean of per-class F1; gives each stress class equal importance."),
        ("ROC-AUC", "Area under the receiver-operating-characteristic curve; one-vs-rest and macro-averaged here."),
        ("Modality", "One input channel: questionnaire, voice, or face."),
        ("Fusion", "Combining modality scores with confidence and decisiveness weights."),
        ("Provisional", "A result that is explicitly not final or clinically validated."),
        ("Audit log", "Metadata-only record of security-relevant actions."),
        ("Stateless API", "HTTP requests carry all needed auth context; no server-side HTTP session."),
    ]
    story.append(table(["Term", "Definition"], rows, [3.3 * cm, 13.7 * cm], first_col_bold=True))
    return story


def appendix():
    story = []
    start_section(story, "18. Appendix")
    story.append(h2("18.1 Demo accounts"))
    rows = [
        ("Admin", "admin@stressai.com", "Admin@StressAI2026", "Admin panel, analytics, audit logs"),
        ("Clinician", "dr.sarah@clinic.com", "Clinician@2026", "Clinician role (currently user-level routes)"),
        ("User", "user@stressai.com", "User@2026", "Standard assessment and self-service flows"),
    ]
    story.append(table(["Role", "Email", "Password", "Access"], rows,
                       [2.2 * cm, 5.4 * cm, 4.4 * cm, 5.0 * cm], first_col_bold=True))
    story.append(para(
        "These accounts are created by the seed script for local demonstration. Change or remove them "
        "before exposing the application to anyone else."
    ))
    story.append(h2("18.2 Quick start"))
    story.append(code_block(
        "git clone <repository>\n"
        "cd \"Psychological stress AI\"\n\n"
        "python3 -m venv venv && source venv/bin/activate\n"
        "pip install -r backend/requirements.txt\n"
        "python ml_engine/src/train.py          # train artifacts (optional if present)\n"
        "python backend/seed.py                 # demo users and data\n"
        "uvicorn backend.app.main:app --reload --port 8000\n\n"
        "cd frontend && npm install && npm run dev\n"
        "# open http://localhost:3000"
    ))
    story.append(h2("18.3 Key files"))
    rows = [
        ("<font face='Mono'>backend/app/main.py</font>", "FastAPI app, CORS, global error handler, router mounting."),
        ("<font face='Mono'>backend/app/api/v1/api.py</font>", "All router registrations (50 routes)."),
        ("<font face='Mono'>backend/app/api/v1/deps.py</font>", "Current-user dependency and admin guard."),
        ("<font face='Mono'>backend/app/services/stress_service.py</font>", "Assessment creation, PSS scoring, tracker merge."),
        ("<font face='Mono'>backend/app/services/ml_service.py</font>", "Predictor singleton, prediction persistence, XAI and RAG orchestration."),
        ("<font face='Mono'>backend/app/services/multimodal.py</font>", "Availability gating and confidence×decisiveness fusion."),
        ("<font face='Mono'>backend/app/services/audit_service.py</font>", "Metadata-only audit writes in an isolated session."),
        ("<font face='Mono'>ml_engine/src/feature_engineering.py</font>", "The four derived features."),
        ("<font face='Mono'>ml_engine/src/explainable_ai.py</font>", "SHAP and LIME."),
        ("<font face='Mono'>ml_engine/src/rag_engine.py</font>", "TF-IDF retrieval and boosts."),
        ("<font face='Mono'>ml_engine/models/eval_metrics.json</font>", "Recorded held-out metrics and confusion matrix."),
        ("<font face='Mono'>frontend/src/lib/api.ts</font>", "Typed API client and silent refresh."),
        ("<font face='Mono'>frontend/src/lib/labels.ts</font>", "Plain-language translation layer."),
        ("<font face='Mono'>database/init.sql</font>", "PostgreSQL schema bootstrap."),
    ]
    story.append(table(["File", "Responsibility"], rows, [7.4 * cm, 9.6 * cm]))
    story.append(h2("18.4 Reproducibility"))
    story.append(para(
        "Every diagram in this document is generated by "
        "<font face='Mono'>scripts/generate_architecture_diagrams.py</font> using matplotlib, and the PDF "
        "itself is generated by <font face='Mono'>scripts/generate_architecture_pdf.py</font> using "
        "ReportLab. Re-running the two scripts reproduces the figures and the document from source. The "
        "diagram script writes PNGs into <font face='Mono'>docs/diagrams/</font>; the PDF script reads them "
        "and writes the final file at the repository root."
    ))
    story.append(code_block(
        "source venv/bin/activate\n"
        "python scripts/generate_architecture_diagrams.py\n"
        "python3 scripts/generate_architecture_pdf.py"
    ))
    story.append(h2("18.5 Document control"))
    rows = [
        ("Version", "1.0"),
        ("Date", "November 2026"),
        ("Author", "Psychological Stress AI engineering"),
        ("Review status", "Current-state technical documentation"),
        ("Change log", "Initial comprehensive architecture and working overview."),
    ]
    story.append(table(["Field", "Value"], rows, [3.6 * cm, 13.4 * cm], first_col_bold=True))
    story.append(Spacer(1, 0.4 * cm))
    story.append(callout(
        "End of document",
        "This overview is generated from the repository and the running system. If the code and this "
        "document disagree, the code, tests, and OpenAPI schema are authoritative — and this document "
        "should be regenerated after material changes.",
        accent=INDIGO, bg=INDIGO_L,
    ))
    return story


def main():
    doc = ArchitectureDoc(OUTPUT)
    story = []
    story.extend(cover_story())
    story.append(NextPageTemplate("Body"))
    story.append(PageBreak())
    story.extend(document_info(doc))
    story.append(PageBreak())
    story.extend(contents_page(doc))
    story.append(PageBreak())
    story.extend(executive_summary())
    story.extend(product_overview())
    story.extend(high_level_architecture())
    story.extend(repository_organization())
    story.extend(request_lifecycle())
    story.extend(data_model())
    story.extend(assessment_pipeline())
    story.extend(multimodal_assessment())
    story.extend(modality_modules())
    story.extend(analytics_admin())
    story.extend(frontend_architecture())
    story.extend(api_reference())
    story.extend(security_privacy())
    story.extend(deployment_operations())
    story.extend(testing_quality())
    story.extend(limitations_roadmap())
    story.extend(glossary())
    story.extend(appendix())

    doc.multiBuild(story)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
