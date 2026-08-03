"""
MediGuide — Navigation router.
Home is first for product orientation; all six feature pages remain unchanged.
"""

import streamlit as st
import streamlit.components.v1 as components

# Must be the first Streamlit command in the entrypoint.
st.set_page_config(
    page_title="MediGuide",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Soft recovery for Render cold-starts: Streamlit JS chunks can 404 while the
# free instance is waking/restarting. One auto-reload clears stale browser state.
components.html(
    """
    <script>
    (function () {
      var key = "mediguide_chunk_reload";
      function maybeReload(msg) {
        msg = String(msg || "");
        if (msg.indexOf("Failed to fetch dynamically imported module") === -1) return;
        var n = Number(sessionStorage.getItem(key) || "0");
        if (n >= 2) return;
        sessionStorage.setItem(key, String(n + 1));
        try { window.top.location.reload(); } catch (e) { location.reload(); }
      }
      window.addEventListener("unhandledrejection", function (event) {
        var reason = event && event.reason;
        maybeReload(reason && reason.message ? reason.message : reason);
      });
      window.addEventListener("error", function (event) {
        maybeReload(event && event.message);
      }, true);
    })();
    </script>
    """,
    height=0,
    width=0,
)

pages = [
    st.Page("pages/Home.py", title="Home", icon="🏠", default=True),
    st.Page("pages/main_assistant.py", title="MediGuide Assistant", icon="🩺"),
    st.Page("pages/Prescription_Analyzer.py", title="Prescription Analyzer", icon="💊"),
    st.Page("pages/Speech_to_Text.py", title="Voice Assistant", icon="🎤"),
    st.Page("pages/Appointment_Prep.py", title="Appointment Prep", icon="📋"),
    st.Page("pages/Symptom_Educator.py", title="Symptom Educator", icon="🔍"),
    st.Page("pages/Knowledge_Explorer.py", title="Knowledge Explorer", icon="📚"),
]

pg = st.navigation(pages)
pg.run()
