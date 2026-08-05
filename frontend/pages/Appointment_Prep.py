"""
MediGuide — Appointment Prep
Refactored Streamlit page: modular, typed, and following common best practices.

Preserves existing behavior and session keys (`appt_result`, `theme`).
"""

from __future__ import annotations

import html
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from frontend.lib.api import ApiClient
from frontend.lib.types import ApiResponse, MODE_LABELS, DEFAULT_EXAMPLES
import streamlit as st
from dotenv import load_dotenv

logger = logging.getLogger("mediguide.frontend.appointment_prep")

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

API_URL: str = os.getenv("FRONTEND_API_URL", "http://localhost:8000").rstrip("/")


MODE_LABELS = {
    "clinical_staff": "Clinical Staff",
    "patient_education": "Patient Education",
    "insurance": "Insurance / Benefits",
}

DEFAULT_EXAMPLES = [
    "Type 2 diabetes management",
    "High blood pressure (hypertension)",
    "High cholesterol",
    "Asthma",
    "Prior authorization for medication",
]


def load_css_asset() -> str:
    """Load the appointment prep CSS asset from the frontend assets folder.

    Returns an empty string if the file cannot be read to avoid crashing the page.
    """
    try:
        css_path = Path(__file__).resolve().parents[1] / "assets" / "appointment_prep.css"
        return css_path.read_text(encoding="utf-8")
    except Exception:
        return ""


def render_sidebar(theme: str) -> str:
    st.markdown("### MediGuide")
    st.caption("Appointment Prep")

    new_theme = st.radio("Color theme", ["Light", "Dark"], index=1 if theme == "Dark" else 0, horizontal=True)
    if new_theme != theme:
        st.session_state["theme"] = new_theme
        st.rerun()

    st.markdown("---")
    mode = st.radio(
        "Audience mode",
        options=["clinical_staff", "patient_education", "insurance"],
        format_func=lambda m: MODE_LABELS[m],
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

    return mode


def render_hero(theme: str) -> None:
    ink = "#fff" if theme == "Dark" else "#042033"
    grad = "linear-gradient(90deg,#2ee6d6,#ffb347)" if theme == "Dark" else (
        "linear-gradient(100deg,#0f9f93 10%,#0284c7 48%,#f97316 92%)"
    )

    st.markdown(
        f"""
        <div style="padding:1rem 0 .4rem;animation:rise .7s ease both">
          <h1 style="font-family:'Fraunces',serif;font-size:clamp(2rem,3.5vw,3rem);font-weight:700;margin:0;line-height:1.05;color:{ink}">
            📋 Appointment <span style="background:{grad};display:inline;-webkit-background-clip:text;-webkit-text-fill-color:transparent;">Prep</span>
          </h1>
          <p style="margin-top:.5rem;font-size:1rem;line-height:1.5;color:var(--muted)">
            Enter your condition and MediGuide generates smart, evidence-based questions to make the most of your next doctor visit.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_input_form(mode: str) -> Optional[bool]:
    left, right = st.columns([1.1, 1], gap="large")

    generate_clicked = None
    with left:
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        st.markdown("### What is your condition or concern?")

        example = st.selectbox(
            "Or pick an example",
            ["— type your own below —"] + DEFAULT_EXAMPLES,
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
            generate_clicked = st.button("🩺 Generate questions", type="primary", use_container_width=True)
        with col_clear:
            if st.button("✕ Clear", use_container_width=True):
                st.session_state.pop("appt_result", None)
                st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    return generate_clicked, condition_input


def format_download_text(result: Dict[str, Any]) -> str:
    condition_shown = result.get("condition", "")
    questions = result.get("questions", [])
    mode = result.get("mode", "")
    lines = [
        "MediGuide — Appointment Prep Questions",
        "=" * 45,
        f"Condition: {condition_shown}",
        f"Mode: {MODE_LABELS.get(mode, mode)}",
        "",
        "Questions to ask your doctor:",
        "",
    ]
    for i, q in enumerate(questions, 1):
        lines.append(f"{i}. {q}")
    lines += ["", "-" * 45, result.get("disclaimer", "")]
    return "\n".join(lines)


def trigger_generation(api: ApiClient, condition: str, mode: str) -> None:
    q = condition.strip()
    if not q:
        st.warning("Please enter a condition or concern first.")
        return

    with st.spinner("Searching knowledge base and generating questions…"):
        try:
            payload = {"condition": q, "mode": mode}
            resp = api.post("/appointment-prep", payload)
            if resp.status_code == 503:
                st.warning("Knowledge base still indexing — please wait a few seconds and retry.")
                return
            if resp.status_code != 200:
                st.error(f"Error {resp.status_code}: {resp.text[:300]}")
                return

            st.session_state["appt_result"] = resp.json()
            st.rerun()
        except Exception as exc:
            logger.exception("Appointment prep request failed")
            st.error(f"Request failed: {exc}")


def render_results_panel(theme: str) -> None:
    result = st.session_state.get("appt_result")
    dark = theme == "Dark"
    if not result:
        return

    st.markdown('<div class="panel" style="margin-top:1rem">', unsafe_allow_html=True)
    condition_shown = result.get("condition", "")
    st.markdown(f"### Questions to ask about: *{html.escape(condition_shown)}*")

    guardrails = result.get("guardrails", {})
    risk = guardrails.get("risk_level", "low")
    badge_c = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"

    st.markdown(
        f'<div style="display:flex;gap:.5rem;flex-wrap:wrap;margin:.5rem 0 .8rem">'
        f'<span class="badge {badge_c}">Risk: {html.escape(str(risk))}</span>'
        f'<span class="badge ok">Mode: {html.escape(st.session_state.get("mode", ""))}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    questions = result.get("questions", [])
    if questions:
        for i, q in enumerate(questions, start=1):
            st.markdown(
                f'<div class="question-item"><div class="q-num">{i}</div><div class="q-text">{html.escape(q)}</div></div>',
                unsafe_allow_html=True,
            )

        download_text = format_download_text(result)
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

    st.markdown(f'<div class="disclaimer">{html.escape(result.get("disclaimer", ""))}</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


def render_sources_panel(theme: str) -> None:
    result = st.session_state.get("appt_result")
    dark = theme == "Dark"
    with st.container():
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        st.markdown("### Approved sources used")
        if not result or not result.get("sources"):
            _mut2 = "#a9c0cd" if dark else "#3a5b6c"
            _acc2 = "#2ee6d6" if dark else "#0f9f93"
            st.markdown(
                f"""
                <div style="margin-bottom:1.2rem">
                  <h4 style="color:var(--ink);margin-bottom:.5rem">How it works</h4>
                  <div style="display:flex;flex-direction:column;gap:.5rem">
                    {''.join(
                        f'<div style="display:flex;gap:.7rem;align-items:flex-start">'
                        f'<span style="background:rgba(46,230,214,0.18);color:{_acc2};border-radius:50%;width:1.5rem;height:1.5rem;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0">{n}</span>'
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
                    f'<div class="source-card"><div class="source-meta">[Source {i}] · {html.escape(str(src.get("category","")))} · relevance {src.get("score",0):.2f}</div>'
                    f'<strong style="color:{"#fff" if dark else "#042033"}">{html.escape(str(src.get("title","")))}</strong></div>',
                    unsafe_allow_html=True,
                )
                with st.expander(f"Read excerpt — Source {i}"):
                    st.markdown(
                        f'<pre style="white-space:pre-wrap;font-size:.88rem;color:{"#cfe3ec" if dark else "#234859"};background:{"rgba(8,28,40,0.72)" if dark else "#f7fffd"};border-radius:10px;padding:.8rem .9rem;border:1px solid var(--line)">{html.escape(preview)}</pre>',
                        unsafe_allow_html=True,
                    )
        st.markdown("</div>", unsafe_allow_html=True)


def main() -> None:
    theme = st.session_state.get("theme", "Dark")
    if "mode" not in st.session_state:
        st.session_state["mode"] = "clinical_staff"

    # Render chrome (load CSS asset)
    css = load_css_asset()
    if css:
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

    with st.sidebar:
        mode = render_sidebar(theme)
        st.session_state["mode"] = mode

    render_hero(theme)

    api = ApiClient(API_URL, timeout=60.0)
    generate_clicked, condition_input = render_input_form(mode)

    if generate_clicked:
        trigger_generation(api, condition_input, mode)

    # Results and sources are shown after input form and generation
    render_results_panel(theme)
    render_sources_panel(theme)


if __name__ == "__main__":
    main()
