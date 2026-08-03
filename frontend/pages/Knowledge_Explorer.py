"""
MediGuide — Knowledge Explorer
Browse, search, and read all 51 documents in the approved knowledge base.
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

CAT_ICON = {
    "clinical_guidelines": "🩺",
    "insurance_policies": "📋",
    "patient_education": "🧑‍⚕️",
}
CAT_BADGE_DARK = {
    "clinical_guidelines": ("rgba(46,230,214,0.18)", "#7ffff4"),
    "insurance_policies":  ("rgba(255,179,71,0.18)",  "#ffd089"),
    "patient_education":   ("rgba(139,92,246,0.22)",  "#c4b5fd"),
}
CAT_BADGE_LIGHT = {
    "clinical_guidelines": ("#ccfbf1", "#115e59"),
    "insurance_policies":  ("#ffedd5", "#9a3412"),
    "patient_education":   ("#ede9fe", "#5b21b6"),
}


def badge_colors(cat: str) -> tuple[str, str]:
    return (CAT_BADGE_DARK if dark else CAT_BADGE_LIGHT).get(
        cat, ("rgba(100,100,100,0.2)", "#aaa") if dark else ("#f0f4f8", "#555")
    )


def safe_html(text: str, maxlen: int = 240) -> str:
    """Escape for HTML rendering AND prevent # from becoming Markdown headings."""
    truncated = text[:maxlen]
    escaped = html.escape(truncated)
    # Replace # with HTML entity so Streamlit's markdown parser won't turn
    # '# Heading' or '## Section' into giant <h1>/<h2> elements
    escaped = escaped.replace("#", "&#35;")
    suffix = "…" if len(text) > maxlen else ""
    return escaped + suffix


PAGE_CSS = f"""
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');
{"" if dark else ""}
:root{{
  --ink:{"#f2f8fb" if dark else "#042033"};
  --muted:{"#a9c0cd" if dark else "#3a5b6c"};
  --accent:{"#2ee6d6" if dark else "#0f9f93"};
  --card:{"rgba(14,36,50,0.92)" if dark else "rgba(255,255,255,0.9)"};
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
{"[data-testid='stSidebar']{background:linear-gradient(180deg,#041018,#0a2430) !important;border-right:1px solid var(--line) !important;}" if dark else "[data-testid='stSidebar']{background:radial-gradient(500px 280px at 20% 0%,rgba(45,212,191,0.28),transparent 60%),linear-gradient(180deg,#042933,#0a6b63) !important;border-right:1px solid rgba(255,255,255,0.1) !important;}"}
[data-testid="stSidebar"] *{{color:{"#e8f7f4" if dark else "#f3fffc"} !important;}}
.main .block-container,.main .block-container p,.main .block-container li,.main .block-container label,
.main .block-container span,.main .block-container div,
[data-testid="stMarkdownContainer"],[data-testid="stMarkdownContainer"] p{{color:var(--ink) !important;}}
.main h1,.main h2,.main h3,.main h4{{color:var(--ink) !important;}}
.stTextInput input,
[data-testid="stTextInput"] input{{
  background:{"#0e2436" if dark else "#ffffff"} !important;
  color:{"#f0f8fc" if dark else "#042033"} !important;
  -webkit-text-fill-color:{"#f0f8fc" if dark else "#042033"} !important;
  caret-color:{"#f0f8fc" if dark else "#042033"} !important;
  border:{"1px solid rgba(146,210,224,0.28)" if dark else "1.5px solid rgba(15,159,147,.28)"} !important;
  border-radius:14px !important;}}

/* ── Expander dark background fix (all levels) ── */
[data-testid="stExpander"],
[data-testid="stExpander"] details,
[data-testid="stExpander"] details>div,
[data-testid="stExpander"] details>div>div,
[data-testid="stExpander"] details>div>div>div,
[data-testid="stExpanderDetails"],
[data-testid="stExpanderDetails"]>div,
[data-testid="stExpanderDetails"]>div>div{{
  background:{"rgba(10,26,42,0.97)" if dark else "rgba(255,255,255,0.96)"} !important;
  color:{"#e8f4f8" if dark else "#042033"} !important;
}}
[data-testid="stExpander"] summary{{
  background:{"rgba(14,38,56,0.92)" if dark else "rgba(255,255,255,0.92)"} !important;
  color:{"#e8f4f8" if dark else "#042033"} !important;
}}
[data-testid="stExpander"] *{{color:{"#e8f4f8" if dark else "#042033"} !important;}}
[data-testid="stExpander"] code{{
  background:{"rgba(6,18,30,0.88)" if dark else "#e6fff9"} !important;
  color:{"#7fd4f0" if dark else "#0f766e"} !important;
  border-radius:4px;padding:.1em .35em;
}}

/* ── Doc cards ── */
.doc-card{{
  background:{"rgba(14,36,50,0.85)" if dark else "rgba(255,255,255,0.88)"};
  border:{"1px solid var(--line)" if dark else "1px solid rgba(15,159,147,.18)"};
  border-radius:18px;padding:1rem 1.1rem;margin-bottom:.7rem;
  animation:rise .7s ease both;
  {"box-shadow:0 12px 28px rgba(0,0,0,.35);" if dark else "box-shadow:0 10px 24px rgba(4,41,51,.07);"}
  transition:box-shadow .18s,border-color .18s;
}}
.doc-card:hover{{
  {"box-shadow:0 18px 38px rgba(0,0,0,.5);border-color:rgba(46,230,214,.35);" if dark else "box-shadow:0 18px 38px rgba(4,41,51,.13);border-color:rgba(15,159,147,.4);"}
}}
.doc-cat-badge{{display:inline-flex;align-items:center;gap:.3rem;border-radius:999px;padding:.22rem .7rem;font-size:.74rem;font-weight:800;margin-bottom:.45rem;}}
/* IMPORTANT: hard-cap all heading sizes inside cards to prevent # snippets becoming giant headings */
.doc-card h1,.doc-card h2,.doc-card h3,.doc-card h4,.doc-card h5,.doc-card h6{{
  font-size:.9rem !important;font-weight:600 !important;margin:.2rem 0 !important;color:var(--ink) !important;
}}
.doc-title{{font-family:'Fraunces',serif;font-size:1.05rem !important;font-weight:700;
  color:{"#ffffff" if dark else "#042033"} !important;line-height:1.3;margin-bottom:.35rem;}}
.doc-snippet{{
  font-size:.85rem !important;
  color:{"#a9c0cd" if dark else "#3a5b6c"} !important;
  line-height:1.5;white-space:pre-wrap;word-break:break-word;
  margin:.1rem 0 .35rem;
  /* Prevent any child element from inheriting large heading sizes */
  font-family:'Outfit',sans-serif !important;
}}
.doc-snippet h1,.doc-snippet h2,.doc-snippet h3,.doc-snippet h4{{font-size:.85rem !important;display:inline;}}
.doc-footer{{font-size:.73rem;color:{"#5a7a8a" if dark else "#6a8a9a"} !important;margin-top:.35rem;}}
.doc-full{{white-space:pre-wrap;line-height:1.6;font-size:.88rem;
  color:{"#cfe3ec" if dark else "#234859"} !important;
  background:{"rgba(8,28,40,0.72)" if dark else "#f7fffd"} !important;
  border:{"1px solid rgba(146,210,224,0.18)" if dark else "1px solid rgba(15,159,147,.18)"};
  border-radius:12px;padding:.85rem .95rem;margin:.3rem 0;
}}
div.stButton>button{{
  background:{"linear-gradient(135deg,#1fd6c5,#0f9f93)" if dark else "linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490)"} !important;
  color:{"#042229" if dark else "#fff"} !important;border:0 !important;border-radius:999px !important;
  padding:.45rem .9rem !important;font-weight:700 !important;font-size:.85rem !important;
}}
[data-testid="stDownloadButton"]>button{{
  background:{"linear-gradient(135deg,#1fd6c5,#0f9f93)" if dark else "linear-gradient(135deg,#14b8a6,#0f766e 55%,#0e7490)"} !important;
  color:{"#042229" if dark else "#fff"} !important;border:0 !important;border-radius:14px !important;
  padding:.65rem 1.1rem !important;font-weight:800 !important;
}}
/* Unselected (secondary) filter buttons — must NOT be white in dark mode */
[data-testid="baseButton-secondary"]{{
  background:{"rgba(14,36,50,0.75)" if dark else "rgba(255,255,255,0.75)"} !important;
  color:{"#e8f4f8" if dark else "#042033"} !important;
  border:{"1px solid rgba(146,210,224,0.28)" if dark else "1px solid rgba(15,159,147,0.28)"} !important;
  border-radius:999px !important;
  padding:.45rem .9rem !important;font-weight:600 !important;font-size:.85rem !important;
}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px);}}to{{opacity:1;transform:translateY(0);}}}}
"""

st.markdown(f"<style>{PAGE_CSS}</style>", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### MediGuide")
    st.caption("Knowledge Explorer")
    new_theme = st.radio("Color theme", ["Light", "Dark"],
                         index=1 if dark else 0, horizontal=True)
    if new_theme != theme:
        st.session_state["theme"] = new_theme
        st.rerun()
    st.markdown("---")
    with st.expander("About this page"):
        st.write(
            "Browse every document in the MediGuide knowledge base. "
            "All 51 files are stored locally — no internet retrieval. "
            "Click a category pill to filter, or search by title / content."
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
        📚 Knowledge <span style="background:{grad};display:inline;-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text">Explorer</span>
      </h1>
      <p style="margin-top:.5rem;font-size:1rem;line-height:1.5;color:{muted}">
        Browse all 51 approved documents — clinical guidelines, insurance policies,
        and patient education materials.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Load documents ────────────────────────────────────────────────────────────
@st.cache_data(ttl=120)
def load_docs():
    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(f"{API_URL}/documents")
            if resp.status_code == 503:
                return None, "Knowledge base still indexing. Refresh in a few seconds."
            resp.raise_for_status()
            return resp.json(), None
    except Exception as exc:
        return None, str(exc)


data, err = load_docs()

if err:
    st.warning(f"Could not load documents: {err}")
    if st.button("Retry"):
        st.cache_data.clear()
        st.rerun()
    st.stop()

docs = data.get("documents", [])
by_cat: dict[str, int] = data.get("by_category", {})
total = data.get("total", len(docs))

# ── Category filter (st.button columns — reliable in any theme) ───────────────
pill_icon_map = {
    "Clinical Guidelines":  "🩺",
    "Insurance Policies":   "📋",
    "Patient Education":    "🧑‍⚕️",
}

# Ordered list: (category_label or None-for-all, display_label)
_cat_options: list[tuple[str | None, str]] = [(None, f"🌐  All  ({total})")] + [
    (cat, f"{pill_icon_map.get(cat, '📄')}  {cat}  ({cnt})")
    for cat, cnt in sorted(by_cat.items())
]

if "ke_cat" not in st.session_state:
    st.session_state["ke_cat"] = None  # None = show all

_pcols = st.columns(len(_cat_options), gap="small")
for _col, (_ckey, _clabel) in zip(_pcols, _cat_options):
    _is_active = st.session_state.get("ke_cat") == _ckey
    _display_label = f"✓  {_clabel}" if _is_active else _clabel
    with _col:
        if st.button(
            _display_label,
            key=f"ke_pill_{_ckey or 'all'}",
            type="primary" if _is_active else "secondary",
            use_container_width=True,
        ):
            st.session_state["ke_cat"] = _ckey
            st.rerun()

cat_filter: str | None = st.session_state.get("ke_cat")

# ── Search bar ────────────────────────────────────────────────────────────────
search = st.text_input(
    "Search",
    placeholder="Search by document title or content…",
    label_visibility="collapsed",
)

# ── Apply filters ─────────────────────────────────────────────────────────────
filtered = docs
if cat_filter:
    filtered = [d for d in filtered if d.get("category_label") == cat_filter]
if search.strip():
    q = search.strip().lower()
    filtered = [d for d in filtered if
                q in d.get("title", "").lower() or q in d.get("snippet", "").lower()]

st.caption(f"Showing **{len(filtered)}** of **{total}** documents")
if not filtered:
    st.info("No documents match. Try a different search or click 🌐 All to reset.")

# ── Document grid ─────────────────────────────────────────────────────────────
col_a, col_b = st.columns(2, gap="medium")

for idx, doc in enumerate(filtered):
    cat_key    = doc.get("category", "unknown")
    cat_label  = doc.get("category_label", "Unknown")
    icon       = CAT_ICON.get(cat_key, "📄")
    bg, fg     = badge_colors(cat_key)
    title      = doc.get("title", "Untitled")
    snippet    = doc.get("snippet", "")
    path       = doc.get("source_path", "")
    chunks     = doc.get("chunk_count", 1)
    full_text  = doc.get("full_text", snippet)

    target_col = col_a if idx % 2 == 0 else col_b
    with target_col:
        st.markdown(
            f'<div class="doc-card">'
            f'  <span class="doc-cat-badge" style="background:{bg};color:{fg}">'
            f'    {icon} {html.escape(cat_label)}'
            f'  </span>'
            f'  <div class="doc-title">{html.escape(title)}</div>'
            # safe_html escapes # → &#35; so "## Section" is never parsed as h2
            f'  <div class="doc-snippet">{safe_html(snippet, 200)}</div>'
            f'  <div class="doc-footer">📁 {html.escape(path)} &nbsp;·&nbsp; '
            f'  {chunks} chunk{"s" if chunks != 1 else ""}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        with st.expander("Read full document"):
            st.markdown(
                f"**Category:** {cat_label} &nbsp;·&nbsp; **File:** `{path}`"
            )
            # Use a pre block with explicit styling — safest against markdown parsing
            st.markdown(
                f'<pre class="doc-full">{html.escape(full_text)}</pre>',
                unsafe_allow_html=True,
            )
