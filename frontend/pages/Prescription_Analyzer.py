"""
MediGuide — Prescription Analyzer Page
Upload a prescription image or PDF → MediGuide extracts drug/condition names
and finds approved patient education content from the knowledge base.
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

st.set_page_config(
    page_title="Prescription Analyzer | MediGuide",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

theme = st.session_state.get("theme", "Dark")

# ── Shared CSS factory ────────────────────────────────────────────────────────
def page_css(dark: bool) -> str:
    if dark:
        return """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');
:root {
  --ink:#f2f8fb; --muted:#a9c0cd; --accent:#2ee6d6; --accent-2:#ffb347;
  --card:rgba(14,36,50,0.92); --line:rgba(146,210,224,0.18);
  --shadow:0 22px 50px rgba(0,0,0,0.45);
  --badge-ok-bg:#123d3a; --badge-ok-fg:#8ff5ea;
  --badge-warn-bg:#4a3214; --badge-warn-fg:#ffd089;
  --badge-bad-bg:#4a1b1b; --badge-bad-fg:#ffb4b4;
  --app-bg:
    radial-gradient(1000px 520px at 8% -8%,rgba(46,230,214,0.22) 0%,transparent 55%),
    radial-gradient(900px 480px at 100% 0%,rgba(255,179,71,0.14) 0%,transparent 50%),
    linear-gradient(180deg,#061018 0%,#0b1c28 50%,#07141d 100%);
}
html,body,.stApp,[data-testid="stAppViewContainer"]{font-family:'Outfit',sans-serif !important;background:var(--app-bg) !important;color:var(--ink) !important;}
.stApp{background:var(--app-bg) !important;}
[data-testid="stHeader"]{background:transparent !important;}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#041018,#0a2430) !important;border-right:1px solid var(--line) !important;}
[data-testid="stSidebar"] *{color:#e8f7f4 !important;}
[data-testid="stSidebar"] label,[data-testid="stSidebar"] p,[data-testid="stSidebar"] span{color:#d9eef3 !important;}
.main .block-container,.main .block-container p,.main .block-container li,.main .block-container label,
.main .block-container span,.main .block-container div,
[data-testid="stMarkdownContainer"],[data-testid="stMarkdownContainer"] p,
[data-testid="stWidgetLabel"] p{color:var(--ink) !important;}
.main h1,.main h2,.main h3,.main h4{color:var(--ink) !important;}
.stTextArea textarea,.stSelectbox [data-baseweb="select"]>div,.stTextInput input{
  background:#102433 !important;color:#f2f8fb !important;border:1px solid var(--line) !important;border-radius:14px !important;}
.stTextArea textarea::placeholder{color:#7f9bab !important;}
div[data-baseweb="select"] *{color:#f2f8fb !important;}

/* ── Expander: force dark background inside ── */
[data-testid="stExpander"],
[data-testid="stExpander"] details,
[data-testid="stExpander"] details>div,
[data-testid="stExpander"] details>div>div,
[data-testid="stExpander"] details>div>div>div,
[data-testid="stExpanderDetails"],
[data-testid="stExpanderDetails"]>div,
[data-testid="stExpanderDetails"]>div>div{background:rgba(10,26,42,0.97) !important;color:#e8f4f8 !important;}
[data-testid="stExpander"] summary{background:rgba(14,38,56,0.92) !important;color:#e8f4f8 !important;}
[data-testid="stExpander"] *{color:#e8f4f8 !important;}
[data-testid="stExpander"] code{background:rgba(6,18,30,0.88) !important;color:#7fd4f0 !important;border-radius:4px;padding:0.1em 0.35em;}
[data-testid="stInfoBlock"],[data-testid="stInfoBlock"]>div{background:rgba(12,30,48,0.92) !important;border:1px solid rgba(46,230,214,0.2) !important;border-radius:10px;}
[data-testid="stInfoBlock"] p,[data-testid="stInfoBlock"] *{color:#c8eaf5 !important;}

/* ── Hero ── */
.page-hero{padding:1.1rem 0 0.5rem;animation:rise 0.7s ease both;}
.page-brand{font-family:'Fraunces',serif;font-size:clamp(2rem,3.5vw,3rem);font-weight:700;color:#fff !important;margin:0;line-height:1.05;}
.page-brand span{background:linear-gradient(90deg,#2ee6d6,#ffb347);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}
.page-tagline{margin-top:.5rem;font-size:1rem;color:var(--muted) !important;line-height:1.5;}

/* ── Safety banner ── */
.safety-banner{background:linear-gradient(90deg,rgba(255,100,100,0.18),rgba(255,150,50,0.12));border:1px solid rgba(255,100,100,0.4);border-left:5px solid #ff6464;border-radius:16px;padding:1rem 1.15rem;margin:.75rem 0 1.1rem;color:#ffdddd !important;font-size:.95rem;line-height:1.55;}

/* ── Panels / cards ── */
.panel{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:1.2rem 1.3rem;box-shadow:var(--shadow);animation:rise 0.8s ease both;}
.panel h3{font-family:'Fraunces',serif;margin:0 0 .55rem;font-size:1.28rem;color:#fff !important;}
.extraction-card{background:rgba(16,42,58,0.9);border:1px solid var(--line);border-radius:18px;padding:1rem 1.1rem;margin-bottom:.8rem;}
.extraction-label{font-size:.74rem;text-transform:uppercase;letter-spacing:.09em;color:var(--muted) !important;font-weight:800;margin-bottom:.4rem;}
.tag{display:inline-block;border-radius:999px;padding:.28rem .75rem;font-size:.82rem;font-weight:700;margin:.2rem .25rem .2rem 0;}
.tag-drug{background:rgba(46,230,214,0.18);color:#7ffff4 !important;}
.tag-cond{background:rgba(255,179,71,0.18);color:#ffd089 !important;}
.tag-none{background:rgba(100,100,100,0.2);color:#8899aa !important;}

/* ── Answer / source ── */
.answer-box{white-space:pre-wrap;line-height:1.7;font-size:1.03rem;color:#eef7fb !important;background:rgba(8,28,40,0.65);border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:16px;padding:1.05rem 1.15rem;}
.summary-box{white-space:pre-wrap;line-height:1.6;font-size:1rem;color:#cdf5ef !important;background:rgba(46,230,214,0.1);border:1px solid rgba(46,230,214,0.25);border-radius:14px;padding:.9rem 1.05rem;margin-top:.7rem;}
.disclaimer{margin-top:.95rem;padding:.9rem 1rem;border-radius:14px;background:#3a2712;border:1px solid rgba(255,179,71,0.35);color:#ffd7a1 !important;font-size:.91rem;line-height:1.5;}
.badge{display:inline-flex;align-items:center;gap:.35rem;border-radius:999px;padding:.3rem .75rem;font-size:.78rem;font-weight:700;}
.badge.ok{background:var(--badge-ok-bg);color:var(--badge-ok-fg) !important;}
.badge.warn{background:var(--badge-warn-bg);color:var(--badge-warn-fg) !important;}
.badge.bad{background:var(--badge-bad-bg);color:var(--badge-bad-fg) !important;}
.source-card{border-left:4px solid var(--accent);background:rgba(16,42,58,0.95);border-radius:14px;padding:.9rem 1rem;margin-bottom:.5rem;border:1px solid var(--line);animation:rise 0.75s ease both;}
.source-meta{font-size:.77rem;color:#8eb4c4 !important;margin-bottom:.3rem;font-weight:700;}
.source-title{color:#ffffff !important;font-weight:700;}
.source-body{white-space:pre-wrap !important;word-break:break-word;line-height:1.55;font-size:.92rem;font-family:'Outfit',sans-serif !important;color:#cfe3ec !important;background:rgba(8,28,40,0.72) !important;border:1px solid var(--line);border-radius:12px;padding:.85rem .95rem;margin:.35rem 0 .45rem;}

div.stButton>button{background:linear-gradient(135deg,#1fd6c5,#0f9f93) !important;color:#042229 !important;border:0 !important;border-radius:14px !important;padding:.7rem 1.15rem !important;font-weight:800 !important;box-shadow:0 12px 28px rgba(46,230,214,0.28);transition:transform .18s ease,box-shadow .18s ease;}
div.stButton>button:hover{transform:translateY(-1px);box-shadow:0 16px 32px rgba(46,230,214,0.38);}
[data-testid="stDownloadButton"]>button{background:linear-gradient(135deg,#1fd6c5,#0f9f93) !important;color:#042229 !important;border:0 !important;border-radius:14px !important;padding:.7rem 1.15rem !important;font-weight:800 !important;}

@keyframes rise{from{opacity:0;transform:translateY(10px);}to{opacity:1;transform:translateY(0);}}
"""

    # Light theme
    return """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');
:root {
  --ink:#042033; --muted:#3a5b6c; --accent:#0f9f93; --accent-2:#f97316;
  --card:rgba(255,255,255,0.88); --line:rgba(4,32,51,0.14);
  --shadow:0 20px 48px rgba(4,41,51,0.12);
  --badge-ok-bg:#ccfbf1; --badge-ok-fg:#115e59;
  --badge-warn-bg:#ffedd5; --badge-warn-fg:#9a3412;
  --badge-bad-bg:#fee2e2; --badge-bad-fg:#991b1b;
  --app-bg:
    radial-gradient(980px 520px at 6% -12%,rgba(45,212,191,0.55) 0%,transparent 58%),
    radial-gradient(860px 480px at 96% 0%,rgba(251,146,60,0.38) 0%,transparent 52%),
    linear-gradient(180deg,#d9f7f2 0%,#eaf6f8 42%,#f4fbf9 100%);
}
html,body,.stApp,[data-testid="stAppViewContainer"]{font-family:'Outfit',sans-serif !important;background:var(--app-bg) !important;color:var(--ink) !important;}
.stApp{background:var(--app-bg) !important;}
[data-testid="stHeader"]{background:transparent !important;}
[data-testid="stSidebar"]{background:radial-gradient(500px 280px at 20% 0%,rgba(45,212,191,0.28),transparent 60%),linear-gradient(180deg,#042933,#0a6b63) !important;border-right:1px solid rgba(255,255,255,0.1) !important;}
[data-testid="stSidebar"] *{color:#f3fffc !important;}
[data-testid="stSidebar"] label,[data-testid="stSidebar"] p,[data-testid="stSidebar"] span{color:#e8fbf7 !important;}
.main .block-container,.main .block-container p,.main .block-container li,.main .block-container label,
.main .block-container span,.main .block-container div,
[data-testid="stMarkdownContainer"],[data-testid="stMarkdownContainer"] p,
[data-testid="stWidgetLabel"] p{color:var(--ink) !important;}
.main h1,.main h2,.main h3,.main h4{color:var(--ink) !important;}
.stTextArea textarea,.stSelectbox [data-baseweb="select"]>div,.stTextInput input{
  background:#ffffff !important;color:#042033 !important;border:1.5px solid rgba(15,159,147,0.28) !important;border-radius:16px !important;box-shadow:0 8px 24px rgba(4,41,51,0.06) !important;}
div[data-baseweb="select"] *{color:#042033 !important;}

/* ── Expander: keep light background in light mode, but ensure readability ── */
[data-testid="stExpander"]{background:rgba(255,255,255,0.82);border:1px solid rgba(15,159,147,0.18);border-radius:14px;}
[data-testid="stExpanderDetails"],[data-testid="stExpanderDetails"]>div,[data-testid="stExpanderDetails"]>div>div{background:rgba(255,255,255,0.96) !important;}
[data-testid="stExpander"] *{color:#042033 !important;}
[data-testid="stExpander"] code{background:#e6fff9 !important;color:#0f766e !important;border-radius:4px;padding:0.1em 0.35em;}

/* ── Hero ── */
.page-hero{padding:1.1rem 0 0.5rem;animation:rise 0.7s ease both;}
.page-brand{font-family:'Fraunces',serif;font-size:clamp(2rem,3.5vw,3rem);font-weight:700;color:#042033 !important;margin:0;line-height:1.05;}
.page-brand span{background:linear-gradient(100deg,#0f9f93 10%,#0284c7 48%,#f97316 92%);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}
.page-tagline{margin-top:.5rem;font-size:1rem;color:var(--muted) !important;line-height:1.5;font-weight:500;}

/* ── Safety banner ── */
.safety-banner{background:linear-gradient(90deg,rgba(254,202,202,0.6),rgba(255,237,213,0.6));border:1px solid rgba(239,68,68,0.35);border-left:5px solid #ef4444;border-radius:16px;padding:1rem 1.15rem;margin:.75rem 0 1.1rem;color:#7f1d1d !important;font-size:.95rem;line-height:1.55;}

/* ── Panels / cards ── */
.panel{background:linear-gradient(180deg,rgba(255,255,255,0.95),rgba(255,255,255,0.82));border:1px solid rgba(15,159,147,0.18);border-radius:24px;padding:1.25rem 1.35rem;box-shadow:var(--shadow);animation:rise 0.8s ease both;backdrop-filter:blur(14px);}
.panel h3{font-family:'Fraunces',serif;margin:0 0 .55rem;font-size:1.28rem;color:#042033 !important;}
.extraction-card{background:rgba(255,255,255,0.9);border:1px solid rgba(15,159,147,0.18);border-radius:18px;padding:1rem 1.1rem;margin-bottom:.8rem;box-shadow:0 8px 20px rgba(4,41,51,0.06);}
.extraction-label{font-size:.74rem;text-transform:uppercase;letter-spacing:.09em;color:#4b7284 !important;font-weight:800;margin-bottom:.4rem;}
.tag{display:inline-block;border-radius:999px;padding:.28rem .75rem;font-size:.82rem;font-weight:700;margin:.2rem .25rem .2rem 0;}
.tag-drug{background:#ccfbf1;color:#115e59 !important;}
.tag-cond{background:#ffedd5;color:#9a3412 !important;}
.tag-none{background:#f0f4f8;color:#6b8090 !important;}

/* ── Answer / source ── */
.answer-box{white-space:pre-wrap;line-height:1.7;font-size:1.03rem;color:#042033 !important;background:linear-gradient(180deg,#fff,#f0fffc);border:1px solid rgba(15,159,147,0.22);border-left:5px solid #0f9f93;border-radius:16px;padding:1.05rem 1.15rem;box-shadow:inset 0 1px 0 rgba(255,255,255,.8);}
.summary-box{white-space:pre-wrap;line-height:1.6;font-size:1rem;color:#115e59 !important;background:rgba(15,159,147,0.08);border:1px solid rgba(15,159,147,0.25);border-radius:14px;padding:.9rem 1.05rem;margin-top:.7rem;}
.disclaimer{margin-top:.95rem;padding:.9rem 1rem;border-radius:14px;background:linear-gradient(135deg,#fff7ed,#ffedd5);border:1px solid rgba(249,115,22,0.35);color:#7c2d12 !important;font-size:.91rem;line-height:1.5;box-shadow:0 8px 20px rgba(249,115,22,0.08);}
.badge{display:inline-flex;align-items:center;gap:.35rem;border-radius:999px;padding:.3rem .75rem;font-size:.78rem;font-weight:800;border:1px solid transparent;}
.badge.ok{background:var(--badge-ok-bg);color:var(--badge-ok-fg) !important;border-color:rgba(15,118,110,0.2);}
.badge.warn{background:var(--badge-warn-bg);color:var(--badge-warn-fg) !important;border-color:rgba(154,52,18,0.18);}
.badge.bad{background:var(--badge-bad-bg);color:var(--badge-bad-fg) !important;border-color:rgba(153,27,27,0.18);}
.source-card{border-left:4px solid #0f9f93;background:linear-gradient(110deg,#fff 0%,#edfffb 100%);border-radius:14px;padding:.9rem 1rem;margin-bottom:.5rem;border:1px solid rgba(15,159,147,0.2);animation:rise 0.75s ease both;box-shadow:0 8px 20px rgba(4,41,51,0.06);}
.source-meta{font-size:.77rem;color:#0f766e !important;margin-bottom:.3rem;font-weight:700;}
.source-title{color:#042033 !important;font-weight:700;}
.source-body{white-space:pre-wrap !important;word-break:break-word;line-height:1.55;font-size:.92rem;font-family:'Outfit',sans-serif !important;color:#234859 !important;background:#ffffff !important;border:1px solid rgba(15,159,147,0.22);border-radius:12px;padding:.85rem .95rem;margin:.35rem 0 .45rem;box-shadow:0 6px 16px rgba(4,41,51,0.05);}

div.stButton>button{background:linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490) !important;color:#ffffff !important;border:0 !important;border-radius:16px !important;padding:.72rem 1.15rem !important;font-weight:800 !important;box-shadow:0 14px 30px rgba(15,118,110,0.28);transition:transform .18s ease,box-shadow .18s ease;}
div.stButton>button:hover{transform:translateY(-1px);box-shadow:0 18px 34px rgba(15,118,110,0.36);}
[data-testid="stDownloadButton"]>button{background:linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490) !important;color:#ffffff !important;border:0 !important;border-radius:16px !important;padding:.72rem 1.15rem !important;font-weight:800 !important;}

@keyframes rise{from{opacity:0;transform:translateY(12px);}to{opacity:1;transform:translateY(0);}}
"""


st.markdown(f"<style>{page_css(theme == 'Dark')}</style>", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### MediGuide")
    st.caption("Prescription Analyzer")

    new_theme = st.radio(
        "Color theme", ["Light", "Dark"],
        index=1 if theme == "Dark" else 0,
        horizontal=True,
    )
    if new_theme != theme:
        st.session_state["theme"] = new_theme
        st.rerun()

    st.markdown("---")
    mode = st.radio(
        "Assistant mode",
        options=["clinical_staff", "patient_education", "insurance"],
        format_func=lambda m: {
            "clinical_staff": "Clinical Staff",
            "patient_education": "Patient Education",
            "insurance": "Insurance / Benefits",
        }[m],
        index=1,
    )

    summarize = st.checkbox("Generate a short summary", value=True)

    st.markdown("---")
    st.markdown("**Safety posture**")
    st.write("No dosage display · No diagnosis · Guardrail checked · Source grounded")

    st.markdown("---")
    st.markdown("**What this page does**")
    st.write(
        "Upload a prescription or medical document → MediGuide reads drug and condition names "
        "→ finds approved patient education → explains in simple language."
    )


# ── Hero ──────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="page-hero">
      <h1 class="page-brand">💊 Prescription <span>Analyzer</span></h1>
      <p class="page-tagline">
        Upload your prescription or medical document — MediGuide extracts drug and condition
        names, then finds approved patient education to help you understand your health better.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="safety-banner">
      <strong>🛡️ Safety Notice:</strong> This tool does <strong>not</strong> read or display
      dosage instructions. It does <strong>not</strong> suggest changes to your prescription.
      It only surfaces approved educational content about conditions and medications.
      For any medical decisions, always consult your licensed clinician.
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Layout ────────────────────────────────────────────────────────────────────
left, right = st.columns([1.2, 1], gap="large")

with left:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### Upload your document")

    st.markdown(
        """
        <div style="border:2px dashed rgba(46,230,214,0.35);border-radius:22px;
                    background:rgba(14,36,50,0.5);padding:1.8rem 1.5rem;
                    text-align:center;margin:.75rem 0;">
          <div style="font-size:2.8rem;margin-bottom:.4rem;">📄</div>
          <div style="font-size:1.05rem;font-weight:700;color:#2ee6d6;">
            Prescription image or PDF
          </div>
          <div style="font-size:.87rem;color:#a9c0cd;margin-top:.25rem;">
            Supported: JPG · PNG · WEBP · PDF &nbsp;·&nbsp; Max 10 MB
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    uploaded = st.file_uploader(
        "Choose file",
        type=["jpg", "jpeg", "png", "webp", "pdf"],
        label_visibility="collapsed",
    )

    if uploaded:
        if uploaded.type and uploaded.type.startswith("image/"):
            st.image(uploaded, caption="Uploaded prescription preview", use_container_width=True)
        else:
            st.info(f"PDF uploaded: **{uploaded.name}** ({uploaded.size // 1024} KB)")

    analyze_btn = st.button(
        "Analyze prescription",
        type="primary",
        use_container_width=True,
        disabled=uploaded is None,
    )
    st.markdown("</div>", unsafe_allow_html=True)

    # ── Results area ─────────────────────────────────────────────────────────
    result = st.session_state.get("rx_result")

    if analyze_btn and uploaded:
        with st.spinner("Reading document and finding relevant education..."):
            try:
                uploaded.seek(0)
                file_bytes = uploaded.read()
                files = {"file": (uploaded.name, file_bytes, uploaded.type or "application/octet-stream")}
                form_data = {
                    "mode": mode,
                    "summarize": "true" if summarize else "false",
                }
                with httpx.Client(timeout=120.0) as client:
                    resp = client.post(
                        f"{API_URL}/analyze-prescription",
                        files=files,
                        data=form_data,
                    )
                if resp.status_code == 503:
                    st.warning("Knowledge base is still indexing. Wait 10–20 seconds and try again.")
                elif resp.status_code == 415:
                    st.error("Unsupported file type. Upload JPG, PNG, WEBP, or PDF.")
                elif resp.status_code != 200:
                    st.error(f"Error {resp.status_code}: {resp.text[:300]}")
                else:
                    st.session_state["rx_result"] = resp.json()
                    result = st.session_state["rx_result"]
            except Exception as exc:
                st.error(f"Request failed: {exc}")

    if result:
        ext = result.get("extraction", {})
        guardrails = result.get("guardrails", {})
        risk = guardrails.get("risk_level", "low")
        grounded = result.get("grounded", False)
        badge_class = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"

        st.markdown('<div class="panel" style="margin-top:1rem">', unsafe_allow_html=True)

        # Guardrail badges — same as main app
        mode_label = {"clinical_staff": "Clinical Staff", "patient_education": "Patient Education",
                      "insurance": "Insurance / Benefits"}.get(result.get("mode", mode), mode)
        st.markdown(
            f"""
            <div style="display:flex;gap:.5rem;flex-wrap:wrap;margin-bottom:.8rem">
              <span class="badge {badge_class}">Risk: {html.escape(str(risk))}</span>
              <span class="badge {'ok' if grounded else 'warn'}">{'Grounded' if grounded else 'Not grounded'}</span>
              <span class="badge ok">Mode: {html.escape(str(mode))}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("### What was found in the document")
        readable = ext.get("readable", False)
        if not readable:
            st.warning(f"Could not read the document. Notes: {ext.get('notes', 'Unknown')}")
        else:
            st.caption(f"Document type detected: **{ext.get('document_type', 'document')}**")

            drugs = ext.get("drugs", [])
            drug_tags = " ".join(
                f'<span class="tag tag-drug">💊 {html.escape(d)}</span>' for d in drugs
            ) if drugs else '<span class="tag tag-none">None identified</span>'
            st.markdown(
                f'<div class="extraction-card">'
                f'<div class="extraction-label">Medications mentioned</div>'
                f'{drug_tags}'
                f'</div>',
                unsafe_allow_html=True,
            )

            conditions = ext.get("conditions", [])
            cond_tags = " ".join(
                f'<span class="tag tag-cond">🏥 {html.escape(c)}</span>' for c in conditions
            ) if conditions else '<span class="tag tag-none">None identified</span>'
            st.markdown(
                f'<div class="extraction-card">'
                f'<div class="extraction-label">Conditions / diagnoses mentioned</div>'
                f'{cond_tags}'
                f'</div>',
                unsafe_allow_html=True,
            )

            if ext.get("notes"):
                st.caption(f"Note: {ext['notes']}")

        st.markdown("### Educational content")
        education = result.get("education", "")
        st.markdown(
            f"<div class='answer-box'>{html.escape(education)}</div>",
            unsafe_allow_html=True,
        )

        if result.get("summary"):
            st.markdown("### Quick summary")
            st.markdown(
                f"<div class='summary-box'>{html.escape(result['summary'])}</div>",
                unsafe_allow_html=True,
            )

        st.markdown(
            f"<div class='disclaimer'>{html.escape(result.get('disclaimer', ''))}</div>",
            unsafe_allow_html=True,
        )

        with st.expander("Guardrail checks"):
            checks = guardrails.get("checks", [])
            st.write(checks if checks else "No guardrail flags triggered.")

        # ── Download analysis ─────────────────────────────────────────────────
        _extraction = result.get("extraction", {})
        _mode_labels = {"clinical_staff":"Clinical Staff","patient_education":"Patient Education","insurance":"Insurance / Benefits"}
        _lines = [
            "MediGuide — Prescription Analysis",
            "=" * 45,
            f"Document type: {_extraction.get('document_type', 'unknown')}",
            f"Drugs identified: {', '.join(_extraction.get('drugs', [])) or 'none'}",
            f"Conditions identified: {', '.join(_extraction.get('conditions', [])) or 'none'}",
        ]
        if _extraction.get("notes"):
            _lines.append(f"Notes: {_extraction['notes']}")
        _lines += [
            "",
            "Patient Education Content",
            result.get("education", ""),
        ]
        if result.get("summary"):
            _lines += ["", "Quick Summary", result["summary"]]
        _srcs = result.get("sources", [])
        if _srcs:
            _lines += ["", "Sources used"]
            for _i, _s in enumerate(_srcs, 1):
                _lines.append(f"[{_i}] {_s['title']} ({_s['category']}) — score {_s['score']:.2f}")
        _lines += ["", "-" * 45, result.get("disclaimer", "")]
        st.download_button(
            "⬇️ Download analysis (.txt)",
            "\n".join(_lines),
            file_name="prescription_analysis.txt",
            mime="text/plain",
            use_container_width=True,
        )

        st.markdown("</div>", unsafe_allow_html=True)

# ── Right panel: sources ──────────────────────────────────────────────────────
with right:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### Approved sources used")
    result = st.session_state.get("rx_result")

    if not result or not result.get("sources"):
        st.write("Sources from the approved knowledge base will appear here after analyzing a document.")
        st.markdown(
            """
            **How it works**
            1. Upload a prescription image or PDF
            2. MediGuide reads drug and condition names *(dosage intentionally excluded)*
            3. Searches 51 approved documents in the knowledge base
            4. Explains your conditions in plain language with cited sources
            """
        )
        st.markdown("---")
        st.markdown("**Try uploading a prescription that mentions:**")
        for item in [
            "Hypertension / blood pressure medications",
            "Diabetes / metformin / insulin",
            "Asthma / inhalers / bronchodilators",
            "Cholesterol / statins",
            "Antibiotics / infections",
        ]:
            st.write(f"• {item}")
    else:
        st.caption("Excerpts from approved local documents used to generate the education content.")
        for i, src in enumerate(result["sources"], start=1):
            path = src.get("source_path") or "local knowledge base"
            preview = src.get("snippet") or ""
            full = src.get("full_text") or preview

            st.markdown(
                f'<div class="source-card">'
                f'<div class="source-meta">[Source {i}] · {html.escape(str(src["category"]))} '
                f'· relevance {src["score"]:.2f}</div>'
                f'<div class="source-title">{html.escape(str(src["title"]))}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f"<pre class='source-body'>{html.escape(preview)}</pre>",
                unsafe_allow_html=True,
            )
            st.caption(f"Local file: data/{path}")
            with st.expander(f"Show full text — Source {i}"):
                st.markdown(f"**File:** `data/{path}`")
                st.markdown(
                    f"<pre class='source-body'>{html.escape(full)}</pre>",
                    unsafe_allow_html=True,
                )
                st.info(
                    "This text was retrieved from the approved project knowledge base "
                    "(not from Google/web search). That is what makes the answer grounded."
                )
            st.markdown("<div style='height:.4rem'></div>", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)
