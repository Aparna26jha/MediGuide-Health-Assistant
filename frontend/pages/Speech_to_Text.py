"""
MediGuide — Voice Assistant
Record your health question → Azure Whisper transcribes → RAG answer from approved knowledge base.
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

# ── CSS ───────────────────────────────────────────────────────────────────────
# Key animation trick: use NEGATIVE delays so each bar starts at a different
# point in its cycle. This means even after a page re-render (theme switch),
# the bars are immediately at different heights — no jarring "all-bars-reset" blip.
_WAVE_CSS = """
.wave-container{
  display:flex;align-items:flex-end;justify-content:center;
  gap:6px;height:64px;margin:1.4rem auto 1rem;
}
.wave-bar{
  width:8px;border-radius:5px;
  animation:mediguide-wave 1.4s ease-in-out infinite;
}
.wave-bar:nth-child(1){height:22px;animation-delay:0ms;}
.wave-bar:nth-child(2){height:38px;animation-delay:-140ms;}
.wave-bar:nth-child(3){height:54px;animation-delay:-280ms;}
.wave-bar:nth-child(4){height:42px;animation-delay:-420ms;}
.wave-bar:nth-child(5){height:64px;animation-delay:-560ms;}
.wave-bar:nth-child(6){height:46px;animation-delay:-700ms;}
.wave-bar:nth-child(7){height:32px;animation-delay:-840ms;}
.wave-bar:nth-child(8){height:54px;animation-delay:-980ms;}
.wave-bar:nth-child(9){height:40px;animation-delay:-1120ms;}
.wave-bar:nth-child(10){height:24px;animation-delay:-1260ms;}
@keyframes mediguide-wave{
  0%,100%{transform:scaleY(.35);opacity:.55;}
  50%{transform:scaleY(1);opacity:1;}
}
"""

_WAVE_COLOR_DARK = "background:linear-gradient(180deg,#2ee6d6,#0f9f93);"
_WAVE_COLOR_LIGHT = "background:linear-gradient(180deg,#0f9f93,#0f766e);"
_WAVE_BAR_STYLE = _WAVE_COLOR_DARK if dark else _WAVE_COLOR_LIGHT

PAGE_CSS_DARK = _WAVE_CSS + f"""
:root{{
  --ink:#f2f8fb;--muted:#a9c0cd;--accent:#2ee6d6;--accent-2:#ffb347;
  --card:rgba(14,36,50,0.92);--line:rgba(146,210,224,0.18);
  --shadow:0 22px 50px rgba(0,0,0,0.45);
  --app-bg:
    radial-gradient(1000px 520px at 8% -8%,rgba(46,230,214,0.22) 0%,transparent 55%),
    radial-gradient(900px 480px at 100% 0%,rgba(255,179,71,0.14) 0%,transparent 50%),
    linear-gradient(180deg,#061018 0%,#0b1c28 50%,#07141d 100%);
}}
html,body,.stApp,[data-testid="stAppViewContainer"]{{font-family:'Outfit',sans-serif !important;background:var(--app-bg) !important;color:var(--ink) !important;}}
.stApp{{background:var(--app-bg) !important;}}
[data-testid="stHeader"]{{background:transparent !important;}}
[data-testid="stSidebar"]{{background:linear-gradient(180deg,#041018,#0a2430) !important;border-right:1px solid var(--line) !important;}}
[data-testid="stSidebar"] *{{color:#e8f7f4 !important;}}
.main .block-container,.main .block-container p,.main .block-container label,
.main .block-container span,.main .block-container div,
[data-testid="stMarkdownContainer"],[data-testid="stMarkdownContainer"] p{{color:var(--ink) !important;}}
.main h1,.main h2,.main h3,.main h4{{color:var(--ink) !important;}}
.stTextArea textarea{{background:#102433 !important;color:#f2f8fb !important;border:1px solid var(--line) !important;border-radius:14px !important;}}
[data-testid="stExpander"],
[data-testid="stExpander"] details,
[data-testid="stExpander"] details>div,
[data-testid="stExpander"] details>div>div,
[data-testid="stExpander"] details>div>div>div,
[data-testid="stExpanderDetails"],
[data-testid="stExpanderDetails"]>div,
[data-testid="stExpanderDetails"]>div>div{{background:rgba(10,26,42,0.97) !important;color:#e8f4f8 !important;}}
[data-testid="stExpander"] summary{{background:rgba(14,38,56,0.92) !important;color:#e8f4f8 !important;}}
[data-testid="stExpander"] *{{color:#e8f4f8 !important;}}
[data-testid="stExpander"] code{{background:rgba(6,18,30,0.88) !important;color:#7fd4f0 !important;border-radius:4px;padding:0.1em .35em;}}
.wave-bar{{{_WAVE_BAR_STYLE}}}
.steps{{display:flex;gap:.5rem;margin:.8rem 0 1.2rem;flex-wrap:wrap;}}
.step{{display:flex;align-items:center;gap:.4rem;font-size:.82rem;font-weight:700;padding:.3rem .75rem;border-radius:999px;border:1px solid rgba(146,210,224,0.2);}}
.step.active{{background:rgba(46,230,214,0.18);color:#7ffff4 !important;border-color:rgba(46,230,214,0.4);}}
.step.done{{background:rgba(46,230,214,0.1);color:#4ee8d8 !important;}}
.step.idle{{color:#6a8a9a !important;}}
.transcript-box{{background:rgba(46,230,214,0.08);border:1px solid rgba(46,230,214,0.3);border-left:5px solid #2ee6d6;border-radius:16px;padding:1rem 1.1rem;font-size:1.05rem;line-height:1.6;color:#eef7fb !important;white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;max-width:100%;}}
.answer-box{{white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;max-width:100%;overflow-x:hidden;box-sizing:border-box;line-height:1.7;font-size:1.03rem;color:#eef7fb !important;background:rgba(8,28,40,0.65);border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:16px;padding:1.05rem 1.15rem;}}
.summary-box{{white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;max-width:100%;line-height:1.6;font-size:1rem;color:#cdf5ef !important;background:rgba(46,230,214,0.1);border:1px solid rgba(46,230,214,0.25);border-radius:14px;padding:.9rem 1.05rem;margin-top:.7rem;}}
.disclaimer{{margin-top:.9rem;padding:.85rem 1rem;border-radius:14px;background:#3a2712;border:1px solid rgba(255,179,71,0.35);color:#ffd7a1 !important;font-size:.91rem;line-height:1.5;overflow-wrap:anywhere;word-break:break-word;}}
.badge{{display:inline-flex;align-items:center;gap:.35rem;border-radius:999px;padding:.3rem .75rem;font-size:.78rem;font-weight:700;}}
.badge.ok{{background:#123d3a;color:#8ff5ea !important;}}
.badge.warn{{background:#4a3214;color:#ffd089 !important;}}
.badge.bad{{background:#4a1b1b;color:#ffb4b4 !important;}}
.source-card{{border-left:4px solid var(--accent);background:rgba(16,42,58,0.95);border-radius:14px;padding:.9rem 1rem;margin-bottom:.5rem;border:1px solid var(--line);overflow-wrap:anywhere;word-break:break-word;max-width:100%;}}
.panel{{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:1.2rem 1.3rem;box-shadow:var(--shadow);animation:rise .8s ease both;overflow:hidden;max-width:100%;}}
.panel h3{{font-family:'Fraunces',serif;margin:0 0 .55rem;font-size:1.28rem;color:#fff !important;}}
[data-testid="column"]{{overflow:hidden;min-width:0 !important;}}
.main .block-container{{overflow-x:hidden;}}
.source-meta{{font-size:.77rem;color:#8eb4c4 !important;margin-bottom:.3rem;font-weight:700;}}
.source-body{{white-space:pre-wrap !important;word-break:break-word;line-height:1.55;font-size:.92rem;color:#cfe3ec !important;background:rgba(8,28,40,0.72) !important;border:1px solid var(--line);border-radius:12px;padding:.85rem .95rem;margin:.35rem 0 .45rem;}}
div.stButton>button{{background:linear-gradient(135deg,#1fd6c5,#0f9f93) !important;color:#042229 !important;border:0 !important;border-radius:14px !important;padding:.7rem 1.15rem !important;font-weight:800 !important;}}
[data-testid="stDownloadButton"]>button{{background:linear-gradient(135deg,#1fd6c5,#0f9f93) !important;color:#042229 !important;border:0 !important;border-radius:14px !important;padding:.7rem 1.15rem !important;font-weight:800 !important;}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px);}}to{{opacity:1;transform:translateY(0);}}}}
"""

PAGE_CSS_LIGHT = _WAVE_CSS + f"""
:root{{
  --ink:#042033;--muted:#3a5b6c;--accent:#0f9f93;--card:rgba(255,255,255,0.88);
  --line:rgba(4,32,51,0.14);--shadow:0 20px 48px rgba(4,41,51,0.12);
  --app-bg:
    radial-gradient(980px 520px at 6% -12%,rgba(45,212,191,0.55) 0%,transparent 58%),
    radial-gradient(860px 480px at 96% 0%,rgba(251,146,60,0.38) 0%,transparent 52%),
    linear-gradient(180deg,#d9f7f2 0%,#eaf6f8 42%,#f4fbf9 100%);
}}
html,body,.stApp,[data-testid="stAppViewContainer"]{{font-family:'Outfit',sans-serif !important;background:var(--app-bg) !important;color:var(--ink) !important;}}
.stApp{{background:var(--app-bg) !important;}}
[data-testid="stHeader"]{{background:transparent !important;}}
[data-testid="stSidebar"]{{background:radial-gradient(500px 280px at 20% 0%,rgba(45,212,191,0.28),transparent 60%),linear-gradient(180deg,#042933,#0a6b63) !important;border-right:1px solid rgba(255,255,255,0.1) !important;}}
[data-testid="stSidebar"] *{{color:#f3fffc !important;}}
.main .block-container,.main .block-container p,.main .block-container label,
.main .block-container span,.main .block-container div,
[data-testid="stMarkdownContainer"],[data-testid="stMarkdownContainer"] p{{color:var(--ink) !important;}}
.stTextArea textarea{{background:#fff !important;color:#042033 !important;border:1.5px solid rgba(15,159,147,0.28) !important;border-radius:16px !important;}}
[data-testid="stExpander"],
[data-testid="stExpander"] details,
[data-testid="stExpander"] details>div,
[data-testid="stExpander"] details>div>div,
[data-testid="stExpanderDetails"],
[data-testid="stExpanderDetails"]>div{{background:rgba(255,255,255,0.96) !important;color:#042033 !important;}}
[data-testid="stExpander"] *{{color:#042033 !important;}}
.wave-bar{{{_WAVE_BAR_STYLE}}}
.steps{{display:flex;gap:.5rem;margin:.8rem 0 1.2rem;flex-wrap:wrap;}}
.step{{display:flex;align-items:center;gap:.4rem;font-size:.82rem;font-weight:700;padding:.3rem .75rem;border-radius:999px;border:1px solid rgba(15,159,147,0.2);}}
.step.active{{background:rgba(15,159,147,0.15);color:#0f766e !important;border-color:rgba(15,159,147,0.4);}}
.step.done{{background:rgba(15,159,147,0.08);color:#0ea5a0 !important;}}
.step.idle{{color:#6a8a9a !important;}}
.panel{{background:linear-gradient(180deg,rgba(255,255,255,.95),rgba(255,255,255,.82));border:1px solid rgba(15,159,147,.18);border-radius:24px;padding:1.2rem 1.3rem;box-shadow:var(--shadow);animation:rise .8s ease both;backdrop-filter:blur(14px);overflow:hidden;max-width:100%;}}
.panel h3{{font-family:'Fraunces',serif;margin:0 0 .55rem;font-size:1.28rem;color:#042033 !important;}}
.transcript-box{{background:rgba(15,159,147,0.08);border:1px solid rgba(15,159,147,0.3);border-left:5px solid #0f9f93;border-radius:16px;padding:1rem 1.1rem;font-size:1.05rem;line-height:1.6;color:#042033 !important;white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;max-width:100%;}}
.answer-box{{white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;max-width:100%;overflow-x:hidden;box-sizing:border-box;line-height:1.7;font-size:1.03rem;color:#042033 !important;background:linear-gradient(180deg,#fff,#f0fffc);border:1px solid rgba(15,159,147,.22);border-left:5px solid #0f9f93;border-radius:16px;padding:1.05rem 1.15rem;}}
.summary-box{{white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;max-width:100%;line-height:1.6;font-size:1rem;color:#115e59 !important;background:rgba(15,159,147,0.08);border:1px solid rgba(15,159,147,0.25);border-radius:14px;padding:.9rem 1.05rem;margin-top:.7rem;}}
.disclaimer{{margin-top:.9rem;padding:.85rem 1rem;border-radius:14px;background:linear-gradient(135deg,#fff7ed,#ffedd5);border:1px solid rgba(249,115,22,.35);color:#7c2d12 !important;font-size:.91rem;line-height:1.5;overflow-wrap:anywhere;word-break:break-word;}}
.badge{{display:inline-flex;align-items:center;gap:.35rem;border-radius:999px;padding:.3rem .75rem;font-size:.78rem;font-weight:700;border:1px solid transparent;}}
.badge.ok{{background:#ccfbf1;color:#115e59 !important;border-color:rgba(15,118,110,.2);}}
.badge.warn{{background:#ffedd5;color:#9a3412 !important;}}
.badge.bad{{background:#fee2e2;color:#991b1b !important;}}
.source-card{{border-left:4px solid #0f9f93;background:linear-gradient(110deg,#fff 0%,#edfffb 100%);border-radius:14px;padding:.9rem 1rem;margin-bottom:.5rem;border:1px solid rgba(15,159,147,.2);overflow-wrap:anywhere;word-break:break-word;max-width:100%;}}
[data-testid="column"]{{overflow:hidden;min-width:0 !important;}}
.main .block-container{{overflow-x:hidden;}}
.source-meta{{font-size:.77rem;color:#0f766e !important;margin-bottom:.3rem;font-weight:700;}}
.source-body{{white-space:pre-wrap !important;word-break:break-word;line-height:1.55;font-size:.92rem;color:#234859 !important;background:#fff !important;border:1px solid rgba(15,159,147,.22);border-radius:12px;padding:.85rem .95rem;margin:.35rem 0 .45rem;}}
div.stButton>button{{background:linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490) !important;color:#fff !important;border:0 !important;border-radius:16px !important;padding:.72rem 1.15rem !important;font-weight:800 !important;}}
[data-testid="stDownloadButton"]>button{{background:linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490) !important;color:#fff !important;border:0 !important;border-radius:16px !important;padding:.72rem 1.15rem !important;font-weight:800 !important;}}
@keyframes rise{{from{{opacity:0;transform:translateY(12px);}}to{{opacity:1;transform:translateY(0);}}}}
"""

st.markdown(f"<style>{PAGE_CSS_DARK if dark else PAGE_CSS_LIGHT}</style>", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### MediGuide")
    st.caption("Voice Assistant")

    new_theme = st.radio("Color theme", ["Light", "Dark"],
                         index=1 if dark else 0, horizontal=True)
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
    )
    summarize = st.checkbox("Generate a short summary", value=True)

    st.markdown("---")
    with st.expander("How it works"):
        st.write(
            "1. Click **Start Recording** in the mic widget\n"
            "2. Ask your health question clearly\n"
            "3. Click **Stop** when done\n"
            "4. Press **Transcribe & ask** — Azure Whisper converts your speech to text\n"
            "5. MediGuide searches 51 approved documents and returns a grounded answer"
        )
    with st.expander("Tips for best results"):
        st.write(
            "• Speak in a quiet environment\n"
            "• Use Chrome or Edge for best microphone support\n"
            "• Mention the topic clearly — e.g. *'hypertension'*, *'prior authorization'*\n"
            "• Keep questions under 30 seconds"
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
        🎤 Voice <span style="background:{grad};display:inline;-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text">Assistant</span>
      </h1>
      <p style="margin-top:.5rem;font-size:1rem;line-height:1.5;color:{muted}">
        Ask your healthcare question by voice — MediGuide transcribes your speech and
        finds approved answers from the knowledge base.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Session state initialisation ──────────────────────────────────────────────
if "audio_widget_key" not in st.session_state:
    st.session_state["audio_widget_key"] = 0


def reset_voice():
    """Fully clear recording state and force the audio_input widget to remount."""
    st.session_state["audio_widget_key"] += 1
    st.session_state.pop("pending_audio", None)
    st.session_state.pop("voice_result", None)


# ── Step indicator ─────────────────────────────────────────────────────────────
voice_result = st.session_state.get("voice_result")
has_pending = "pending_audio" in st.session_state

step1 = "done" if has_pending or voice_result else "active"
step2 = "active" if has_pending and not voice_result else ("done" if voice_result else "idle")
step3 = "active" if voice_result else "idle"

st.markdown(
    f"""
    <div class="steps">
      <span class="step {step1}">🎙️ 1&nbsp;&nbsp;Record</span>
      <span style="color:#5a7a8a;align-self:center">›</span>
      <span class="step {step2}">🤖 2&nbsp;&nbsp;Transcribe &amp; Ask</span>
      <span style="color:#5a7a8a;align-self:center">›</span>
      <span class="step {step3}">💡 3&nbsp;&nbsp;Get Answer</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Two-column layout ─────────────────────────────────────────────────────────
left, right = st.columns([1.2, 1], gap="large")

with left:
    # ── Step 1: Record ────────────────────────────────────────────────────────
    if not voice_result and not has_pending:
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        st.markdown("### Step 1 — Record your question")

        # Always-animated wave bars (negative delays prevent reset blip)
        bars_html = (
            '<div class="wave-container">'
            + "".join('<div class="wave-bar"></div>' for _ in range(10))
            + "</div>"
        )
        st.markdown(bars_html, unsafe_allow_html=True)

        st.caption("Speak clearly. Works best in Chrome / Edge.")

        # KEY TRICK: changing the key forces the widget to fully remount → clears recording
        audio_value = st.audio_input(
            "Record your question",
            label_visibility="collapsed",
            key=f"audio_input_{st.session_state['audio_widget_key']}",
        )
        if audio_value:
            st.session_state["pending_audio"] = audio_value
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    # ── Step 2: Send ──────────────────────────────────────────────────────────
    pending = st.session_state.get("pending_audio")
    if pending and not voice_result:
        st.markdown('<div class="panel" style="margin-top:1rem">', unsafe_allow_html=True)
        st.markdown("### Step 2 — Review & ask")
        st.audio(pending, format="audio/wav")

        c_send, c_clear = st.columns(2, gap="small")
        with c_send:
            send_btn = st.button("🎤 Transcribe & ask", type="primary", use_container_width=True)
        with c_clear:
            if st.button("🗑️ Clear & re-record", use_container_width=True):
                reset_voice()
                st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

        if send_btn:
            with st.spinner("Transcribing with Azure Whisper and searching knowledge base…"):
                try:
                    pending.seek(0)
                    audio_bytes = pending.read()
                    mime = getattr(pending, "type", None) or "audio/wav"
                    files = {"file": ("recording.wav", audio_bytes, mime)}
                    form_data = {
                        "mode": mode,
                        "summarize": "true" if summarize else "false",
                    }
                    with httpx.Client(timeout=90.0) as client:
                        resp = client.post(f"{API_URL}/voice-ask", files=files, data=form_data)
                    if resp.status_code == 503:
                        st.warning("Knowledge base still indexing — wait a few seconds.")
                    elif resp.status_code != 200:
                        st.error(f"Error {resp.status_code}: {resp.text[:300]}")
                    else:
                        st.session_state["voice_result"] = resp.json()
                        st.session_state.pop("pending_audio", None)
                        st.rerun()
                except Exception as exc:
                    st.error(f"Request failed: {exc}")

    # ── Step 3: Answer ────────────────────────────────────────────────────────
    if voice_result:
        st.markdown('<div class="panel">', unsafe_allow_html=True)

        transcription = voice_result.get("transcription", "")
        st.markdown("### What I heard")
        st.markdown(
            f"<div class='transcript-box'>🎙️ {html.escape(transcription)}</div>",
            unsafe_allow_html=True,
        )

        guardrails = voice_result.get("guardrails", {})
        risk = guardrails.get("risk_level", "low")
        badge_c = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"
        grounded = voice_result.get("grounded", False)

        st.markdown(
            f"""
            <div style="display:flex;gap:.5rem;flex-wrap:wrap;margin:.7rem 0">
              <span class="badge {badge_c}">Risk: {html.escape(str(risk))}</span>
              <span class="badge {'ok' if grounded else 'warn'}">
                {'Grounded' if grounded else 'Ungrounded'}</span>
              <span class="badge ok">Mode: {html.escape(str(voice_result.get('mode', mode)))}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("### Answer")
        st.markdown(
            f"<div class='answer-box'>{html.escape(voice_result.get('answer', ''))}</div>",
            unsafe_allow_html=True,
        )
        if voice_result.get("summary"):
            st.markdown("### Quick summary")
            st.markdown(
                f"<div class='summary-box'>{html.escape(voice_result['summary'])}</div>",
                unsafe_allow_html=True,
            )
        st.markdown(
            f"<div class='disclaimer'>{html.escape(guardrails.get('disclaimer', ''))}</div>",
            unsafe_allow_html=True,
        )
        with st.expander("Guardrail checks"):
            for chk in guardrails.get("checks", []):
                st.markdown(f"✓ &nbsp; `{chk}`", unsafe_allow_html=True)

        # ── Download answer ───────────────────────────────────────────────────
        _mode_labels = {"clinical_staff":"Clinical Staff","patient_education":"Patient Education","insurance":"Insurance / Benefits"}
        _lines = [
            "MediGuide — Voice Assistant Answer",
            "=" * 45,
            f"Transcribed question: {transcription}",
            f"Mode: {_mode_labels.get(str(voice_result.get('mode', mode)), mode)}",
            f"Risk level: {risk}  |  Grounded: {voice_result.get('grounded', False)}",
            "",
            "Answer",
            voice_result.get("answer", ""),
        ]
        if voice_result.get("summary"):
            _lines += ["", "Quick Summary", voice_result["summary"]]
        _srcs = voice_result.get("sources", [])
        if _srcs:
            _lines += ["", "Sources used"]
            for _i, _s in enumerate(_srcs, 1):
                _lines.append(f"[{_i}] {_s['title']} ({_s['category']}) — score {_s['score']:.2f}")
        _lines += ["", "-" * 45, guardrails.get("disclaimer", "")]
        st.download_button(
            "⬇️ Download answer (.txt)",
            "\n".join(_lines),
            file_name="voice_answer.txt",
            mime="text/plain",
            use_container_width=True,
        )

        if st.button("🎤 Ask another question", type="primary", use_container_width=True):
            reset_voice()
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

# ── Right panel: sources ──────────────────────────────────────────────────────
with right:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### Approved sources used")

    result = st.session_state.get("voice_result")
    if not result or not result.get("sources"):
        st.write("Sources will appear here after you ask a question by voice.")
        st.markdown(
            """
            **Sample questions to try:**
            - *"What lifestyle changes help with high blood pressure?"*
            - *"Explain type 2 diabetes in simple words"*
            - *"Does preventive care need prior authorization?"*
            - *"What should I ask my doctor about high cholesterol?"*
            """
        )
    else:
        st.caption("Approved local documents used to generate the answer above.")
        for i, src in enumerate(result["sources"], start=1):
            path = src.get("source_path") or "local knowledge base"
            preview = src.get("snippet") or ""
            full = src.get("full_text") or preview
            st.markdown(
                f'<div class="source-card">'
                f'<div class="source-meta">[Source {i}] · {html.escape(str(src["category"]))} '
                f'· relevance {src["score"]:.2f}</div>'
                f'<strong style="color:{"#fff" if dark else "#042033"}">'
                f'{html.escape(str(src["title"]))}</strong>'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f"<pre class='source-body'>{html.escape(preview)}</pre>",
                unsafe_allow_html=True,
            )
            st.caption(f"Local file: data/{path}")
            with st.expander(f"Show more — full text for Source {i}"):
                st.markdown(f"**File:** `data/{path}`")
                st.markdown(
                    f"<pre class='source-body'>{html.escape(full)}</pre>",
                    unsafe_allow_html=True,
                )
                st.info(
                    "This text was retrieved from the approved project knowledge base "
                    "(not from Google/web search). That is what makes the answer grounded."
                )
            st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)
