"""
MediGuide — Symptom Educator
Enter symptoms and get a safe, grounded educational overview. NEVER a diagnosis.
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
/* ── Prominent NOT-a-diagnosis banner ── */
.edu-banner{{
  background:{"linear-gradient(90deg,rgba(46,230,214,0.12),rgba(255,179,71,0.1))" if dark else "linear-gradient(90deg,rgba(15,159,147,0.12),rgba(251,146,60,0.1))"};
  border:{"1px solid rgba(46,230,214,0.3)" if dark else "1px solid rgba(15,159,147,0.3)"};
  border-left:5px solid var(--accent);border-radius:16px;
  padding:.9rem 1.1rem;margin:.5rem 0 1rem;
  color:{"#7ffff4" if dark else "#0f766e"} !important;font-size:.93rem;font-weight:600;line-height:1.5;
}}
.answer-box{{white-space:pre-wrap;line-height:1.75;font-size:1rem;
  color:{"#eef7fb" if dark else "#042033"} !important;
  background:{"rgba(8,28,40,0.65)" if dark else "rgba(255,255,255,0.9)"};
  border:1px solid var(--line);border-left:5px solid var(--accent);
  border-radius:16px;padding:1.05rem 1.15rem;}}
.summary-box{{white-space:pre-wrap;line-height:1.6;font-size:.97rem;
  color:{"#cdf5ef" if dark else "#115e59"} !important;
  background:{"rgba(46,230,214,0.09)" if dark else "rgba(15,159,147,0.08)"};
  border:{"1px solid rgba(46,230,214,0.22)" if dark else "1px solid rgba(15,159,147,0.22)"};
  border-radius:14px;padding:.9rem 1.05rem;margin-top:.7rem;}}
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
    st.caption("Symptom Educator")
    new_theme = st.radio("Color theme", ["Light", "Dark"],
                         index=1 if dark else 0, horizontal=True)
    if new_theme != theme:
        st.session_state["theme"] = new_theme
        st.rerun()
    st.markdown("---")
    summarize = st.checkbox("Generate a short summary", value=True)
    # mode is always patient_education for symptom queries
    mode = "patient_education"
    st.markdown("---")
    with st.expander("Important notice"):
        st.write(
            "This tool provides **educational information only**. "
            "It does NOT diagnose, treat, or replace professional medical advice. "
            "Always consult a qualified healthcare provider for medical concerns."
        )

# ── Hero ──────────────────────────────────────────────────────────────────────
ink = "#fff" if dark else "#042033"
muted = "#a9c0cd" if dark else "#3a5b6c"
grad = "linear-gradient(90deg,#2ee6d6,#ffb347)" if dark else "linear-gradient(100deg,#0f9f93 10%,#0284c7 48%,#f97316 92%)"

st.markdown(
    f"""
    <div style="padding:1rem 0 .3rem;animation:rise .7s ease both">
      <h1 style="font-family:'Fraunces',serif;font-size:clamp(2rem,3.5vw,3rem);
                 font-weight:700;margin:0;line-height:1.05;color:{ink}">
        🔍 Symptom <span style="background:{grad};display:inline;
          -webkit-background-clip:text;-webkit-text-fill-color:transparent;
          background-clip:text">Educator</span>
      </h1>
      <p style="margin-top:.5rem;font-size:1rem;line-height:1.5;color:{muted}">
        Describe your symptoms and get a safe, grounded educational overview from
        approved clinical sources. <strong>Not a diagnosis — always see your doctor.</strong>
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Difference callout ────────────────────────────────────────────────────────
_diff_bg   = "rgba(139,92,246,0.12)" if dark else "rgba(139,92,246,0.08)"
_diff_bdr  = "rgba(139,92,246,0.35)" if dark else "rgba(139,92,246,0.3)"
_diff_fg   = "#c4b5fd" if dark else "#5b21b6"
st.markdown(
    f"""
    <div style="background:{_diff_bg};border:1px solid {_diff_bdr};
                border-left:5px solid {_diff_fg};border-radius:16px;
                padding:.85rem 1.1rem;margin:.3rem 0 .8rem;font-size:.92rem;line-height:1.55">
      <strong style="color:{_diff_fg}">How is this different from MediGuide Assistant?</strong><br>
      <span style="color:{"#e8f4f8" if dark else "#042033"}">
        <b>MediGuide Assistant</b> answers any healthcare question — clinical guidelines,
        insurance policies, medication info — for staff or patient-service teams.<br>
        <b>Symptom Educator</b> is specifically for patients describing what they are
        feeling. It structures the response around educational context for those
        symptoms, flags emergencies, and always advises when to see a doctor.
        The guardrails here are stricter and the output is always patient-facing.
      </span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Safety banner ─────────────────────────────────────────────────────────────
st.markdown(
    '<div class="edu-banner">'
    '🛡️ &nbsp;<strong>Safety first:</strong> This tool NEVER diagnoses. '
    'Emergency symptoms (chest pain, difficulty breathing, sudden severe headache) '
    'will be flagged immediately with guidance to seek urgent care.'
    '</div>',
    unsafe_allow_html=True,
)

# ── Input form ────────────────────────────────────────────────────────────────
left, right = st.columns([1.1, 1], gap="large")

with left:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### Describe your symptoms")

    examples = [
        "Persistent fatigue and mild shortness of breath",
        "Frequent headaches and blurred vision",
        "Joint pain and swelling in the knees",
        "Frequent thirst and increased urination",
        "Persistent dry cough and mild chest tightness",
    ]
    example = st.selectbox(
        "Or pick an example",
        ["— describe your own symptoms below —"] + examples,
        label_visibility="collapsed",
    )
    default_sym = "" if example.startswith("—") else example
    symptoms_input = st.text_area(
        "Symptoms",
        value=default_sym,
        placeholder="e.g. I've had a persistent dry cough for two weeks with mild fatigue…",
        height=110,
        label_visibility="collapsed",
    )

    col_btn, col_clear = st.columns([2, 1], gap="small")
    with col_btn:
        search_btn = st.button(
            "🔍 Get educational overview", type="primary", use_container_width=True
        )
    with col_clear:
        if st.button("✕ Clear", use_container_width=True):
            st.session_state.pop("symptom_result", None)
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    # ── Result ────────────────────────────────────────────────────────────────
    result = st.session_state.get("symptom_result")
    if result:
        st.markdown('<div class="panel" style="margin-top:1rem">', unsafe_allow_html=True)

        guardrails = result.get("guardrails", {})
        risk = guardrails.get("risk_level", "low")
        badge_c = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"
        grounded = result.get("grounded", False)

        st.markdown(
            f'<div style="display:flex;gap:.5rem;flex-wrap:wrap;margin:.3rem 0 .8rem">'
            f'<span class="badge {badge_c}">Risk: {html.escape(str(risk))}</span>'
            f'<span class="badge {"ok" if grounded else "warn"}">'
            f'{"Grounded" if grounded else "Ungrounded"}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        st.markdown("### Educational Overview")
        st.markdown(
            f'<div class="answer-box">{html.escape(result.get("overview", ""))}</div>',
            unsafe_allow_html=True,
        )
        if result.get("summary"):
            st.markdown("### Quick Summary")
            st.markdown(
                f'<div class="summary-box">{html.escape(result["summary"])}</div>',
                unsafe_allow_html=True,
            )

        # ── Download ──────────────────────────────────────────────────────────
        mode_labels = {"clinical_staff":"Clinical Staff","patient_education":"Patient Education","insurance":"Insurance / Benefits"}
        syms = result.get("symptoms", "")
        lines = [
            "MediGuide — Symptom Educational Overview",
            "=" * 45,
            f"Symptoms: {syms}",
            f"Mode: {mode_labels.get(mode, mode)}",
            "",
            "Educational Overview",
            "(This is NOT a diagnosis. See a healthcare provider for medical advice.)",
            "",
            result.get("overview", ""),
        ]
        if result.get("summary"):
            lines += ["", "Quick Summary", result["summary"]]
        lines += ["", "-" * 45, result.get("disclaimer", "")]
        st.download_button(
            "⬇️ Download overview (.txt)",
            "\n".join(lines),
            file_name="symptom_overview.txt",
            mime="text/plain",
            use_container_width=True,
        )

        st.markdown(
            f'<div class="disclaimer">{html.escape(guardrails.get("disclaimer",""))}</div>',
            unsafe_allow_html=True,
        )
        with st.expander("Guardrail checks"):
            for chk in guardrails.get("checks", []):
                st.markdown(f"✓ &nbsp; `{chk}`", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

# ── Trigger API call ──────────────────────────────────────────────────────────
if search_btn:
    s = symptoms_input.strip()
    if not s:
        st.warning("Please describe your symptoms first.")
    else:
        with st.spinner("Screening for safety and searching knowledge base…"):
            try:
                payload = {"symptoms": s, "mode": mode, "summarize": summarize}
                with httpx.Client(timeout=60.0) as client:
                    resp = client.post(f"{API_URL}/symptom-educator", json=payload)
                if resp.status_code == 503:
                    st.warning("Knowledge base still indexing — please wait and retry.")
                elif resp.status_code != 200:
                    st.error(f"Error {resp.status_code}: {resp.text[:300]}")
                else:
                    st.session_state["symptom_result"] = resp.json()
                    st.rerun()
            except Exception as exc:
                st.error(f"Request failed: {exc}")

# ── Right panel: sources ──────────────────────────────────────────────────────
with right:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### Approved sources used")

    result = st.session_state.get("symptom_result")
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
                    f'<span style="background:rgba(46,230,214,0.18) if dark else rgba(15,159,147,0.15);color:{_acc2};'
                    f'border-radius:50%;width:1.5rem;height:1.5rem;display:flex;'
                    f'align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0">{n}</span>'
                    f'<span style="color:{_mut2};font-size:.9rem;line-height:1.5">{txt}</span>'
                    f'</div>'
                    for n, txt in [
                        (1, "Pick a sample symptom or describe your own in the text box"),
                        (2, "MediGuide <strong>screens for emergencies first</strong> — serious symptoms are flagged immediately"),
                        (3, "The knowledge base searches <strong>51 approved documents</strong>"),
                        (4, "Azure OpenAI generates a <strong>safe educational overview</strong> — never a diagnosis"),
                        (5, "You can download the overview and share it with your doctor"),
                    ]
                )}
              </div>
              <p style="color:{_mut2};font-size:.82rem;margin-top:.7rem">
                💡 <strong>This is different from MediGuide Assistant:</strong>
                Enter symptoms here (what you feel). Use MediGuide Assistant
                to ask general healthcare questions.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("**Sample symptoms to try:**")
        for s in [
            "*Persistent fatigue and mild shortness of breath*",
            "*Frequent thirst and increased urination*",
            "*Joint pain and swelling in the knees*",
            "*Persistent dry cough and chest tightness*",
        ]:
            st.write(f"• {s}")
        st.caption(
            "Note: Emergency symptoms like 'chest pain' will be flagged "
            "with emergency guidance — this is the safety guardrail in action."
        )
    else:
        st.caption("Knowledge base documents consulted for this educational overview.")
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
