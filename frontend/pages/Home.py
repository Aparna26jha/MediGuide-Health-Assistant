"""
MediGuide Home — project overview and feature gateway.
"""

from __future__ import annotations

import html
import os
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
API_URL = os.getenv("FRONTEND_API_URL", "http://localhost:8000").rstrip("/")

if "theme" not in st.session_state:
    st.session_state["theme"] = "Light"

with st.sidebar:
    st.markdown("### MediGuide")
    st.caption("Clinical Knowledge & Patient Education")
    st.markdown("**Color theme**")
    st.markdown('<div class="theme-btns">', unsafe_allow_html=True)
    t1, t2 = st.columns(2)
    with t1:
        if st.button(
            "Light",
            key="home_theme_light",
            use_container_width=True,
            type="primary" if st.session_state["theme"] == "Light" else "secondary",
        ):
            st.session_state["theme"] = "Light"
            st.rerun()
    with t2:
        if st.button(
            "Dark",
            key="home_theme_dark",
            use_container_width=True,
            type="primary" if st.session_state["theme"] == "Dark" else "secondary",
        ):
            st.session_state["theme"] = "Dark"
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

dark = st.session_state["theme"] == "Dark"

if dark:
    css = """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');
html,body,.stApp,[data-testid="stAppViewContainer"]{
  font-family:'Outfit',sans-serif!important;
  background:
    radial-gradient(900px 480px at 8% -10%, rgba(46,230,214,.18) 0%, transparent 55%),
    linear-gradient(180deg,#061018 0%,#0b1c28 55%,#07141d 100%)!important;
  color:#f2f8fb!important;
}
[data-testid="stHeader"]{background:transparent!important;}
[data-testid="stSidebar"]{
  background:linear-gradient(180deg,#041018,#0a2430)!important;
  border-right:1px solid rgba(146,210,224,.14)!important;
}
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4,[data-testid="stSidebar"] p,[data-testid="stSidebar"] label,
[data-testid="stSidebar"] .stMarkdown{color:#e8f7f4!important;}
/* Theme toggles: selected = white pill + dark label (never white-on-white) */
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button{
  border-radius:12px!important;
  font-weight:800!important;
  min-height:2.5rem!important;
  background:transparent!important;
  background-image:none!important;
  color:#ffffff!important;
  border:1.5px solid rgba(255,255,255,.42)!important;
  box-shadow:none!important;
}
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button div{
  color:#ffffff!important;
}
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"],
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"],
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"]{
  background:#ffffff!important;
  background-image:none!important;
  color:#042933!important;
  border:1.5px solid #ffffff!important;
  box-shadow:0 6px 16px rgba(0,0,0,.22)!important;
}
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"] p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"] span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"] div,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"] p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"] span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"] div,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"] p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"] span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"] div{
  color:#042933!important;
}
.main .block-container{max-width:1120px;padding-top:1.4rem;padding-bottom:3rem;}
.brand{font-family:'Fraunces',serif;font-size:clamp(2.8rem,5.5vw,3.8rem);font-weight:700;margin:0 0 .35rem;letter-spacing:-.02em;color:#f2f8fb;}
.brand span{color:#2ee6d6;}
.lead{font-size:1.08rem;line-height:1.65;color:#a9c0cd;max-width:42rem;margin:0 0 1.5rem;}
.section-title{font-family:'Fraunces',serif;font-size:1.45rem;margin:1.8rem 0 .4rem;color:#f2f8fb;}
.section-copy{color:#a9c0cd;max-width:46rem;line-height:1.6;margin:0 0 1rem;font-size:.98rem;}
.flow{display:flex;flex-wrap:wrap;gap:.45rem;margin:.55rem 0 1rem;}
.flow span{background:rgba(46,230,214,.10);border:1px solid rgba(46,230,214,.26);border-radius:999px;padding:.32rem .75rem;font-size:.8rem;font-weight:600;color:#9ff5ec;}
.disclaimer{margin-top:1.4rem;padding:.95rem 1.05rem;border-radius:14px;background:#3a2712;border:1px solid rgba(255,179,71,.35);color:#ffd7a1;font-size:.9rem;line-height:1.5;}
.metric-row{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.75rem;margin:0 0 1.5rem;}
.metric{
  background:rgba(14,36,50,.92);
  border:1px solid rgba(146,210,224,.18);
  border-radius:16px;
  padding:.95rem 1.1rem;
  box-shadow:0 10px 24px rgba(0,0,0,.28);
}
.metric .label{font-size:.72rem;color:#8eb4c4;text-transform:uppercase;letter-spacing:.05em;}
.metric .value{font-size:1.4rem;font-weight:700;margin-top:.2rem;color:#f2f8fb;}
/* Tool tiles — target main columns (Streamlit does not nest markdown wrappers) */
section.main div[data-testid="stHorizontalBlock"] div.stButton,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton{height:100%;}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[kind="secondary"],
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"],
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-secondary"],
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="secondary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-secondary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"]{
  background:#122836!important;
  background-image:none!important;
  border:1px solid rgba(146,210,224,.28)!important;
  border-left:5px solid #2ee6d6!important;
  border-radius:16px!important;
  box-shadow:0 12px 28px rgba(0,0,0,.45), 0 2px 6px rgba(0,0,0,.25)!important;
  color:#eef7fb!important;
  text-align:left!important;
  padding:1.15rem 1.2rem!important;
  white-space:normal!important;
  height:100%!important;
  min-height:11.2rem!important;
  font-weight:500!important;
  line-height:1.5!important;
  transform:translateY(-3px);
  transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease!important;
}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button p,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button span,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button div,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button span,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button div{
  color:#eef7fb!important;
  white-space:normal!important;
  text-align:left!important;
}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:hover,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:focus,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:active,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:hover,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:focus,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:active{
  background:#183446!important;
  background-image:none!important;
  border-color:rgba(46,230,214,.5)!important;
  border-left-color:#7ffff4!important;
  color:#eef7fb!important;
  transform:translateY(-7px);
  box-shadow:0 20px 40px rgba(0,0,0,.55), 0 0 0 1px rgba(46,230,214,.12)!important;
  outline:none!important;
}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:hover p,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:focus p,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:active p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:hover p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:focus p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:active p{
  color:#eef7fb!important;
}
"""
else:
    css = """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');
html,body,.stApp,[data-testid="stAppViewContainer"]{
  font-family:'Outfit',sans-serif!important;
  background:
    radial-gradient(900px 480px at 6% -12%, rgba(45,212,191,.38) 0%, transparent 58%),
    radial-gradient(820px 420px at 96% 0%, rgba(251,146,60,.22) 0%, transparent 52%),
    linear-gradient(180deg,#dff8f3 0%,#eef7f8 45%,#f7fbfa 100%)!important;
  color:#042033!important;
}
[data-testid="stHeader"]{background:transparent!important;}
[data-testid="stSidebar"]{
  background:linear-gradient(180deg,#042933,#0a6b63)!important;
  border-right:1px solid rgba(255,255,255,.08)!important;
}
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4,[data-testid="stSidebar"] p,[data-testid="stSidebar"] label,
[data-testid="stSidebar"] .stMarkdown{color:#f3fffc!important;}
/* Theme toggles: selected = white pill + dark label (never white-on-white) */
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button{
  border-radius:12px!important;
  font-weight:800!important;
  min-height:2.5rem!important;
  background:transparent!important;
  background-image:none!important;
  color:#ffffff!important;
  border:1.5px solid rgba(255,255,255,.42)!important;
  box-shadow:none!important;
}
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button div{
  color:#ffffff!important;
}
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"],
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"],
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"]{
  background:#ffffff!important;
  background-image:none!important;
  color:#042933!important;
  border:1.5px solid #ffffff!important;
  box-shadow:0 6px 16px rgba(0,0,0,.22)!important;
}
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"] p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"] span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"] div,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"] p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"] span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"] div,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"] p,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"] span,
section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="stBaseButton-primary"] div{
  color:#042933!important;
}
.main .block-container{max-width:1120px;padding-top:1.4rem;padding-bottom:3rem;}
.brand{font-family:'Fraunces',serif;font-size:clamp(2.8rem,5.5vw,3.8rem);font-weight:700;margin:0 0 .35rem;letter-spacing:-.02em;color:#042033;}
.brand span{color:#0f9f93;}
.lead{font-size:1.08rem;line-height:1.65;color:#3a5b6c;max-width:42rem;margin:0 0 1.5rem;}
.section-title{font-family:'Fraunces',serif;font-size:1.45rem;margin:1.8rem 0 .4rem;color:#042033;}
.section-copy{color:#3a5b6c;max-width:46rem;line-height:1.6;margin:0 0 1rem;font-size:.98rem;}
.flow{display:flex;flex-wrap:wrap;gap:.45rem;margin:.55rem 0 1rem;}
.flow span{background:rgba(15,159,147,.10);border:1px solid rgba(15,159,147,.24);border-radius:999px;padding:.32rem .75rem;font-size:.8rem;font-weight:600;color:#0f766e;}
.disclaimer{margin-top:1.4rem;padding:.95rem 1.05rem;border-radius:14px;background:linear-gradient(135deg,#fff7ed,#ffedd5);border:1px solid rgba(249,115,22,.3);color:#7c2d12;font-size:.9rem;line-height:1.5;}
.metric-row{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.75rem;margin:0 0 1.5rem;}
.metric{
  background:#ffffff;
  border:1px solid rgba(15,159,147,.12);
  border-radius:16px;
  padding:.95rem 1.1rem;
  box-shadow:0 10px 28px rgba(4,41,51,.10), 0 2px 6px rgba(4,41,51,.05);
}
.metric .label{font-size:.72rem;color:#5b7b8a;text-transform:uppercase;letter-spacing:.05em;}
.metric .value{font-size:1.4rem;font-weight:700;margin-top:.2rem;color:#042033;}
/* Tool tiles — same uplifted card look as metrics; Streamlit does not nest wrappers */
section.main div[data-testid="stHorizontalBlock"] div.stButton,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton{height:100%;}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[kind="secondary"],
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"],
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-secondary"],
section.main div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="secondary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[kind="primary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-secondary"],
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button[data-testid="baseButton-primary"]{
  background:#ffffff!important;
  background-image:none!important;
  border:1px solid rgba(15,159,147,.16)!important;
  border-left:5px solid #0f9f93!important;
  border-radius:16px!important;
  box-shadow:0 12px 28px rgba(4,41,51,.12), 0 2px 6px rgba(4,41,51,.06)!important;
  color:#042033!important;
  text-align:left!important;
  padding:1.15rem 1.2rem!important;
  white-space:normal!important;
  height:100%!important;
  min-height:11.2rem!important;
  font-weight:500!important;
  line-height:1.5!important;
  transform:translateY(-3px);
  transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease!important;
}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button p,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button span,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button div,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button span,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button div{
  color:#042033!important;
  white-space:normal!important;
  text-align:left!important;
}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:hover,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:focus,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:active,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:hover,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:focus,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:active{
  background:#ffffff!important;
  background-image:none!important;
  border-color:rgba(15,159,147,.4)!important;
  border-left-color:#0d9488!important;
  color:#042033!important;
  transform:translateY(-7px);
  box-shadow:0 20px 40px rgba(4,41,51,.16), 0 0 0 1px rgba(15,159,147,.1)!important;
  outline:none!important;
}
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:hover p,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:focus p,
section.main div[data-testid="stHorizontalBlock"] div.stButton>button:active p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:hover p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:focus p,
[data-testid="stMain"] div[data-testid="stHorizontalBlock"] div.stButton>button:active p{
  color:#042033!important;
}
"""

st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="brand">Medi<span>Guide</span></div>
    <p class="lead">
      A healthcare GenAI assistant for clinical knowledge and patient education.
      Search approved guidelines, insurance policies, and education documents —
      then generate simple, source-grounded explanations for staff and patient-service teams.
    </p>
    """,
    unsafe_allow_html=True,
)

health = None
try:
    with httpx.Client(timeout=4.0) as client:
        health = client.get(f"{API_URL}/health").json()
except Exception:
    health = None

if health:
    cats = health.get("categories", {})
    st.markdown(
        f"""
        <div class="metric-row">
          <div class="metric"><div class="label">Approved docs</div><div class="value">{html.escape(str(health.get('documents_indexed', 0)))}</div></div>
          <div class="metric"><div class="label">Guidelines</div><div class="value">{html.escape(str(cats.get('Clinical Guidelines', 0)))}</div></div>
          <div class="metric"><div class="label">Model</div><div class="value" style="font-size:1.15rem">{html.escape(str(health.get('model', 'Azure OpenAI')))}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.info("API offline — open a tool page after starting the FastAPI backend.")

st.markdown('<div class="section-title">Who it helps</div>', unsafe_allow_html=True)
st.markdown(
    """
    <p class="section-copy">
      Healthcare teams need assistants that stay inside approved content.
      MediGuide helps clinical staff look up guideline themes, helps patient-service teams
      explain benefits and education in plain language, and clearly says when source evidence
      is insufficient — instead of inventing medical claims.
    </p>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="section-title">How it works</div>', unsafe_allow_html=True)
st.markdown(
    """
    <div class="flow">
      <span>1. Ask a question</span>
      <span>2. Safety guardrails</span>
      <span>3. RAG over approved docs</span>
      <span>4. Azure OpenAI grounded answer</span>
      <span>5. Citations + disclaimer</span>
    </div>
    <p class="section-copy">
      FastAPI + Streamlit + ChromaDB + Docker, powered by Azure OpenAI
      (<code>gpt-5-mini</code>, <code>text-embedding-3-small</code>, Whisper).
      Answers can be summarized, cited, logged, and flagged for human review.
    </p>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="section-title">All six tools</div>', unsafe_allow_html=True)
st.markdown(
    """
    <p class="section-copy">
      Click a tile to open that workspace. Every tool uses the same grounded RAG pipeline,
      safety guardrails, and approved local knowledge base.
    </p>
    """,
    unsafe_allow_html=True,
)

FEATURES = [
    {
        "page": "pages/main_assistant.py",
        "title": "MediGuide Assistant",
        "icon": "🩺",
        "blurb": "Ask guideline, eligibility, or education questions. Get grounded answers, summaries, citations, and clear answer-not-found responses.",
    },
    {
        "page": "pages/Prescription_Analyzer.py",
        "title": "Prescription Analyzer",
        "icon": "💊",
        "blurb": "Upload a prescription image or PDF. Extract drug and condition names safely (no dosages), then generate approved patient education.",
    },
    {
        "page": "pages/Speech_to_Text.py",
        "title": "Voice Assistant",
        "icon": "🎤",
        "blurb": "Speak a question. Whisper transcribes in English, then the same RAG and guardrail pipeline answers with sources.",
    },
    {
        "page": "pages/Appointment_Prep.py",
        "title": "Appointment Prep",
        "icon": "📋",
        "blurb": "Enter a condition and get eight grounded questions to ask a clinician — for visit preparation, not diagnosis.",
    },
    {
        "page": "pages/Symptom_Educator.py",
        "title": "Symptom Educator",
        "icon": "🔍",
        "blurb": "Educational overview only. Never diagnoses. Flags emergency patterns and cites approved education content.",
    },
    {
        "page": "pages/Knowledge_Explorer.py",
        "title": "Knowledge Explorer",
        "icon": "📚",
        "blurb": "Browse the 51 synthetic approved documents so teams can see exactly what the assistant is allowed to use.",
    },
]

for row_start in (0, 3):
    cols = st.columns(3, gap="large")
    for col, feature in zip(cols, FEATURES[row_start : row_start + 3]):
        with col:
            label = f"{feature['icon']}  {feature['title']}\n\n{feature['blurb']}"
            if st.button(
                label,
                key=f"home_tile_{feature['page']}",
                use_container_width=True,
                type="secondary",
            ):
                st.switch_page(feature["page"])

st.markdown('<div class="section-title">Why these six together?</div>', unsafe_allow_html=True)
st.markdown(
    """
    <p class="section-copy">
      One product with multiple entry points: typed Q&amp;A for everyday lookup,
      voice for hands-free access, prescription education for frontline staff,
      appointment prep for patient-service conversations, symptom education with hard safety limits,
      and a document browser for transparency. All six share the same RAG, citations,
      disclaimer, logging, and Azure OpenAI stack.
    </p>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="disclaimer">
      MediGuide is an educational / institutional lookup demo over synthetic documents.
      It is not a doctor, does not diagnose or prescribe, and must not be used for emergency care.
      If source evidence is insufficient, it should say so clearly.
    </div>
    """,
    unsafe_allow_html=True,
)
