"""
MediGuide — Clinical Knowledge & Patient Education Assistant
Streamlit frontend talking to the FastAPI Healthcare RAG backend.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import streamlit as st
from dotenv import load_dotenv

# Ensure frontend packages are importable from the Streamlit page.
WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_ROOT = WORKSPACE_ROOT / "frontend"
sys.path.insert(0, str(FRONTEND_ROOT))
load_dotenv(WORKSPACE_ROOT / ".env")

from lib.api import ApiClient
from lib.logging_config import configure_logging
from lib.schemas import ApiResponse
from lib.ui import (
    load_theme_css,
    render_answer_panel,
    render_compare_panel,
    render_history_panel,
    render_question_panel,
    render_sidebar,
    render_sources_panel,
)

configure_logging()
logger = logging.getLogger(__name__)

API_URL = st.secrets.get("FRONTEND_API_URL") if "FRONTEND_API_URL" in st.secrets else "http://localhost:8000"


def _make_client() -> ApiClient:
    return ApiClient(API_URL)


def _safe_parse_response(data: Any) -> Optional[ApiResponse]:
    try:
        return ApiResponse.parse_obj(data)
    except Exception:
        logger.exception("Invalid API response payload")
        return None


def render_main(client: ApiClient, mode: str, theme: str) -> None:
    st.set_page_config(page_title="MediGuide", layout="wide")
    st.title("MediGuide — Clinical Knowledge Assistant")
    st.write("Ask a grounded question and receive sourced answers from the local knowledge base.")

    question = render_question_panel(mode)
    if st.button("Generate answer"):
        if not question:
            st.error("Please enter a question")
            return

        payload = {
            "question": question.strip(),
            "mode": mode,
            "summarize": st.session_state.get("summarize", True),
        }

        with st.spinner("Contacting backend..."):
            try:
                raw = client.post("/ask", payload)
                parsed = _safe_parse_response(raw)
                if parsed is None:
                    st.error("Unexpected response from backend")
                    return

                response = parsed.dict()
                st.session_state.setdefault("chat_history", []).append(
                    {"question": question, "answer": parsed.answer}
                )

                render_answer_panel(response)
                render_sources_panel(response, theme)

                if st.session_state.get("compare_modes", False):
                    compare_results: Dict[str, Any] = {}
                    for compare_mode in ["clinical_staff", "patient_education", "insurance"]:
                        compare_payload = {**payload, "mode": compare_mode}
                        compare_raw = client.post("/ask", compare_payload)
                        compare_parsed = _safe_parse_response(compare_raw)
                        compare_results[compare_mode] = compare_parsed.dict() if compare_parsed else {}
                    render_compare_panel(compare_results)

                render_history_panel()
            except Exception as e:
                logger.exception("Ask failed")
                st.error(f"Request failed: {e}")


def main() -> None:
    st.set_page_config(page_title="MediGuide", layout="wide")
    client = _make_client()
    try:
        meta = render_sidebar()
        load_theme_css(meta["theme"])
        render_main(client, meta["mode"], meta["theme"])
    finally:
        try:
            client.close()
        except Exception:
            logger.exception("Error closing client")


if __name__ == "__main__":
    main()
