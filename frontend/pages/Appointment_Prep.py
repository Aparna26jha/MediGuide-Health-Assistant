"""
MediGuide — Appointment Prep
Enter your condition and get smart, grounded questions to ask your doctor.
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

theme = st.session_state.get("theme", "Dark")
dark = theme == "Dark"

PAGE_CSS = f"""
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');
:root{{
  --ink:{"#f2f8fb" if dark else "#042033"};
  --muted:{"#a9c0cd" if dark else "#3a5b6c"};
  --accent:{"#2ee6d6" if dark else "#0f9f93"};
  --accent2:{"#ffb347" if dark else "#f97316"};
  --card:{"rgba(14,36,50,0.92)" if dark else "rgba(255,255,255,0.88)"};
  --line:{"rgba(146,210,224,0.18)" if dark else "rgba(4,32,51,0.14)"};
  --shadow:{"0 22px 50px rgba(0,0,0,0.45)" if dark else "0 20px 48px rgba(4,41,51,0.12)"};
  --app-bg:{
    "radial-gradient(1000px 520px at 8% -8%,rgba(46,230,214,0.22) 0%,transparent 55%),radial-gradient(900px 480px at 100% 0%,rgba(255,179,71,0.14) 0%,transparent 50%),linear-gradient(180deg,#061018 0%,#0b1c28 50%,#07141d 100%)"
    if dark else
    "radial-gradient(980px 520px at 6% -12%,rgba(45,212,191,0.55) 0%,transparent 58%),radial-gradient(860px 480px at 96% 0%,rgba(251,146,60,0.38) 0%,transparent 52%),linear-gradient(180deg,#d9f7f2 0%,#eaf6f8 42%,#f4fbf9 100%)"
  };
}}
html,body,.stApp,[data-testid="stAppViewContainer"]{{font-family:'Outfit',sans-serif !important;background:var(--app-bg) !important;color:var(--ink) !important;}}
.stApp{{background:var(--app-bg) !important;}}
[data-testid="stHeader"]{{background:transparent !important;}}
{"[data-testid='stSidebar']{background:linear-gradient(180deg,#041018,#0a2430) !important;border-right:1px solid var(--line) !important;}" if dark else "[data-testid='stSidebar']{background:radial-gradient(500px 280px at 20% 0%,rgba(45,212,191,0.28),transparent 60%),linear-gradient(180deg,#042933,#0a6b63) !important;}"}
[data-testid="stSidebar"] *{{color:{"#e8f7f4" if dark else "#f3fffc"} !important;}}
.main .block-container,.main .block-container p,[data-testid="stMarkdownContainer"] p{{color:var(--ink) !important;}}
.main h1,.main h2,.main h3{{color:var(--ink) !important;}}
/* ── Input & selectbox: explicit colors so -webkit-text-fill-color can't hide text ── */
.stTextArea textarea,
.stTextInput input,
[data-testid="stTextArea"] textarea,
[data-testid="stTextInput"] input{{
  background:{"#0e2436" if dark else "#ffffff"} !important;
  color:{"#f0f8fc" if dark else "#042033"} !important;
  -webkit-text-fill-color:{"#f0f8fc" if dark else "#042033"} !important;
  caret-color:{"#f0f8fc" if dark else "#042033"} !important;
  border:{"1px solid rgba(146,210,224,0.3)" if dark else "1.5px solid rgba(15,159,147,.28)"} !important;
  border-radius:14px !important;}}
/* Selectbox: catch the value container and all text inside */
[data-testid="stSelectbox"] [data-baseweb="select"]>div{{
  background:{"#0e2436" if dark else "#ffffff"} !important;
  border:{"1px solid rgba(146,210,224,0.3)" if dark else "1.5px solid rgba(15,159,147,.28)"} !important;}}
[data-testid="stSelectbox"] [data-baseweb="select"] span,
[data-testid="stSelectbox"] [data-baseweb="select"] div,
[data-testid="stSelectbox"] [data-baseweb="select"] p,
[data-testid="stSelectbox"] > div > div,
[data-testid="stSelectbox"] span,
[data-testid="stSelectbox"] p{{
  color:{"#f0f8fc" if dark else "#042033"} !important;
  -webkit-text-fill-color:{"#f0f8fc" if dark else "#042033"} !important;
  background:transparent !important;}}
[data-testid="stExpander"],[data-testid="stExpander"] details,
[data-testid="stExpander"] details>div,[data-testid="stExpander"] details>div>div,
[data-testid="stExpanderDetails"],[data-testid="stExpanderDetails"]>div{{
  background:{"rgba(10,26,42,0.97)" if dark else "rgba(255,255,255,0.96)"} !important;
  color:{"#e8f4f8" if dark else "#042033"} !important;}}
[data-testid="stExpander"] *{{color:{"#e8f4f8" if dark else "#042033"} !important;}}
[data-testid="stExpander"] summary{{background:{"rgba(14,38,56,0.92)" if dark else "rgba(255,255,255,0.92)"} !important;color:{"#e8f4f8" if dark else "#042033"} !important;}}
.panel{{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:1.2rem 1.4rem;box-shadow:var(--shadow);animation:rise .8s ease both;}}
.question-item{{
  display:flex;align-items:flex-start;gap:.7rem;
  background:{"rgba(46,230,214,0.07)" if dark else "rgba(15,159,147,0.07)"};
  border:{"1px solid rgba(46,230,214,0.18)" if dark else "1px solid rgba(15,159,147,0.2)"};
  border-left:{"4px solid #2ee6d6" if dark else "4px solid #0f9f93"};
  border-radius:14px;padding:.75rem 1rem;margin-bottom:.55rem;animation:rise .5s ease both;
}}
.q-num{{
  min-width:1.7rem;height:1.7rem;border-radius:50%;
  background:{"rgba(46,230,214,0.22)" if dark else "rgba(15,159,147,0.18)"};
  color:{"#2ee6d6" if dark else "#0f9f93"} !important;
  display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.85rem;flex-shrink:0;
}}
.q-text{{line-height:1.5;font-size:.97rem;color:{"#e8f4f8" if dark else "#042033"} !important;}}
.badge{{display:inline-flex;align-items:center;gap:.35rem;border-radius:999px;padding:.3rem .75rem;font-size:.78rem;font-weight:700;}}
.badge.ok{{background:{"#123d3a" if dark else "#ccfbf1"};color:{"#8ff5ea" if dark else "#115e59"} !important;}}
.badge.warn{{background:{"#4a3214" if dark else "#ffedd5"};color:{"#ffd089" if dark else "#9a3412"} !important;}}
.badge.bad{{background:{"#4a1b1b" if dark else "#fee2e2"};color:{"#ffb4b4" if dark else "#991b1b"} !important;}}
.source-card{{border-left:4px solid var(--accent);background:{"rgba(16,42,58,0.95)" if dark else "linear-gradient(110deg,#fff,#edfffb)"};border-radius:14px;padding:.9rem 1rem;margin-bottom:.5rem;border:1px solid var(--line);}}
.source-meta{{font-size:.77rem;color:{"#8eb4c0" if dark else "#0f766e"} !important;margin-bottom:.3rem;font-weight:700;}}
.disclaimer{{margin-top:.9rem;padding:.85rem 1rem;border-radius:14px;
  background:{"#3a2712" if dark else "linear-gradient(135deg,#fff7ed,#ffedd5)"};
  border:{"1px solid rgba(255,179,71,0.35)" if dark else "1px solid rgba(249,115,22,.35)"};
  color:{"#ffd7a1" if dark else "#7c2d12"} !important;font-size:.91rem;line-height:1.5;}}
div.stButton>button{{
  background:{"linear-gradient(135deg,#1fd6c5,#0f9f93)" if dark else "linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490)"} !important;
  color:{"#042229" if dark else "#fff"} !important;border:0 !important;border-radius:14px !important;
  padding:.7rem 1.15rem !important;font-weight:800 !important;}}
[data-testid="stDownloadButton"]>button{{
  background:{"linear-gradient(135deg,#1fd6c5,#0f9f93)" if dark else "linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490)"} !important;
  color:{"#042229" if dark else "#fff"} !important;border:0 !important;border-radius:14px !important;
  padding:.7rem 1.15rem !important;font-weight:800 !important;}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px);}}to{{opacity:1;transform:translateY(0);}}}}
"""

st.markdown(f"<style>{PAGE_CSS}</style>", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### MediGuide")
    st.caption("Appointment Prep")
    new_theme = st.radio("Color theme", ["Light", "Dark"],
                         index=1 if dark else 0, horizontal=True)
    if new_theme != theme:
        st.session_state["theme"] = new_theme
        st.rerun()
    st.markdown("---")
    mode = st.radio(
        "Audience mode",
        options=["clinical_staff", "patient_education", "insurance"],
        format_func=lambda m: {
            "clinical_staff": "Clinical Staff",
            "patient_education": "Patient Education",
            "insurance": "Insurance / Benefits",
        }[m],
        index=1,
    )
    st.markdown("---")
    with st.expander("How it works"):
        st.write(
            "1. Enter a medical condition or health concern below\n"
            "2. MediGuide searches 51 approved documents\n"
            "3. Azure OpenAI generates 8 targeted questions to ask your doctor\n"
            "4. Use these questions at your next appointment\n\n"
            "Questions are grounded in real clinical guidelines — not invented."
        )
    with st.expander("Tips"):
        st.write(
            "• Be specific: 'Type 2 diabetes diet' is better than just 'diabetes'\n"
            "• Works best for chronic conditions covered in the knowledge base\n"
            "• Use Patient Education mode for plain-language questions\n"
            "• Use Clinical Staff mode for technical/clinical questions"
        )

# ── Hero ──────────────────────────────────────────────────────────────────────
ink = "#fff" if dark else "#042033"
muted = "#a9c0cd" if dark else "#3a5b6c"
grad = "linear-gradient(90deg,#2ee6d6,#ffb347)" if dark else "linear-gradient(100deg,#0f9f93 10%,#0284c7 48%,#f97316 92%)"

st.markdown(
    f"""
    <div style="padding:1rem 0 .4rem;animation:rise .7s ease both">
      <h1 style="font-family:'Fraunces',serif;font-size:clamp(2rem,3.5vw,3rem);
                 font-weight:700;margin:0;line-height:1.05;color:{ink}">
        📋 Appointment <span style="background:{grad};display:inline;
          -webkit-background-clip:text;-webkit-text-fill-color:transparent;
          background-clip:text">Prep</span>
      </h1>
      <p style="margin-top:.5rem;font-size:1rem;line-height:1.5;color:{muted}">
        Enter your condition and MediGuide generates smart, evidence-based questions
        to make the most of your next doctor visit.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Input form ────────────────────────────────────────────────────────────────
left, right = st.columns([1.1, 1], gap="large")

with left:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### What is your condition or concern?")

    examples = [
        "Type 2 diabetes management",
        "High blood pressure (hypertension)",
        "High cholesterol",
        "Asthma",
        "Prior authorization for medication",
    ]
    example = st.selectbox(
        "Or pick an example",
        ["— type your own below —"] + examples,
        label_visibility="collapsed",
    )

    default_val = "" if example.startswith("—") else example
    condition_input = st.text_input(
        "Condition / concern",
        value=default_val,
        placeholder="e.g. high blood pressure, type 2 diabetes, asthma…",
        label_visibility="collapsed",
    )

    col_btn, col_clear = st.columns([2, 1], gap="small")
    with col_btn:
        generate_btn = st.button(
            "🩺 Generate questions", type="primary", use_container_width=True
        )
    with col_clear:
        if st.button("✕ Clear", use_container_width=True):
            st.session_state.pop("appt_result", None)
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    # ── Result: questions ─────────────────────────────────────────────────────
    result = st.session_state.get("appt_result")
    if result:
        st.markdown('<div class="panel" style="margin-top:1rem">', unsafe_allow_html=True)
        condition_shown = result.get("condition", "")
        st.markdown(f"### Questions to ask about: *{html.escape(condition_shown)}*")

        guardrails = result.get("guardrails", {})
        risk = guardrails.get("risk_level", "low")
        badge_c = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"

        st.markdown(
            f'<div style="display:flex;gap:.5rem;flex-wrap:wrap;margin:.5rem 0 .8rem">'
            f'<span class="badge {badge_c}">Risk: {html.escape(str(risk))}</span>'
            f'<span class="badge ok">Mode: {html.escape(mode.replace("_", " ").title())}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        questions = result.get("questions", [])
        if questions:
            for i, q in enumerate(questions, start=1):
                st.markdown(
                    f'<div class="question-item">'
                    f'  <div class="q-num">{i}</div>'
                    f'  <div class="q-text">{html.escape(q)}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            # ── Download as text ──────────────────────────────────────────────
            mode_labels = {
                "clinical_staff": "Clinical Staff",
                "patient_education": "Patient Education",
                "insurance": "Insurance / Benefits",
            }
            lines = [
                "MediGuide — Appointment Prep Questions",
                "=" * 45,
                f"Condition: {condition_shown}",
                f"Mode: {mode_labels.get(mode, mode)}",
                "",
                "Questions to ask your doctor:",
                "",
            ]
            for i, q in enumerate(questions, 1):
                lines.append(f"{i}. {q}")
            lines += ["", "-" * 45, result.get("disclaimer", "")]
            download_text = "\n".join(lines)

            st.download_button(
                "⬇️ Download questions (.txt)",
                download_text,
                file_name="appointment_questions.txt",
                mime="text/plain",
                use_container_width=True,
            )

        with st.expander("Guardrail checks"):
            for chk in guardrails.get("checks", []):
                st.markdown(f"✓ &nbsp; `{chk}`", unsafe_allow_html=True)

        st.markdown(
            f'<div class="disclaimer">{html.escape(result.get("disclaimer", ""))}</div>',
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

# ── Trigger API call ──────────────────────────────────────────────────────────
if generate_btn:
    q = condition_input.strip()
    if not q:
        st.warning("Please enter a condition or concern first.")
    else:
        with st.spinner("Searching knowledge base and generating questions…"):
            try:
                payload = {"condition": q, "mode": mode}
                with httpx.Client(timeout=60.0) as client:
                    resp = client.post(f"{API_URL}/appointment-prep", json=payload)
                if resp.status_code == 503:
                    st.warning("Knowledge base still indexing — please wait a few seconds and retry.")
                elif resp.status_code != 200:
                    st.error(f"Error {resp.status_code}: {resp.text[:300]}")
                else:
                    st.session_state["appt_result"] = resp.json()
                    st.rerun()
            except Exception as exc:
                st.error(f"Request failed: {exc}")

# ── Right panel: approved sources ─────────────────────────────────────────────
with right:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### Approved sources used")

    result = st.session_state.get("appt_result")
    if not result or not result.get("sources"):
        # ── How it works ──────────────────────────────────────────────────────
        _ink2 = "#e8f4f8" if dark else "#042033"
        _mut2 = "#a9c0cd" if dark else "#3a5b6c"
        _acc2 = "#2ee6d6" if dark else "#0f9f93"
        st.markdown(
            f"""
            <div style="margin-bottom:1.2rem">
              <h4 style="color:{_ink2};margin-bottom:.5rem">How it works</h4>
              <div style="display:flex;flex-direction:column;gap:.5rem">
                {"".join(
                    f'<div style="display:flex;gap:.7rem;align-items:flex-start">'
                    f'<span style="background:rgba(46,230,214,0.18);color:{_acc2};'
                    f'border-radius:50%;width:1.5rem;height:1.5rem;display:flex;'
                    f'align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0">{n}</span>'
                    f'<span style="color:{_mut2};font-size:.9rem;line-height:1.5">{txt}</span>'
                    f'</div>'
                    for n, txt in [
                        (1, "Enter a medical condition or pick an example"),
                        (2, "MediGuide searches <strong>51 approved documents</strong> in the knowledge base"),
                        (3, "Azure OpenAI generates <strong>8 targeted questions</strong> grounded in approved clinical guidelines"),
                        (4, "Bring these questions to your next doctor appointment"),
                        (5, "Download the questions as a text file to take with you"),
                    ]
                )}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("**Sample conditions to try:**")
        for c in [
            "*Type 2 diabetes management*",
            "*High blood pressure lifestyle changes*",
            "*Understanding my insurance coverage*",
            "*Asthma action plan*",
            "*High cholesterol diet*",
        ]:
            st.write(f"• {c}")
    else:
        st.caption("Knowledge base documents used to generate the questions above.")
        for i, src in enumerate(result["sources"], start=1):
            preview = src.get("snippet", "")
            st.markdown(
                f'<div class="source-card">'
                f'<div class="source-meta">[Source {i}] · {html.escape(str(src["category"]))} '
                f'· relevance {src["score"]:.2f}</div>'
                f'<strong style="color:{"#fff" if dark else "#042033"}">'
                f'{html.escape(str(src["title"]))}</strong>'
                f'</div>',
                unsafe_allow_html=True,
            )
            with st.expander(f"Read excerpt — Source {i}"):
                st.markdown(
                    f'<pre style="white-space:pre-wrap;font-size:.88rem;'
                    f'color:{"#cfe3ec" if dark else "#234859"};'
                    f'background:{"rgba(8,28,40,0.72)" if dark else "#f7fffd"};'
                    f'border-radius:10px;padding:.8rem .9rem;border:1px solid var(--line)">'
                    f'{html.escape(preview)}</pre>',
                    unsafe_allow_html=True,
                )
    st.markdown("</div>", unsafe_allow_html=True)