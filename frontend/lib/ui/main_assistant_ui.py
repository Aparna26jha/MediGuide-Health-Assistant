"""UI helpers for the MediGuide main assistant page."""

from __future__ import annotations

import html
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st

logger = logging.getLogger(__name__)


def load_theme_css(theme: str) -> None:
    css_path = Path(__file__).resolve().parents[2] / "assets" / "main_assistant.css"
    if css_path.exists():
        with open(css_path, "r", encoding="utf-8") as css_file:
            css_text = css_file.read()
            theme_class = "theme-dark" if theme == "Dark" else "theme-light"
            st.markdown(f"<style>{css_text}</style>", unsafe_allow_html=True)
            st.markdown(
                f"<script>document.documentElement.className = '{theme_class}';</script>",
                unsafe_allow_html=True,
            )
    else:
        logger.warning("CSS asset not found: %s", css_path)


def render_sidebar() -> Dict[str, Any]:
    with st.sidebar:
        st.markdown("### MediGuide")
        st.caption("Approved-content healthcare RAG assistant")
        theme = st.radio(
            "Theme",
            ["Light", "Dark"],
            index=1 if st.session_state.get("theme") == "Dark" else 0,
            horizontal=True,
        )
        st.session_state["theme"] = theme
        st.markdown(
            f'<span class="theme-chip">{"Dark mode on" if theme == "Dark" else "Light mode on"}</span>',
            unsafe_allow_html=True,
        )

        st.markdown("---")
        mode = st.radio(
            "Assist mode",
            options=["clinical_staff", "patient_education", "insurance"],
            format_func=lambda m: {
                "clinical_staff": "Clinical Staff",
                "patient_education": "Patient Education",
                "insurance": "Insurance / Benefits",
            }[m],
        )
        st.checkbox("Also generate a short summary", value=True, key="summarize")
        st.checkbox("Compare all 3 modes side-by-side", value=False, key="compare_modes")
        st.markdown("---")
        st.markdown("**Safety posture**")
        st.write("No diagnosis • No prescribing • Emergency redirect • PII redaction • Source grounding")
    return {"theme": theme, "mode": mode}


def render_health_panel(health: Optional[Dict[str, Any]] = None) -> None:
    if health:
        cats = health.get("categories", {})
        model_name = html.escape(str(health.get("model", "gpt-5-mini")))
        provider = html.escape(str(health.get("provider", "azure_openai")))
        prompt_ver = html.escape(str(health.get("prompt_version", "")))
        st.markdown(
            f"""
            <div class="metric-row">
              <div class="metric"><div class="label">Knowledge docs</div><div class="value">{health.get('documents_indexed', 0)}</div></div>
              <div class="metric"><div class="label">Guidelines</div><div class="value">{cats.get('Clinical Guidelines', 0)}</div></div>
              <div class="metric"><div class="label">Azure model</div><div class="value" style="font-size:1.05rem">{model_name}</div></div>
            </div>
            <p style="opacity:.75;font-size:.85rem;margin-top:.35rem">Provider: {provider} · Prompt: {prompt_ver}</p>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.warning(
            "Cannot reach the API. Start the backend and refresh this page."
        )


def render_question_panel(mode: str) -> Optional[str]:
    st.markdown("### Ask a grounded question")
    examples = {
        "clinical_staff": [
            "What are first-line lifestyle measures for adult hypertension?",
            "Summarize antibiotic stewardship points for uncomplicated viral URI.",
        ],
        "patient_education": [
            "Explain high blood pressure in simple words for a patient.",
            "What should someone with type 2 diabetes bring to a clinic visit?",
        ],
        "insurance": [
            "Does an annual wellness visit usually need prior authorization?",
        ],
    }.get(mode, [])
    example = st.selectbox("Try an example", ["— or type your own —"] + examples)
    default_text = "" if example.startswith("—") else example
    question = st.text_area("Question", value=default_text, height=140)
    return question.strip() if question else None


def _render_badges(response: Dict[str, Any]) -> None:
    risk = response["guardrails"]["risk_level"]
    grounded = response.get("grounded", False)
    answer_not_found = response.get("answer_not_found", False)
    badge_class = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"
    st.markdown(
        f"""
        <div style="display:flex;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.8rem">
          <span class="badge {badge_class}">Risk: {html.escape(str(risk))}</span>
          <span class="badge {'ok' if grounded else 'warn'}">{'Grounded' if grounded else 'Not grounded'}</span>
          <span class="badge {'warn' if answer_not_found else 'ok'}">{'Answer not found' if answer_not_found else 'Sources found'}</span>
          <span class="badge ok">Mode: {html.escape(str(response.get('mode', '')))}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_answer_panel(response: Dict[str, Any]) -> None:
    if not response:
        return
    st.markdown("<div class='panel'>", unsafe_allow_html=True)
    _render_badges(response)
    st.markdown("### Answer")
    st.markdown(f"<div class='answer-box'>{html.escape(response['answer'])}</div>", unsafe_allow_html=True)
    if response.get("summary"):
        st.markdown("### Quick summary")
        st.write(response["summary"])
    st.markdown(f"<div class='disclaimer'>{html.escape(response['guardrails']['disclaimer'])}</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


def render_sources_panel(response: Optional[Dict[str, Any]], theme: str) -> None:
    st.markdown("### Retrieved sources")
    st.caption(
        "These are proof snippets from local project documents. When the answer says [Source 1], that maps to the first card below."
    )
    if not response or not response.get("sources"):
        ink = "#e8f4f8" if theme == "Dark" else "#042033"
        muted = "#a9c0cd" if theme == "Dark" else "#3a5b6c"
        accent = "#2ee6d6" if theme == "Dark" else "#0f9f93"
        st.markdown(
            f"""
            <div style="margin-bottom:1.2rem">
              <h4 style="color:{ink};margin-bottom:.5rem">How it works</h4>
              <div style="display:flex;flex-direction:column;gap:.5rem">
                <div style="display:flex;gap:.7rem;align-items:flex-start">
                  <span style="background:rgba(46,230,214,0.18);color:{accent};border-radius:50%;width:1.5rem;height:1.5rem;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0">1</span>
                  <span style="color:{muted};font-size:.9rem;line-height:1.5">Pick an example or type your own question.</span>
                </div>
                <div style="display:flex;gap:.7rem;align-items:flex-start">
                  <span style="background:rgba(46,230,214,0.18);color:{accent};border-radius:50%;width:1.5rem;height:1.5rem;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0">2</span>
                  <span style="color:{muted};font-size:.9rem;line-height:1.5">Choose the audience mode and generate a grounded answer.</span>
                </div>
                <div style="display:flex;gap:.7rem;align-items:flex-start">
                  <span style="background:rgba(46,230,214,0.18);color:{accent};border-radius:50%;width:1.5rem;height:1.5rem;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0">3</span>
                  <span style="color:{muted};font-size:.9rem;line-height:1.5">MediGuide searches approved content and shows sources below.</span>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        for i, source in enumerate(response["sources"], 1):
            st.markdown(
                f"<div class='source-card'>"
                f"<div class='meta'>[Source {i}] {html.escape(source.get('title', 'Untitled'))}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if source.get("snippet"):
                st.markdown(f"<pre class='source-body'>{html.escape(source['snippet'])}</pre>", unsafe_allow_html=True)
            st.caption(f"Local file: data/{source.get('source_path','unknown')} ")
            with st.expander(f"Show more — full text for Source {i}"):
                st.markdown(f"<pre class='source-body'>{html.escape(source.get('full_text',''))}</pre>", unsafe_allow_html=True)
                st.info("This text was retrieved from the approved local knowledge base.")


def render_compare_panel(compare_results: Dict[str, Any]) -> None:
    st.markdown("---")
    st.markdown("### Comparing all 3 modes")
    c1, c2, c3 = st.columns(3)
    mapping = {
        "clinical_staff": ("Clinical Staff", "🩺"),
        "patient_education": ("Patient Education", "🧑‍⚕️"),
        "insurance": ("Insurance / Benefits", "📋"),
    }
    for col, key in zip([c1, c2, c3], ["clinical_staff", "patient_education", "insurance"]):
        label, emoji = mapping[key]
        response = compare_results.get(key, {})
        risk = response.get("guardrails", {}).get("risk_level", "low")
        badge_color = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"
        grounded_label = "Grounded" if response.get("grounded") else "Ungrounded"
        grounded_class = "ok" if response.get("grounded") else "warn"
        with col:
            st.markdown(f"**{emoji} {label}**")
            st.markdown(
                f'<span class="badge {badge_color}">Risk: {html.escape(risk)}</span>'
                f'<span class="badge {grounded_class}" style="margin-left:.4rem">{grounded_label}</span>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f"<div class='answer-box' style='margin-top:.6rem;font-size:.92rem'>{html.escape(response.get('answer','No answer'))}</div>",
                unsafe_allow_html=True,
            )


def render_history_panel() -> None:
    history = st.session_state.get("chat_history", [])
    if not history:
        return
    st.markdown("---")
    st.markdown("### Conversation history")
    for item in reversed(history):
        st.markdown(
            f"<div style='margin-bottom:.8rem'>"
            f"<strong>Q:</strong> {html.escape(item.get('question',''))}<br>"
            f"<strong>A:</strong> {html.escape(item.get('answer',''))}"
            f"</div>",
            unsafe_allow_html=True,
        )
    if st.button("Clear history"):
        st.session_state["chat_history"] = []
        st.experimental_rerun()
