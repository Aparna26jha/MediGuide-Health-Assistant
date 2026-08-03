"""
MediGuide — Clinical Knowledge & Patient Education Assistant
Streamlit frontend talking to the FastAPI Healthcare RAG backend.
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

EXAMPLE_PROMPTS = {
    "clinical_staff": [
        "What are first-line lifestyle measures for adult hypertension?",
        "Summarize antibiotic stewardship points for uncomplicated viral URI.",
        "Which diabetes patients may need agents with cardiorenal benefit?",
    ],
    "patient_education": [
        "Explain high blood pressure in simple words for a patient.",
        "What should someone with type 2 diabetes bring to a clinic visit?",
        "How can a patient prepare questions about insurance before an appointment?",
    ],
    "insurance": [
        "Does an annual wellness visit usually need prior authorization?",
        "Explain prior authorization for MRI in plain language for patient-service.",
        "What should staff say about emergency vs urgent care cost sharing?",
    ],
}


def theme_css(theme: str) -> str:
    dark = theme == "Dark"

    if dark:
        return """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');

:root {
  --bg0: #061018;
  --bg1: #0b1c28;
  --ink: #f2f8fb;
  --muted: #a9c0cd;
  --accent: #2ee6d6;
  --accent-2: #ffb347;
  --accent-deep: #149e92;
  --card: rgba(14, 36, 50, 0.92);
  --line: rgba(146, 210, 224, 0.18);
  --input-bg: #102433;
  --input-text: #f2f8fb;
  --sidebar-0: #041018;
  --sidebar-1: #0a2430;
  --badge-ok-bg: #123d3a;
  --badge-ok-fg: #8ff5ea;
  --badge-warn-bg: #4a3214;
  --badge-warn-fg: #ffd089;
  --badge-bad-bg: #4a1b1b;
  --badge-bad-fg: #ffb4b4;
  --disclaimer-bg: #3a2712;
  --disclaimer-fg: #ffd7a1;
  --disclaimer-line: rgba(255, 179, 71, 0.35);
  --shadow: 0 22px 50px rgba(0, 0, 0, 0.45);
  --metric-bg: linear-gradient(160deg, #123041 0%, #0d2836 100%);
  --app-bg:
    radial-gradient(1000px 520px at 8% -8%, rgba(46, 230, 214, 0.22) 0%, transparent 55%),
    radial-gradient(900px 480px at 100% 0%, rgba(255, 179, 71, 0.14) 0%, transparent 50%),
    linear-gradient(180deg, #061018 0%, #0b1c28 50%, #07141d 100%);
}

html, body, .stApp, [data-testid="stAppViewContainer"] {
  font-family: 'Outfit', sans-serif !important;
  color: var(--ink) !important;
  background: var(--app-bg) !important;
}

.stApp {
  background: var(--app-bg) !important;
}

[data-testid="stHeader"] {
  background: transparent !important;
}

[data-testid="stSidebar"] {
  background: linear-gradient(180deg, var(--sidebar-0), var(--sidebar-1)) !important;
  border-right: 1px solid var(--line) !important;
}

[data-testid="stSidebar"] * {
  color: #e8f7f4 !important;
}

[data-testid="stSidebar"] .stRadio label,
[data-testid="stSidebar"] .stCheckbox label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label {
  color: #d9eef3 !important;
}

/* Main content text — force high contrast */
.main .block-container,
.main .block-container p,
.main .block-container li,
.main .block-container label,
.main .block-container span,
.main .block-container div,
[data-testid="stMarkdownContainer"],
[data-testid="stMarkdownContainer"] p,
[data-testid="stWidgetLabel"] p {
  color: var(--ink) !important;
}

.main h1, .main h2, .main h3, .main h4 {
  color: var(--ink) !important;
}

/* Inputs */
.stTextArea textarea,
.stSelectbox [data-baseweb="select"] > div,
.stTextInput input {
  background: var(--input-bg) !important;
  color: var(--input-text) !important;
  -webkit-text-fill-color: var(--input-text) !important;
  caret-color: var(--input-text) !important;
  border: 1px solid var(--line) !important;
  border-radius: 14px !important;
}

.stTextArea textarea::placeholder {
  color: #7f9bab !important;
}

div[data-baseweb="select"] * {
  color: var(--input-text) !important;
  -webkit-text-fill-color: var(--input-text) !important;
}

/* Selectbox background */
[data-testid="stSelectbox"] [data-baseweb="select"] > div {
  background: var(--input-bg) !important;
}
[data-testid="stSelectbox"] span,
[data-testid="stSelectbox"] [data-baseweb="select"] span,
[data-testid="stSelectbox"] [data-baseweb="select"] div {
  -webkit-text-fill-color: var(--input-text) !important;
  color: var(--input-text) !important;
  background: transparent !important;
}

.hero {
  padding: 1.1rem 0 0.35rem 0;
  animation: rise 0.7s ease both;
}

.brand {
  font-family: 'Fraunces', serif;
  font-size: clamp(2.5rem, 4.2vw, 3.7rem);
  font-weight: 700;
  letter-spacing: -0.03em;
  color: #ffffff !important;
  margin: 0;
  line-height: 1.05;
}

.brand span {
  background: linear-gradient(90deg, #2ee6d6, #ffb347);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.tagline {
  margin-top: 0.6rem;
  max-width: 48rem;
  font-size: 1.08rem;
  color: var(--muted) !important;
  line-height: 1.55;
}

.panel {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 22px;
  padding: 1.2rem 1.3rem;
  box-shadow: var(--shadow);
  animation: rise 0.8s ease both;
}

.panel h3 {
  font-family: 'Fraunces', serif;
  margin: 0 0 0.55rem 0;
  font-size: 1.3rem;
  color: #ffffff !important;
}

.metric-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.85rem;
  margin: 1rem 0 1.25rem;
}

.metric {
  background: var(--metric-bg);
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 0.95rem 1rem;
  animation: rise 0.9s ease both;
}

.metric .label {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: #9fc0cf !important;
  font-weight: 700;
}

.metric .value {
  font-family: 'Fraunces', serif;
  font-size: 1.5rem;
  font-weight: 700;
  color: #2ee6d6 !important;
  margin-top: 0.25rem;
}

.badge {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  border-radius: 999px;
  padding: 0.3rem 0.75rem;
  font-size: 0.78rem;
  font-weight: 700;
}

.badge.ok { background: var(--badge-ok-bg); color: var(--badge-ok-fg) !important; }
.badge.warn { background: var(--badge-warn-bg); color: var(--badge-warn-fg) !important; }
.badge.bad { background: var(--badge-bad-bg); color: var(--badge-bad-fg) !important; }

.source-card {
  border-left: 4px solid var(--accent);
  background: rgba(16, 42, 58, 0.95);
  border-radius: 14px;
  padding: 0.9rem 1rem;
  margin-bottom: 0.75rem;
  border: 1px solid var(--line);
  animation: rise 0.75s ease both;
  color: var(--ink) !important;
}

.source-card .meta {
  font-size: 0.78rem;
  color: #8eb4c4 !important;
  margin-bottom: 0.35rem;
  font-weight: 600;
}

.source-card strong {
  color: #ffffff !important;
}

.source-card .snippet {
  margin-top: 0.4rem;
  color: #cfe3ec !important;
  line-height: 1.5;
}

.answer-box {
  white-space: pre-wrap;
  line-height: 1.7;
  font-size: 1.05rem;
  color: #eef7fb !important;
  background: rgba(8, 28, 40, 0.65);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 1rem 1.1rem;
}

.disclaimer {
  margin-top: 0.95rem;
  padding: 0.9rem 1rem;
  border-radius: 14px;
  background: var(--disclaimer-bg);
  border: 1px solid var(--disclaimer-line);
  color: var(--disclaimer-fg) !important;
  font-size: 0.92rem;
  line-height: 1.5;
}

div.stButton > button {
  background: linear-gradient(135deg, #1fd6c5, #0f9f93) !important;
  color: #042229 !important;
  border: 0 !important;
  border-radius: 14px !important;
  padding: 0.7rem 1.15rem !important;
  font-weight: 800 !important;
  box-shadow: 0 12px 28px rgba(46, 230, 214, 0.28);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

[data-testid="stDownloadButton"] > button {
  background: linear-gradient(135deg, #1fd6c5, #0f9f93) !important;
  color: #042229 !important;
  border: 0 !important;
  border-radius: 14px !important;
  padding: 0.7rem 1.15rem !important;
  font-weight: 800 !important;
  box-shadow: 0 12px 28px rgba(46, 230, 214, 0.28);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

div.stButton > button:hover {
  transform: translateY(-1px);
  box-shadow: 0 16px 32px rgba(46, 230, 214, 0.38);
  color: #02151a !important;
}

div.stButton > button[kind="secondary"] {
  background: linear-gradient(135deg, #ffb347, #f08c2e) !important;
  color: #2a1600 !important;
}

[data-testid="stExpander"],
[data-testid="stExpander"] details,
[data-testid="stExpander"] details > div,
[data-testid="stExpander"] details > div > div,
[data-testid="stExpander"] details > div > div > div,
[data-testid="stExpanderDetails"],
[data-testid="stExpanderDetails"] > div,
[data-testid="stExpanderDetails"] > div > div {
  background: rgba(10, 26, 42, 0.97) !important;
  color: #e8f4f8 !important;
}

[data-testid="stExpander"] summary {
  background: rgba(14, 38, 56, 0.92) !important;
  color: #e8f4f8 !important;
}

[data-testid="stExpander"] * {
  color: #e8f4f8 !important;
}

[data-testid="stExpander"] code {
  background: rgba(6, 18, 30, 0.88) !important;
  color: #7fd4f0 !important;
  border-radius: 4px;
  padding: 0.1em 0.35em;
}

[data-testid="stInfoBlock"],
[data-testid="stInfoBlock"] > div {
  background: rgba(12, 30, 48, 0.92) !important;
  border: 1px solid rgba(46, 230, 214, 0.2) !important;
  border-radius: 10px;
}

[data-testid="stInfoBlock"] p,
[data-testid="stInfoBlock"] * {
  color: #c8eaf5 !important;
}

[data-testid="stInfoBlock"] p,
[data-testid="stInfoBlock"] * {
  color: #c8eaf5 !important;
}

.source-body {
  white-space: pre-wrap !important;
  word-break: break-word;
  line-height: 1.55;
  font-size: 0.95rem;
  font-family: 'Outfit', sans-serif !important;
  color: #e8f4f8 !important;
  background: rgba(8, 28, 40, 0.72) !important;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.85rem 0.95rem;
  margin: 0.35rem 0 0.45rem 0;
}

[data-testid="stText"],
[data-testid="stText"] pre,
[data-testid="stExpander"] [data-testid="stText"],
[data-testid="stExpander"] [data-testid="stText"] pre {
  color: #e8f4f8 !important;
}

.theme-chip {
  display: inline-block;
  margin-top: 0.35rem;
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
  background: rgba(46, 230, 214, 0.15);
  color: #8ff5ea !important;
  font-size: 0.75rem;
  font-weight: 700;
}

@keyframes rise {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 900px) {
  .metric-row { grid-template-columns: 1fr; }
}
"""

    # Light theme — same energy as dark mode, high contrast daylight look
    return """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');

:root {
  --ink: #042033;
  --muted: #3a5b6c;
  --accent: #0f9f93;
  --accent-2: #f97316;
  --card: rgba(255, 255, 255, 0.88);
  --line: rgba(4, 32, 51, 0.14);
  --input-bg: #ffffff;
  --input-text: #042033;
  --sidebar-0: #042933;
  --sidebar-1: #0a6b63;
  --badge-ok-bg: #ccfbf1;
  --badge-ok-fg: #115e59;
  --badge-warn-bg: #ffedd5;
  --badge-warn-fg: #9a3412;
  --badge-bad-bg: #fee2e2;
  --badge-bad-fg: #991b1b;
  --disclaimer-bg: linear-gradient(135deg, #fff7ed, #ffedd5);
  --disclaimer-fg: #7c2d12;
  --disclaimer-line: rgba(249, 115, 22, 0.35);
  --shadow: 0 20px 48px rgba(4, 41, 51, 0.12);
  --metric-bg: linear-gradient(145deg, #ffffff 0%, #e6fffa 55%, #fff7ed 100%);
  --app-bg:
    radial-gradient(980px 520px at 6% -12%, rgba(45, 212, 191, 0.55) 0%, transparent 58%),
    radial-gradient(860px 480px at 96% 0%, rgba(251, 146, 60, 0.38) 0%, transparent 52%),
    radial-gradient(700px 420px at 50% 110%, rgba(14, 165, 233, 0.18) 0%, transparent 55%),
    linear-gradient(180deg, #d9f7f2 0%, #eaf6f8 42%, #f4fbf9 100%);
}

html, body, .stApp, [data-testid="stAppViewContainer"] {
  font-family: 'Outfit', sans-serif !important;
  color: var(--ink) !important;
  background: var(--app-bg) !important;
}

.stApp {
  background: var(--app-bg) !important;
}

[data-testid="stHeader"] {
  background: transparent !important;
}

section.main > div {
  padding-top: 1rem;
}

[data-testid="stSidebar"] {
  background:
    radial-gradient(500px 280px at 20% 0%, rgba(45, 212, 191, 0.28), transparent 60%),
    linear-gradient(180deg, var(--sidebar-0), var(--sidebar-1)) !important;
  border-right: 1px solid rgba(255,255,255,0.1) !important;
}

[data-testid="stSidebar"] * {
  color: #f3fffc !important;
}

[data-testid="stSidebar"] .stRadio label,
[data-testid="stSidebar"] .stCheckbox label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label {
  color: #e8fbf7 !important;
}

.main .block-container,
.main .block-container p,
.main .block-container li,
.main .block-container label,
.main .block-container span,
.main .block-container div,
[data-testid="stMarkdownContainer"],
[data-testid="stMarkdownContainer"] p,
[data-testid="stWidgetLabel"] p {
  color: var(--ink) !important;
}

.main h1, .main h2, .main h3, .main h4 {
  color: var(--ink) !important;
}

.stTextArea textarea,
.stSelectbox [data-baseweb="select"] > div,
.stTextInput input {
  background: var(--input-bg) !important;
  color: var(--input-text) !important;
  -webkit-text-fill-color: var(--input-text) !important;
  caret-color: var(--input-text) !important;
  border: 1.5px solid rgba(15, 159, 147, 0.28) !important;
  border-radius: 16px !important;
  box-shadow: 0 8px 24px rgba(4, 41, 51, 0.06) !important;
}

.stTextArea textarea:focus {
  border-color: #0f9f93 !important;
  box-shadow: 0 0 0 3px rgba(15, 159, 147, 0.18) !important;
}

.stTextArea textarea::placeholder {
  color: #628191 !important;
}

div[data-baseweb="select"] * {
  color: var(--input-text) !important;
  -webkit-text-fill-color: var(--input-text) !important;
}

[data-testid="stSelectbox"] [data-baseweb="select"] > div {
  background: var(--input-bg) !important;
}
[data-testid="stSelectbox"] span,
[data-testid="stSelectbox"] [data-baseweb="select"] span,
[data-testid="stSelectbox"] [data-baseweb="select"] div {
  -webkit-text-fill-color: var(--input-text) !important;
  color: var(--input-text) !important;
  background: transparent !important;
}
  color: var(--input-text) !important;
}

.hero {
  padding: 1.15rem 0 0.4rem 0;
  animation: rise 0.7s ease both;
}

.brand {
  font-family: 'Fraunces', serif;
  font-size: clamp(2.55rem, 4.3vw, 3.8rem);
  font-weight: 700;
  letter-spacing: -0.03em;
  color: #042033 !important;
  margin: 0;
  line-height: 1.05;
  text-shadow: 0 1px 0 rgba(255,255,255,0.5);
}

.brand span {
  background: linear-gradient(100deg, #0f9f93 10%, #0284c7 48%, #f97316 92%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.tagline {
  margin-top: 0.65rem;
  max-width: 48rem;
  font-size: 1.08rem;
  color: var(--muted) !important;
  line-height: 1.55;
  font-weight: 500;
}

.panel {
  background: linear-gradient(180deg, rgba(255,255,255,0.95), rgba(255,255,255,0.82));
  border: 1px solid rgba(15, 159, 147, 0.18);
  border-radius: 24px;
  padding: 1.25rem 1.35rem;
  box-shadow: var(--shadow);
  animation: rise 0.8s ease both;
  backdrop-filter: blur(14px);
}

.panel h3 {
  font-family: 'Fraunces', serif;
  margin: 0 0 0.55rem 0;
  font-size: 1.32rem;
  color: #042033 !important;
}

.metric-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.9rem;
  margin: 1rem 0 1.3rem;
}

.metric {
  background: var(--metric-bg);
  border: 1px solid rgba(15, 159, 147, 0.2);
  border-radius: 20px;
  padding: 1rem 1.05rem;
  animation: rise 0.9s ease both;
  box-shadow: 0 12px 28px rgba(4, 41, 51, 0.07);
  position: relative;
  overflow: hidden;
}

.metric::before {
  content: "";
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 5px;
  background: linear-gradient(180deg, #0f9f93, #f97316);
}

.metric .label {
  font-size: 0.74rem;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: #4b7284 !important;
  font-weight: 800;
  padding-left: 0.35rem;
}

.metric .value {
  font-family: 'Fraunces', serif;
  font-size: 1.55rem;
  font-weight: 700;
  color: #0f766e !important;
  margin-top: 0.28rem;
  padding-left: 0.35rem;
}

.badge {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  border-radius: 999px;
  padding: 0.34rem 0.8rem;
  font-size: 0.78rem;
  font-weight: 800;
  border: 1px solid transparent;
}

.badge.ok {
  background: var(--badge-ok-bg);
  color: var(--badge-ok-fg) !important;
  border-color: rgba(15, 118, 110, 0.2);
}
.badge.warn {
  background: var(--badge-warn-bg);
  color: var(--badge-warn-fg) !important;
  border-color: rgba(154, 52, 18, 0.18);
}
.badge.bad {
  background: var(--badge-bad-bg);
  color: var(--badge-bad-fg) !important;
  border-color: rgba(153, 27, 27, 0.18);
}

.source-card {
  border-left: 5px solid #0f9f93;
  background: linear-gradient(110deg, #ffffff 0%, #edfffb 100%);
  border-radius: 16px;
  padding: 0.95rem 1.05rem;
  margin-bottom: 0.35rem;
  border: 1px solid rgba(15, 159, 147, 0.2);
  animation: rise 0.75s ease both;
  color: var(--ink) !important;
  box-shadow: 0 10px 24px rgba(4, 41, 51, 0.06);
}

.source-card .meta {
  font-size: 0.78rem;
  color: #0f766e !important;
  margin-bottom: 0.35rem;
  font-weight: 700;
}

.source-card strong {
  color: #042033 !important;
  font-size: 1.02rem;
}

.source-card .snippet {
  margin-top: 0.4rem;
  color: #234859 !important;
  line-height: 1.5;
}

.answer-box {
  white-space: pre-wrap;
  line-height: 1.7;
  font-size: 1.05rem;
  color: #042033 !important;
  background: linear-gradient(180deg, #ffffff, #f0fffc);
  border: 1px solid rgba(15, 159, 147, 0.22);
  border-left: 5px solid #0f9f93;
  border-radius: 16px;
  padding: 1.05rem 1.15rem;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.8);
}

.disclaimer {
  margin-top: 0.95rem;
  padding: 0.95rem 1.05rem;
  border-radius: 16px;
  background: var(--disclaimer-bg);
  border: 1px solid var(--disclaimer-line);
  color: var(--disclaimer-fg) !important;
  font-size: 0.92rem;
  line-height: 1.5;
  box-shadow: 0 8px 20px rgba(249, 115, 22, 0.08);
}

div.stButton > button {
  background: linear-gradient(135deg, #14b8a6, #0f766e 55%, #0e7490) !important;
  color: #ffffff !important;
  border: 0 !important;
  border-radius: 16px !important;
  padding: 0.72rem 1.15rem !important;
  font-weight: 800 !important;
  letter-spacing: 0.01em;
  box-shadow: 0 14px 30px rgba(15, 118, 110, 0.28);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

[data-testid="stDownloadButton"] > button {
  background: linear-gradient(135deg, #14b8a6, #0f766e 55%, #0e7490) !important;
  color: #ffffff !important;
  border: 0 !important;
  border-radius: 16px !important;
  padding: 0.72rem 1.15rem !important;
  font-weight: 800 !important;
  box-shadow: 0 14px 30px rgba(15, 118, 110, 0.28);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

div.stButton > button:hover {
  transform: translateY(-1px);
  box-shadow: 0 18px 34px rgba(15, 118, 110, 0.36);
  color: #ffffff !important;
}

/* Reindex / secondary-looking buttons in sidebar stay punchy */
[data-testid="stSidebar"] div.stButton > button {
  background: linear-gradient(135deg, #fb923c, #ea580c) !important;
  color: #fff7ed !important;
  box-shadow: 0 12px 26px rgba(234, 88, 12, 0.35);
}

[data-testid="stExpander"] {
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(15, 159, 147, 0.18);
  border-radius: 14px;
}

.source-body {
  white-space: pre-wrap !important;
  word-break: break-word;
  line-height: 1.55;
  font-size: 0.95rem;
  font-family: 'Outfit', sans-serif !important;
  color: #042033 !important;
  background: #ffffff !important;
  border: 1px solid rgba(15, 159, 147, 0.22);
  border-radius: 12px;
  padding: 0.85rem 0.95rem;
  margin: 0.35rem 0 0.45rem 0;
  box-shadow: 0 6px 16px rgba(4, 41, 51, 0.05);
}

[data-testid="stText"],
[data-testid="stText"] *,
[data-testid="stText"] pre,
[data-testid="stExpander"] [data-testid="stText"],
[data-testid="stExpander"] [data-testid="stText"] *,
[data-testid="stExpander"] [data-testid="stText"] pre,
[data-testid="stExpander"] p,
[data-testid="stExpander"] span,
[data-testid="stExpander"] div {
  color: #042033 !important;
}

.theme-chip {
  display: inline-block;
  margin-top: 0.35rem;
  padding: 0.28rem 0.7rem;
  border-radius: 999px;
  background: rgba(255,255,255,0.16);
  color: #ecfeff !important;
  font-size: 0.75rem;
  font-weight: 700;
  border: 1px solid rgba(255,255,255,0.22);
}

/* Make plain text snippets under sources readable in light mode */
.main pre, .main code, .stTextArea textarea {
  font-family: 'Outfit', sans-serif !important;
  color: #042033 !important;
}

@keyframes rise {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 900px) {
  .metric-row { grid-template-columns: 1fr; }
}
"""


def api_get(path: str) -> dict:
    with httpx.Client(timeout=60.0) as client:
        response = client.get(f"{API_URL}{path}")
        response.raise_for_status()
        return response.json()


def api_post(path: str, payload: dict) -> dict:
    with httpx.Client(timeout=120.0) as client:
        response = client.post(f"{API_URL}{path}", json=payload)
        response.raise_for_status()
        return response.json()


with st.sidebar:
    st.markdown("### MediGuide")
    st.caption("Approved-content healthcare RAG assistant")

    theme = st.radio(
        "Color theme",
        options=["Light", "Dark"],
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
        "Assistant mode",
        options=["clinical_staff", "patient_education", "insurance"],
        format_func=lambda m: {
            "clinical_staff": "Clinical Staff",
            "patient_education": "Patient Education",
            "insurance": "Insurance / Benefits",
        }[m],
    )
    if mode == "patient_education":
        st.caption(
            "**Patient Education mode** is for staff preparing explanations "
            "for patients (e.g. 'What should I tell a patient about hypertension?'). "
            "For a patient entering their own symptoms, use **🔍 Symptom Educator** instead."
        )
    summarize = st.checkbox("Also generate a short summary", value=True)
    compare_modes = st.checkbox("Compare all 3 modes side-by-side", value=False)
    st.markdown("---")
    st.markdown("**Safety posture**")
    st.write("No diagnosis • No prescribing • Emergency redirect • PII redaction • Source grounding")
    st.markdown("---")
    if st.button("Reindex knowledge base", use_container_width=True):
        try:
            result = api_post("/reindex", {})
            st.success(
                f"Indexed {result['documents_indexed']} docs / {result['chunks_indexed']} chunks"
            )
        except Exception as exc:
            st.error(f"Reindex failed: {exc}")

st.markdown(f"<style>{theme_css(theme)}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="hero">
      <h1 class="brand">Medi<span>Guide</span></h1>
      <p class="tagline">
        Search approved clinical guidelines, insurance policies, and patient education content —
        then generate simple, grounded explanations for staff and patient-service teams.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

health = None
try:
    health = api_get("/health")
except Exception:
    health = None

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
        f"Cannot reach the API at `{API_URL}`. Start the FastAPI backend first "
        "(see README), then refresh this page."
    )

left, right = st.columns([1.35, 1], gap="large")

with left:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("### Ask a grounded question")

    # ── Example picker (ABOVE the text area) ─────────────────────────────────
    examples = EXAMPLE_PROMPTS[mode]
    ex_pick = st.selectbox(
        "💡 Try an example",
        ["— or type your own question below —"] + examples,
    )
    default_q = "" if ex_pick.startswith("—") else ex_pick

    question = st.text_area(
        "Question",
        value=default_q,
        height=130,
        placeholder="e.g. What lifestyle changes help with high blood pressure?",
        label_visibility="collapsed",
    )
    ask = st.button("Generate grounded answer", type="primary", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

    if ask:
        if not question or len(question.strip()) < 3:
            st.error("Please enter a question.")
        elif compare_modes:
            # Compare all 3 modes side by side
            with st.spinner("Running all 3 modes — this takes a few seconds..."):
                compare_results = {}
                for m in ["clinical_staff", "patient_education", "insurance"]:
                    try:
                        compare_results[m] = api_post(
                            "/ask", {"question": question.strip(), "mode": m, "summarize": False}
                        )
                    except Exception as exc:
                        compare_results[m] = {"answer": f"Error: {exc}", "guardrails": {"risk_level": "low"}, "grounded": False, "sources": []}
                st.session_state["compare_results"] = compare_results
                st.session_state["compare_question"] = question.strip()
                st.session_state["last_response"] = None
        else:
            with st.spinner("Searching approved sources and drafting a safe answer..."):
                try:
                    data = api_post(
                        "/ask",
                        {"question": question.strip(), "mode": mode, "summarize": summarize},
                    )
                    st.session_state["last_response"] = data
                    st.session_state["compare_results"] = None
                    st.session_state["last_question"] = question.strip()
                    # Append to chat history
                    history = st.session_state.get("chat_history", [])
                    history.append({
                        "question": question.strip(),
                        "answer": data.get("answer", ""),
                        "mode": mode,
                        "risk": data.get("guardrails", {}).get("risk_level", "low"),
                    })
                    st.session_state["chat_history"] = history[-20:]  # keep last 20
                except httpx.HTTPStatusError as exc:
                    if exc.response is not None and exc.response.status_code == 503:
                        st.warning(
                            "Knowledge base is still indexing. Wait ~10–20 seconds, then try again."
                        )
                    else:
                        st.error(f"Request failed: {exc}")
                except Exception as exc:
                    st.error(f"Request failed: {exc}")

    data = st.session_state.get("last_response")
    if data:
        risk = data["guardrails"]["risk_level"]
        badge_class = "ok" if risk == "low" else "warn" if risk in {"medium"} else "bad"
        grounded = data.get("grounded", False)
        anf = data.get("answer_not_found", False)
        latency = data.get("response_time_ms")
        req_id = data.get("request_id") or ""
        st.markdown('<div class="panel" style="margin-top:1rem">', unsafe_allow_html=True)
        latency_badge = (
            f"<span class='badge ok'>{html.escape(str(round(latency)))} ms</span>"
            if latency is not None
            else ""
        )
        st.markdown(
            f"""
            <div style="display:flex;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.8rem">
              <span class="badge {badge_class}">Risk: {html.escape(str(risk))}</span>
              <span class="badge {'ok' if grounded else 'warn'}">{'Grounded' if grounded else 'Not grounded'}</span>
              <span class="badge {'warn' if anf else 'ok'}">{'Answer not found' if anf else 'Sources found'}</span>
              <span class="badge ok">Mode: {html.escape(str(data.get('mode')))}</span>
              {latency_badge}
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("### Answer")
        st.markdown(
            f"<div class='answer-box'>{html.escape(data['answer'])}</div>",
            unsafe_allow_html=True,
        )
        if data.get("summary"):
            st.markdown("### Quick summary")
            st.write(data["summary"])
        st.markdown(
            f"<div class='disclaimer'>{html.escape(data['guardrails']['disclaimer'])}</div>",
            unsafe_allow_html=True,
        )
        with st.expander("Guardrail checks"):
            for chk in data["guardrails"]["checks"]:
                st.markdown(f"✓ &nbsp; `{chk}`", unsafe_allow_html=True)

        if req_id:
            st.caption(f"Request ID: `{req_id}` · Prompt: `{data.get('prompt_version', '')}`")
            st.markdown("#### Was this answer helpful?")
            fb1, fb2, fb3 = st.columns([1, 1, 3])
            with fb1:
                if st.button("👍 Helpful", key=f"fb_up_{req_id}"):
                    try:
                        api_post(
                            "/feedback",
                            {
                                "request_id": req_id,
                                "rating": "up",
                                "comment": "",
                                "endpoint": "/ask",
                            },
                        )
                        st.success("Thanks — feedback recorded.")
                    except Exception as exc:
                        st.warning(f"Could not save feedback: {exc}")
            with fb2:
                if st.button("👎 Needs review", key=f"fb_down_{req_id}"):
                    try:
                        api_post(
                            "/feedback",
                            {
                                "request_id": req_id,
                                "rating": "down",
                                "comment": "needs_human_review",
                                "endpoint": "/ask",
                            },
                        )
                        st.success("Flagged for human review checklist.")
                    except Exception as exc:
                        st.warning(f"Could not save feedback: {exc}")
            with fb3:
                fb_note = st.text_input(
                    "Optional comment",
                    key=f"fb_note_{req_id}",
                    placeholder="Optional note for reviewers",
                )
                if st.button("Send comment", key=f"fb_send_{req_id}") and fb_note.strip():
                    try:
                        api_post(
                            "/feedback",
                            {
                                "request_id": req_id,
                                "rating": "down",
                                "comment": fb_note.strip(),
                                "endpoint": "/ask",
                            },
                        )
                        st.success("Comment saved.")
                    except Exception as exc:
                        st.warning(f"Could not save feedback: {exc}")

        # ── Download answer ───────────────────────────────────────────────────
        _mode_labels = {"clinical_staff": "Clinical Staff",
                        "patient_education": "Patient Education",
                        "insurance": "Insurance / Benefits"}
        _q = st.session_state.get("last_question", question)
        _lines = [
            "MediGuide — Grounded Answer (Azure OpenAI)",
            "=" * 45,
            f"Question: {_q}",
            f"Mode: {_mode_labels.get(str(data.get('mode','')), str(data.get('mode','')))}",
            f"Risk level: {risk}  |  Grounded: {grounded}  |  Answer-not-found: {anf}",
            f"Latency ms: {latency}  |  Request: {req_id}",
            "",
            "Answer",
            data["answer"],
        ]
        if data.get("summary"):
            _lines += ["", "Quick Summary", data["summary"]]
        _src_lines: list[str] = []
        for _i, _s in enumerate(data.get("sources", []), 1):
            _src_lines.append(
                f"[{_i}] {_s['title']} ({_s['category']}) — {_s.get('source_path','')} — score {_s['score']:.2f}"
            )
        if _src_lines:
            _lines += ["", "Sources used"] + _src_lines
        _lines += ["", "-" * 45, data["guardrails"]["disclaimer"]]
        _dl_text = "\n".join(_lines)
        st.download_button(
            "⬇️ Download answer (.txt)",
            _dl_text,
            file_name="mediguide_answer.txt",
            mime="text/plain",
            use_container_width=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

with right:
    st.markdown("### Retrieved sources")
    st.caption(
        "These are proof snippets from approved local documents in this project "
        "(folder `data/`). They are not internet links. When the answer says "
        "[Source 1], that maps to the first card below."
    )
    data = st.session_state.get("last_response")
    if not data or not data.get("sources"):
        # ── How it works ──────────────────────────────────────────────────────
        ink_c = "#e8f4f8" if theme == "Dark" else "#042033"
        muted_c = "#a9c0cd" if theme == "Dark" else "#3a5b6c"
        acc = "#2ee6d6" if theme == "Dark" else "#0f9f93"
        st.markdown(
            f"""
            <div style="margin-bottom:1.2rem">
              <h4 style="color:{ink_c};margin-bottom:.5rem">How it works</h4>
              <div style="display:flex;flex-direction:column;gap:.5rem">
                {"".join(
                    f'<div style="display:flex;gap:.7rem;align-items:flex-start">'
                    f'<span style="background:rgba(46,230,214,0.18);color:{acc};'
                    f'border-radius:50%;width:1.5rem;height:1.5rem;display:flex;'
                    f'align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0">{n}</span>'
                    f'<span style="color:{muted_c};font-size:.9rem;line-height:1.5">{txt}</span>'
                    f'</div>'
                    for n, txt in [
                        (1, "Pick an <strong>example</strong> or type your own question above"),
                        (2, "Select the <strong>audience mode</strong> — Clinical Staff, Patient Education, or Insurance"),
                        (3, "Click <strong>Generate grounded answer</strong>"),
                        (4, "MediGuide searches <strong>51 approved documents</strong> and cites every source"),
                        (5, "Safety guardrails block emergencies, diagnosis requests, and ungrounded claims"),
                    ]
                )}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='color:{muted_c};font-size:.82rem;margin-top:.3rem'>"
            "📁 <strong>Knowledge covered:</strong> clinical guidelines · insurance policies · patient education</p>",
            unsafe_allow_html=True,
        )
        st.write(
            "Sources from the approved knowledge base will appear here after you ask a question."
        )
    else:
        for i, src in enumerate(data["sources"], start=1):
            path = src.get("source_path") or "local knowledge base"
            preview = src.get("snippet") or ""
            full = src.get("full_text") or preview

            # Use native Streamlit widgets (not raw HTML) so markdown characters
            # like '#' inside document text cannot break the layout.
            st.markdown(
                f"<div class='source-card'>"
                f"<div class='meta'>[Source {i}] · {html.escape(str(src['category']))} "
                f"· relevance {src['score']:.2f}</div>"
                f"<strong>{html.escape(str(src['title']))}</strong>"
                f"</div>",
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

# ── Compare-mode display (full width, below the two columns) ─────────────────
compare_results = st.session_state.get("compare_results")
if compare_results:
    st.markdown("---")
    q = st.session_state.get("compare_question", "")
    st.markdown(f"### Comparing all 3 modes for: *{html.escape(q)}*")
    c1, c2, c3 = st.columns(3)
    mode_meta = {
        "clinical_staff": ("Clinical Staff", "🩺"),
        "patient_education": ("Patient Education", "🧑‍⚕️"),
        "insurance": ("Insurance / Benefits", "📋"),
    }
    for col, m_key in zip([c1, c2, c3], ["clinical_staff", "patient_education", "insurance"]):
        label, icon = mode_meta[m_key]
        d = compare_results.get(m_key, {})
        risk = d.get("guardrails", {}).get("risk_level", "low")
        badge_c = "ok" if risk == "low" else "warn" if risk == "medium" else "bad"
        with col:
            st.markdown(f"**{icon} {label}**")
            st.markdown(
                f'<span class="badge {badge_c}">Risk: {risk}</span>'
                f'<span class="badge {"ok" if d.get("grounded") else "warn"}" style="margin-left:.4rem">'
                f'{"Grounded" if d.get("grounded") else "Ungrounded"}</span>',
                unsafe_allow_html=True,
            )
            answer_text = d.get("answer", "No answer")
            st.markdown(
                f"<div class='answer-box' style='margin-top:.6rem;font-size:.92rem'>{html.escape(answer_text)}</div>",
                unsafe_allow_html=True,
            )

# ── Chat history (full width, below everything) ───────────────────────────────
history = st.session_state.get("chat_history", [])
dark = theme == "Dark"
if history:
    st.markdown("---")
    st.markdown("### Conversation history")
    bubble_user_bg = "rgba(46,230,214,0.18)" if dark else "rgba(15,159,147,0.14)"
    bubble_user_fg = "#c8f7f3" if dark else "#042033"
    bubble_ans_bg = "rgba(14,36,50,0.9)" if dark else "rgba(255,255,255,0.9)"
    bubble_ans_border = "rgba(146,210,224,0.2)" if dark else "rgba(15,159,147,0.18)"
    bubble_ans_fg = "#e8f7fb" if dark else "#042033"
    for item in reversed(history):
        mode_l = {"clinical_staff": "Clinical Staff", "patient_education": "Patient Education",
                  "insurance": "Insurance / Benefits"}.get(item.get("mode", ""), item.get("mode", ""))
        r = item.get("risk", "low")
        badge_c = "ok" if r == "low" else "warn" if r == "medium" else "bad"
        st.markdown(
            f'<div style="display:flex;justify-content:flex-end;margin-bottom:.3rem">'
            f'<div style="background:{bubble_user_bg};border-radius:16px 16px 4px 16px;'
            f'padding:.55rem .9rem;max-width:75%;color:{bubble_user_fg};font-size:.95rem;font-weight:600">'
            f'{html.escape(item["question"])}'
            f'</div></div>',
            unsafe_allow_html=True,
        )
        preview = item["answer"][:320] + ("…" if len(item["answer"]) > 320 else "")
        st.markdown(
            f'<div style="display:flex;align-items:flex-start;gap:.5rem;margin-bottom:.9rem">'
            f'<div style="background:{bubble_ans_bg};border:1px solid {bubble_ans_border};'
            f'border-radius:16px 16px 16px 4px;padding:.55rem .9rem;max-width:75%;'
            f'color:{bubble_ans_fg};font-size:.9rem;line-height:1.5">'
            f'{html.escape(preview)}'
            f'</div>'
            f'<div style="display:flex;flex-direction:column;gap:.2rem;min-width:fit-content">'
            f'<span class="badge {badge_c}" style="font-size:.7rem">{r}</span>'
            f'<span style="font-size:.7rem;color:#7ea0b4">{mode_l}</span>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
    if st.button("Clear history", use_container_width=False):
        st.session_state["chat_history"] = []
        st.rerun()