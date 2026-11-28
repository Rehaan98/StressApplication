#!/usr/bin/env python3
"""
Generate the architecture diagrams used in the PDF overview.

Run with the project virtualenv (matplotlib is installed there):
    source venv/bin/activate
    python scripts/generate_architecture_diagrams.py
"""

import os
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Rectangle

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "diagrams")
os.makedirs(OUT_DIR, exist_ok=True)

plt.rcParams["font.family"] = "DejaVu Sans"

# Palette
NAVY = "#0B1220"
SLATE = "#334155"
MUTED = "#64748B"
INDIGO = "#4F46E5"
INDIGO_L = "#EEF2FF"
CYAN = "#0891B2"
CYAN_L = "#ECFEFF"
EMERALD = "#059669"
EMERALD_L = "#ECFDF5"
AMBER = "#D97706"
AMBER_L = "#FFFBEB"
ROSE = "#E11D48"
ROSE_L = "#FFF1F2"
VIOLET = "#7C3AED"
VIOLET_L = "#F5F3FF"
WHITE = "#FFFFFF"
LINE = "#CBD5E1"


def new_fig(w=12, h=6.5):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    return fig, ax


def box(ax, x, y, w, h, title="", body="", fc=WHITE, ec=LINE, tc=NAVY, bc=SLATE,
        title_size=10, body_size=8.2, radius=1.6, lw=1.2, align="center"):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.25,rounding_size={radius}",
        linewidth=lw, edgecolor=ec, facecolor=fc, zorder=2,
    )
    ax.add_patch(patch)
    if title and body:
        ax.text(x + w / 2, y + h - 3.0, title, ha="center", va="top",
                fontsize=title_size, fontweight="bold", color=tc, zorder=3)
        ax.text(x + w / 2, y + h - 8.0, body, ha="center", va="top",
                fontsize=body_size, color=bc, zorder=3, linespacing=1.35)
    elif title:
        # Large title-only boxes are section containers: keep the title at the
        # top. Small boxes look better with a vertically centred label.
        ty = y + h - 3.0 if h > 20 else y + h / 2
        va = "top" if h > 20 else "center"
        ax.text(x + w / 2, ty, title, ha="center", va=va,
                fontsize=title_size, fontweight="bold", color=tc, zorder=3)
    elif body:
        ax.text(x + w / 2, y + h / 2, body, ha="center", va="center",
                fontsize=body_size, color=bc, zorder=3, linespacing=1.35)


def arrow(ax, x1, y1, x2, y2, color=INDIGO, lw=1.6, style="-|>", ls="-", rad=0.0, z=1):
    p = FancyArrowPatch(
        (x1, y1), (x2, y2), arrowstyle=style, mutation_scale=13,
        linewidth=lw, color=color, linestyle=ls, zorder=z,
        connectionstyle=f"arc3,rad={rad}",
    )
    ax.add_patch(p)


def label(ax, x, y, text, size=8.2, color=MUTED, ha="center", va="center", weight="normal"):
    ax.text(x, y, text, ha=ha, va=va, fontsize=size, color=color,
            fontweight=weight, zorder=4, linespacing=1.3)


def save(fig, name):
    path = os.path.join(OUT_DIR, name)
    fig.savefig(path, dpi=220, bbox_inches="tight", pad_inches=0.12, facecolor="white")
    plt.close(fig)
    print("wrote", path)


# ---------------------------------------------------------------------------
# 1. High-level architecture
# ---------------------------------------------------------------------------
def architecture():
    fig, ax = new_fig(13, 7.4)

    # Client
    box(ax, 2, 14, 25, 78, "CLIENT", "Next.js 14 · React 18 · TypeScript",
        fc=INDIGO_L, ec="#C7D2FE", tc=INDIGO, bc=SLATE, title_size=11)
    for y, t, b in [
        (72, "App Router pages", "Dashboard · Stress Check · XAI\nRAG · Face · Tracker · Admin"),
        (56, "AuthProvider + session", "Route protection · silent refresh"),
        (42, "Axios API client", "Bearer token injection\none-retry 401 refresh"),
        (27, "Visualisation", "Recharts · Lucide · Framer Motion"),
    ]:
        box(ax, 4.5, y, 20, 10.5, t, b, fc=WHITE, ec="#C7D2FE", tc=NAVY, bc=SLATE,
            title_size=8.8, body_size=7.2, radius=1.2)
    box(ax, 4.5, 17, 20, 7.5, "Browser storage", "access + refresh tokens (localStorage)",
        fc="#F8FAFC", ec="#E2E8F0", tc=SLATE, bc=MUTED, title_size=8.2, body_size=7.0)

    # Arrow client -> backend
    arrow(ax, 27.5, 54, 36, 54, color=INDIGO, lw=2.0)
    label(ax, 31.8, 60.5, "HTTPS / REST / JSON", size=8.4, color=INDIGO, weight="bold")
    label(ax, 31.8, 56.8, "Bearer JWT", size=7.8, color=MUTED)

    # Backend
    box(ax, 36, 8, 34, 84, "", "", fc=CYAN_L, ec="#A5F3FC")
    ax.text(53, 89.5, "FASTAPI APPLICATION", ha="center", va="top",
            fontsize=11, fontweight="bold", color=CYAN, zorder=4)
    ax.text(53, 85.7, "Async Python 3.9+ · REST API v1", ha="center", va="top",
            fontsize=7.4, color=SLATE, zorder=4)
    backend_items = [
        (77.5, "API routers", "/auth · /assessments · /predictions\n/explainability · /rag · /tracker\n/voice · /facial · /multimodal · /admin"),
        (62.5, "Cross-cutting dependencies", "JWT decode · active-user check · RBAC\nobject ownership · CORS · exception handler"),
        (47.5, "Pydantic schemas", "request/response validation\nranges, lengths, enum guards"),
        (32.5, "Service layer", "Auth · Assessment · ML/XAI · RAG\nVoice · Facial · Multimodal · Tracker\nAnalytics · Reports · Audit"),
        (17.5, "Async SQLAlchemy ORM", "session-per-request · commit/rollback\ndialect-agnostic models"),
    ]
    for y, t, b in backend_items:
        box(ax, 38.5, y, 29, 12.0, t, b, fc=WHITE, ec="#A5F3FC", tc=NAVY, bc=SLATE,
            title_size=8.8, body_size=6.9, radius=1.2)

    # Data + AI
    box(ax, 73, 57, 25, 35, "DATA STORE", "SQLite (local dev)\nPostgreSQL (Docker/production)",
        fc=EMERALD_L, ec="#A7F3D0", tc=EMERALD, bc=SLATE, title_size=10)
    for y, t in [(79, "users"), (74.5, "stress_assessments · predictions"),
                 (70, "explainability_logs · rag_coping_logs"),
                 (65.5, "facial_analyses · multimodal_assessments"),
                 (61, "tracker_readings · audit_logs")]:
        label(ax, 85.5, y, t, size=7.0, color=SLATE)

    box(ax, 73, 8, 25, 44, "", "", fc=VIOLET_L, ec="#DDD6FE")
    ax.text(85.5, 49.5, "ML / AI ARTIFACTS", ha="center", va="top",
            fontsize=10, fontweight="bold", color=VIOLET, zorder=4)
    ax.text(85.5, 45.8, "Loaded once, shared in-process", ha="center", va="top",
            fontsize=7.0, color=SLATE, zorder=4)
    for y, t, b in [
        (36.5, "XGBoost classifier", "25-feature stress model"),
        (28.5, "Preprocessor", "median imputer + RobustScaler"),
        (20.5, "SHAP / LIME", "local + global explanations"),
        (12.5, "RAG index", "TF-IDF · 12 interventions"),
    ]:
        box(ax, 75, y, 21, 7.0, t, b, fc=WHITE, ec="#DDD6FE", tc=NAVY, bc=SLATE,
            title_size=7.8, body_size=6.6, radius=1.0)

    arrow(ax, 70, 74, 73, 74, color=EMERALD, lw=1.8)
    arrow(ax, 70, 35, 73, 35, color=VIOLET, lw=1.8)
    label(ax, 71.5, 78.5, "SQL", size=7.4, color=EMERALD, weight="bold")
    label(ax, 71.5, 39.5, "inference", size=7.4, color=VIOLET, weight="bold")

    # Optional external services
    box(ax, 36, 1.5, 62, 5.5, "", "Optional external services: faster-whisper / OpenAI Whisper (STT) · OpenAI-compatible LLM for conversation",
        fc="#F8FAFC", ec="#CBD5E1", tc=MUTED, bc=MUTED, body_size=7.2, radius=1.2, lw=1.0)

    save(fig, "fig_architecture.png")


# ---------------------------------------------------------------------------
# 2. Request lifecycle
# ---------------------------------------------------------------------------
def request_lifecycle():
    fig, ax = new_fig(12, 7.8)

    steps = [
        ("1", "User action", "A page calls an api.* method\n(e.g. create assessment)"),
        ("2", "Axios request interceptor", "Reads access token from session\nand sets Authorization: Bearer …"),
        ("3", "FastAPI dependency", "Verifies HS256 signature, exp,\ntype = access, and subject"),
        ("4", "Active-user check", "Loads the user; rejects missing,\ndeactivated, or deleted accounts"),
        ("5", "Endpoint validation", "Pydantic checks ranges/lengths;\nownership check returns 404 for\nforeign records (no ID probing)"),
        ("6", "Service layer", "Business logic, ML inference,\nRAG retrieval, fusion, or audit"),
        ("7", "Persistence", "Async SQLAlchemy read/write;\ncommit or rollback per request"),
        ("8", "Response", "JSON response rendered by the\nNext.js page (charts, cards, tables)"),
    ]

    y = 91
    for i, (num, title, body) in enumerate(steps):
        box(ax, 6, y - 8.6, 56, 8.2, "", "", fc=WHITE, ec="#E2E8F0", radius=1.2)
        ax.text(9.6, y - 4.3, num, ha="center", va="center", color=WHITE,
                fontsize=8.2, fontweight="bold", zorder=5,
                bbox=dict(boxstyle="circle,pad=0.32", facecolor=INDIGO,
                          edgecolor=INDIGO, linewidth=0.8))
        ax.text(14, y - 2.6, title, ha="left", va="top", fontsize=9.0,
                fontweight="bold", color=NAVY, zorder=5)
        ax.text(14, y - 5.1, body, ha="left", va="top", fontsize=6.9,
                color=SLATE, zorder=5, linespacing=1.25)
        if i < len(steps) - 1:
            arrow(ax, 9.6, y - 8.9, 9.6, y - 10.7, color=INDIGO, lw=1.2)
        y -= 10.8

    # Failure branches
    box(ax, 67, 39, 30, 52, "", "",
        fc=ROSE_L, ec="#FECDD3")
    ax.text(82, 88.0, "FAILURE PATHS", ha="center", va="top",
            fontsize=9.5, fontweight="bold", color=ROSE, zorder=4)
    branches = [
        ("401 Unauthorized", "Try one silent POST /auth/refresh.\nIf it succeeds, retry the original\nrequest once. Otherwise clear the\nsession and redirect to /login."),
        ("403 Forbidden", "Account deactivated or admin\nrole required. The UI shows a\nclear message instead of looping."),
        ("404 Not Found", "Used for missing OR foreign\nrecords so IDs cannot be probed\nfor existence."),
        ("422 Validation", "Pydantic returns field-level\nerrors; the form highlights the\ninvalid input."),
    ]
    by = 83.0
    for t, b in branches:
        ax.text(69, by, t, ha="left", va="top", fontsize=7.8,
                fontweight="bold", color=ROSE, zorder=5)
        ax.text(69, by - 2.8, b, ha="left", va="top", fontsize=6.7,
                color=SLATE, zorder=5, linespacing=1.25)
        by -= 10.6

    arrow(ax, 62, 68, 67, 68, color=ROSE, lw=1.3, ls="--")
    label(ax, 64.5, 70.2, "4xx", size=7.0, color=ROSE, weight="bold")

    save(fig, "fig_request_lifecycle.png")


# ---------------------------------------------------------------------------
# 3. Data model / ER overview
# ---------------------------------------------------------------------------
def data_model():
    fig, ax = new_fig(13, 7.6)

    # Users hub
    box(ax, 37, 84, 26, 11, "users", "id · email · full_name · role\nis_active · is_verified",
        fc=INDIGO_L, ec="#C7D2FE", tc=INDIGO, bc=SLATE, title_size=10, body_size=7.4)

    cards = [
        # x, y, title, body, color, light
        (3, 62, "stress_assessments", "PSS-10 items · total_pss\nphysiology · sleep · workload", EMERALD, EMERALD_L),
        (26, 62, "predictions", "class 0-3 · stress_level\nconfidence · probabilities", CYAN, CYAN_L),
        (49, 62, "explainability_logs", "SHAP top drivers\nLIME if-then rules", VIOLET, VIOLET_L),
        (72, 62, "rag_coping_logs", "query · retrieved\ninterventions (JSON)", AMBER, AMBER_L),
        (3, 36, "facial_analyses", "emotion probabilities\nstress score · model", ROSE, ROSE_L),
        (26, 36, "multimodal_assessments", "fused score · confidence\nmodalities · limitations", INDIGO, INDIGO_L),
        (49, 36, "tracker_readings", "immutable wearable\nmetric snapshots", EMERALD, EMERALD_L),
        (72, 36, "audit_logs", "action · IP · metadata\nappend-only trail", SLATE, "#F1F5F9"),
    ]
    for x, y, title, body, color, light in cards:
        box(ax, x, y, 23, 15, title, body, fc=light, ec=color, tc=color, bc=SLATE,
            title_size=8.4, body_size=7.0, radius=1.2)

    # Ownership lines from users to each card (light)
    user_bottom = (50, 84)
    for x, y, title, body, color, light in cards:
        target = (x + 11.5, y + 15)
        arrow(ax, user_bottom[0], user_bottom[1] - 0.5, target[0], target[1],
              color="#CBD5E1", lw=0.9, style="-", z=0)
    label(ax, 50, 80.3, "1 : N ownership (user_id on every record)", size=7.2, color=MUTED)

    # Secondary relationship annotations (kept as labels to avoid a busy mesh)
    label(ax, 26, 59.2, "assessment_id → predictions", size=6.6, color=CYAN)
    label(ax, 49, 59.2, "prediction_id → XAI", size=6.6, color=VIOLET)
    label(ax, 72, 59.2, "prediction_id → RAG", size=6.6, color=AMBER)
    label(ax, 26, 33.2, "assessment_id / facial_reading_id", size=6.6, color=INDIGO)
    label(ax, 49, 33.2, "user_id → tracker history", size=6.6, color=EMERALD)

    # Legend
    box(ax, 3, 2, 94, 27, "KEY RELATIONSHIPS", "",
        fc="#F8FAFC", ec="#E2E8F0", tc=SLATE, title_size=8.4)
    relationships = [
        "users 1─N stress_assessments 1─N predictions 1─1 explainability_logs",
        "predictions 1─N rag_coping_logs (optional prediction_id)",
        "stress_assessments 1─N multimodal_assessments (optional assessment_id)",
        "facial_analyses 1─N multimodal_assessments (optional facial_reading_id)",
        "users 1─N facial_analyses · tracker_readings · audit_logs",
    ]
    yy = 22.5
    for r in relationships:
        ax.text(6, yy, "•  " + r, ha="left", va="top", fontsize=7.2, color=SLATE, zorder=5)
        yy -= 3.4

    save(fig, "fig_data_model.png")


# ---------------------------------------------------------------------------
# 4. ML prediction and XAI pipeline
# ---------------------------------------------------------------------------
def ml_pipeline():
    fig, ax = new_fig(13, 6.6)

    # Top row
    top = [
        (2, "1 · Assessment", "PSS-10 + heart rate + HRV\nsleep · workload · mood", EMERALD, EMERALD_L),
        (22, "2 · Feature engineering", "4 derived features:\nHRV/HR · sleep debt\nwork stress · strain", CYAN, CYAN_L),
        (42, "3 · Preprocessing", "Median imputation\nRobustScaler\n25-dim vector", INDIGO, INDIGO_L),
        (62, "4 · Classifier", "XGBoost selected from\nRandomForest / GB / XGB\n5-fold stratified CV", VIOLET, VIOLET_L),
        (82, "5 · Prediction", "Low / Moderate / High / Severe\nclass probabilities\nconfidence", AMBER, AMBER_L),
    ]
    for x, title, body, color, light in top:
        box(ax, x, 67, 16, 21, title, body, fc=light, ec=color, tc=color, bc=SLATE,
            title_size=7.8, body_size=6.7, radius=1.2)
    for x in (18, 38, 58, 78):
        arrow(ax, x, 77.5, x + 4, 77.5, color=SLATE, lw=1.2)

    # Outputs row
    box(ax, 2, 40, 22, 18, "SHAP", "TreeExplainer / KernelExplainer\nper-feature contribution\nsign = increases / reduces",
        fc=VIOLET_L, ec=VIOLET, tc=VIOLET, bc=SLATE, title_size=9.2, body_size=6.9)
    box(ax, 27, 40, 22, 18, "LIME", "Local linear surrogate\n7 if-then rules\nplain-language logic",
        fc=INDIGO_L, ec=INDIGO, tc=INDIGO, bc=SLATE, title_size=9.2, body_size=6.9)
    box(ax, 52, 40, 22, 18, "Global importance", "mean |SHAP| over 200 rows\ncached · 25 features\nGET /explainability/global",
        fc=CYAN_L, ec=CYAN, tc=CYAN, bc=SLATE, title_size=9.2, body_size=6.9)
    box(ax, 77, 40, 21, 18, "RAG coping", "TF-IDF + cosine similarity\n12 interventions\ntop 3 recommendations",
        fc=EMERALD_L, ec=EMERALD, tc=EMERALD, bc=SLATE, title_size=9.2, body_size=6.9)

    arrow(ax, 90, 67, 90, 58, color=AMBER, lw=1.3)
    arrow(ax, 86, 49, 77, 49, color=EMERALD, lw=1.0)
    label(ax, 89.5, 62.5, "prediction", size=6.8, color=AMBER)

    # Metrics strip
    box(ax, 2, 18, 96, 17, "", "",
        fc="#F8FAFC", ec="#E2E8F0")
    ax.text(4, 32.5, "MODEL QUALITY (HELD-OUT TEST SET)", ha="left", va="top",
            fontsize=7.8, fontweight="bold", color=SLATE, zorder=4)
    metrics = [
        ("Accuracy", "86.3%"), ("Precision", "86.0%"), ("Recall", "83.2%"),
        ("Macro F1", "84.5%"), ("ROC-AUC", "97.4%"),
    ]
    mx = 6
    for name, value in metrics:
        ax.text(mx, 26.0, value, ha="left", va="center", fontsize=12.5,
                fontweight="bold", color=INDIGO, zorder=5)
        ax.text(mx, 21.8, name, ha="left", va="center", fontsize=6.8,
                color=MUTED, zorder=5)
        mx += 18.5

    # Fallback
    box(ax, 2, 2, 96, 13, "", "",
        fc=AMBER_L, ec="#FDE68A")
    ax.text(4, 12.5, "GRACEFUL DEGRADATION", ha="left", va="top",
            fontsize=7.8, fontweight="bold", color=AMBER, zorder=4)
    ax.text(4, 9.2, "If model artifacts are unavailable, a transparent rule-based weighted score\n"
                    "(PSS 40% · HRV 25% · sleep 20% · anxiety 15%) is used and clearly labelled.\n"
                    "The API never pretends a heuristic is a trained model.",
            ha="left", va="top", fontsize=6.9, color=SLATE, zorder=4, linespacing=1.3)

    save(fig, "fig_ml_pipeline.png")


# ---------------------------------------------------------------------------
# 5. Multimodal fusion
# ---------------------------------------------------------------------------
def multimodal():
    fig, ax = new_fig(13, 6.8)

    inputs = [
        (2, 72, "Questionnaire", "PSS-10 official scoring\n+ ML prediction as\ncorroboration (not a vote)", EMERALD, EMERALD_L),
        (2, 47, "Voice", "Acoustic features + words\nconfidence-aware fusion\ninside one modality", CYAN, CYAN_L),
        (2, 22, "Facial", "FER+ ONNX · 8 emotions\nvalence/arousal stress map\n0-100 → 0-1", VIOLET, VIOLET_L),
    ]
    for x, y, title, body, color, light in inputs:
        box(ax, x, y, 23, 18, title, body, fc=light, ec=color, tc=color, bc=SLATE,
            title_size=9.0, body_size=7.0, radius=1.2)

    # Gate
    box(ax, 31, 34, 25, 42, "", "", fc="#F8FAFC", ec="#CBD5E1")
    ax.text(43.5, 71.5, "AVAILABILITY GATE", ha="center", va="top",
            fontsize=9.2, fontweight="bold", color=SLATE, zorder=4)
    ax.text(43.5, 53.0,
            "Available modalities only.\nMissing inputs are excluded —\nnever replaced with 0 or 0.5.\n\nEach modality reports:\nscore (0-1), confidence,\nlevel, and evidence detail.",
            ha="center", va="center", fontsize=7.1, color=SLATE,
            zorder=4, linespacing=1.35)

    for y in (81, 56, 31):
        arrow(ax, 25, y, 31, y, color=SLATE, lw=1.2)

    # Weighting
    box(ax, 62, 50, 35, 26, "CONFIDENCE × DECISIVENESS", "weight = max(0.05, confidence)\n× (0.5 + |score − 0.5| × 2)\n\nIf 2+ modalities: no single\nweight above 70%.",
        fc=INDIGO_L, ec="#C7D2FE", tc=INDIGO, bc=SLATE, title_size=8.8, body_size=7.1)
    arrow(ax, 56, 55, 62, 58, color=INDIGO, lw=1.4)

    # Output
    box(ax, 62, 18, 35, 26, "FUSED RESULT", "0-1 score · category\nconfidence · uncertainty\n\nTop-3 RAG recommendations\n+ explicit limitations\n+ non-diagnostic note",
        fc=EMERALD_L, ec="#A7F3D0", tc=EMERALD, bc=SLATE, title_size=8.8, body_size=7.1)
    arrow(ax, 79.5, 50, 79.5, 44, color=EMERALD, lw=1.4)

    # Persistence strip
    box(ax, 31, 8, 66, 8, "", "Persisted to multimodal_assessments: available/missing modalities · per-modality results · weights · contributing factors · limitations",
        fc="#F8FAFC", ec="#CBD5E1", tc=SLATE, bc=SLATE, body_size=7.1)
    arrow(ax, 79.5, 18, 79.5, 16, color=SLATE, lw=1.0)

    # Honesty callout
    box(ax, 2, 2, 96, 4.5, "", "Questionnaire recalls the past month; voice and face capture the moment — related but distinct constructs, never blended into a diagnosis.",
        fc=ROSE_L, ec="#FECDD3", tc=ROSE, bc=SLATE, body_size=7.0)

    save(fig, "fig_multimodal.png")


# ---------------------------------------------------------------------------
# 6. Deployment topology
# ---------------------------------------------------------------------------
def deployment():
    fig, ax = new_fig(13, 5.8)

    # Local panel
    box(ax, 2, 8, 45, 84, "", "", fc="#F8FAFC", ec="#CBD5E1")
    ax.text(24.5, 88.5, "LOCAL DEVELOPMENT", ha="center", va="top",
            fontsize=10, fontweight="bold", color=SLATE, zorder=4)
    box(ax, 5, 66, 39, 15, "Browser", "http://localhost:3000",
        fc=INDIGO_L, ec=INDIGO, tc=INDIGO, bc=SLATE, title_size=8.8, body_size=7.6)
    box(ax, 5, 46, 39, 15, "Next.js dev server", "npm run dev · port 3000",
        fc=CYAN_L, ec=CYAN, tc=CYAN, bc=SLATE, title_size=8.8, body_size=7.6)
    box(ax, 5, 26, 39, 15, "FastAPI + Uvicorn", "uvicorn --reload · port 8000",
        fc=EMERALD_L, ec=EMERALD, tc=EMERALD, bc=SLATE, title_size=8.8, body_size=7.6)
    box(ax, 5, 9, 18, 13, "SQLite", "stress_ai.db",
        fc=AMBER_L, ec=AMBER, tc=AMBER, bc=SLATE, title_size=8.4, body_size=7.2)
    box(ax, 26, 9, 18, 13, "ML artifacts", "ml_engine/models",
        fc=VIOLET_L, ec=VIOLET, tc=VIOLET, bc=SLATE, title_size=8.4, body_size=7.2)
    arrow(ax, 24.5, 66, 24.5, 61, color=SLATE, lw=1.2)
    arrow(ax, 24.5, 46, 24.5, 41, color=SLATE, lw=1.2)
    arrow(ax, 14, 26, 14, 22, color=SLATE, lw=1.2)
    arrow(ax, 35, 26, 35, 22, color=SLATE, lw=1.2)

    # Docker panel
    box(ax, 53, 8, 45, 84, "", "", fc="#F8FAFC", ec="#CBD5E1")
    ax.text(75.5, 88.5, "DOCKER COMPOSE", ha="center", va="top",
            fontsize=10, fontweight="bold", color=SLATE, zorder=4)
    box(ax, 56, 66, 39, 15, "frontend container", "Next.js · port 3000",
        fc=INDIGO_L, ec=INDIGO, tc=INDIGO, bc=SLATE, title_size=8.8, body_size=7.6)
    box(ax, 56, 46, 39, 15, "backend container", "FastAPI · port 8000",
        fc=CYAN_L, ec=CYAN, tc=CYAN, bc=SLATE, title_size=8.8, body_size=7.6)
    box(ax, 56, 26, 39, 15, "postgres container", "PostgreSQL 15 · port 5432",
        fc=EMERALD_L, ec=EMERALD, tc=EMERALD, bc=SLATE, title_size=8.8, body_size=7.6)
    box(ax, 56, 9, 39, 13, "Named volume", "pgdata · schema from database/init.sql",
        fc=AMBER_L, ec=AMBER, tc=AMBER, bc=SLATE, title_size=8.4, body_size=7.2)
    arrow(ax, 75.5, 66, 75.5, 61, color=SLATE, lw=1.2)
    arrow(ax, 75.5, 46, 75.5, 41, color=SLATE, lw=1.2)
    arrow(ax, 75.5, 26, 75.5, 22, color=SLATE, lw=1.2)

    # Bottom note
    box(ax, 2, 0.5, 96, 5.5, "", "Production scaling: multiple Uvicorn workers behind a reverse proxy · stateless API · PostgreSQL · shared ML artifacts · facial inference off the event loop",
        fc=INDIGO_L, ec="#C7D2FE", tc=INDIGO, bc=SLATE, body_size=7.2)

    save(fig, "fig_deployment.png")


# ---------------------------------------------------------------------------
# 7. User journey
# ---------------------------------------------------------------------------
def user_journey():
    fig, ax = new_fig(13, 3.6)

    steps = [
        ("1", "Register / Login", "JWT access + refresh\nsession established"),
        ("2", "Dashboard", "Latest stress level,\ntrends, quick actions"),
        ("3", "Stress Check", "PSS-10 + physiology\n+ workload + notes"),
        ("4", "Prediction & XAI", "Stress class, confidence,\nSHAP + LIME explanation"),
        ("5", "Coping Help", "Top-3 evidence-based\ninterventions"),
        ("6", "Trends & Export", "Analytics charts and\nCSV download"),
    ]
    x = 2
    for i, (num, title, body) in enumerate(steps):
        box(ax, x, 44, 14.5, 32, "", "", fc=WHITE, ec="#E2E8F0", radius=1.4)
        ax.text(x + 7.25, 69.5, num, ha="center", va="center", color=WHITE,
                fontsize=10.5, fontweight="bold", zorder=5,
                bbox=dict(boxstyle="circle,pad=0.42", facecolor=INDIGO,
                          edgecolor=INDIGO, linewidth=0.8))
        ax.text(x + 7.25, 60.0, title, ha="center", va="top", fontsize=8.6,
                fontweight="bold", color=NAVY, zorder=5)
        ax.text(x + 7.25, 54.0, body, ha="center", va="top", fontsize=6.8,
                color=SLATE, zorder=5, linespacing=1.3)
        if i < len(steps) - 1:
            arrow(ax, x + 14.7, 53, x + 16.3, 53, color=INDIGO, lw=1.4)
        x += 16.3

    box(ax, 2, 25, 96, 9, "", "Optional parallel entry points: webcam face scan · voice companion · wearable tracker ingestion — each can feed the multimodal assessment.",
        fc=CYAN_L, ec="#A5F3FC", tc=CYAN, bc=SLATE, body_size=7.2)
    box(ax, 2, 10, 96, 9, "", "A typical first session takes 5–10 minutes. Nothing is shared with anyone else: every record is bound to the signed-in user.",
        fc=EMERALD_L, ec="#A7F3D0", tc=EMERALD, bc=SLATE, body_size=7.2)

    save(fig, "fig_user_journey.png")


if __name__ == "__main__":
    architecture()
    request_lifecycle()
    data_model()
    ml_pipeline()
    multimodal()
    deployment()
    user_journey()
    print("All diagrams generated in", OUT_DIR)
