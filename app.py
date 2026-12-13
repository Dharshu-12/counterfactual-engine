"""Landing page and entry point.  Run with:  streamlit run app.py"""
import platform

import streamlit as st

from core.config import APP_NAME, APP_TAGLINE, DB_PATH, get_gemini_key
from core.database import fetch_history, init_db
from core.state import get_clean, get_name
from core.theme import apply_theme, card

st.set_page_config(page_title=APP_NAME, page_icon="🧭", layout="wide")
apply_theme()
init_db()

st.markdown(
    f'<div class="cie-hero"><h1>🧭 {APP_NAME}</h1><p>{APP_TAGLINE}</p></div>',
    unsafe_allow_html=True,
)

st.subheader("The investigation, in seven questions")
questions = [
    ("1. What happened?", "KPIs and failure detection show how the business changed.", "Phases 3-4"),
    ("2. When did it begin?", "Failure timeline pinpoints when the break started.", "Phase 5"),
    ("3. What contributed?", "A causal graph lists candidate hidden causes.", "Phase 6"),
    ("4. What is credible?", "Effect estimates with an evidence score, not just correlations.", "Phase 7"),
    ("5. What if we had acted differently?", "Counterfactual Decision Laboratory.", "Phase 8"),
    ("6. What can we afford?", "Recovery optimisation under a budget.", "Phase 9"),
    ("7. Did it work?", "Outcome monitoring compares actual vs predicted recovery.", "Phase 11"),
]
cols = st.columns(3)
for i, (t, b, ph) in enumerate(questions):
    with cols[i % 3]:
        card(t, b, ph)
        st.write("")

st.divider()
st.subheader("System status")
history = fetch_history(1)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Python", platform.python_version())
c2.metric("Database", "Ready" if DB_PATH.exists() else "Missing")
c3.metric("Gemini key", "Found" if get_gemini_key() else "Not set")
c4.metric("Active dataset", get_name() or "None")
st.caption(
    "Gemini is optional until Phase 10. "
    + ("Cleaned data is ready for analysis. " if get_clean() is not None else "Open Data Explorer to load and clean a dataset. ")
    + "Current build: **Phase 2 - dataset upload and preprocessing**."
)
