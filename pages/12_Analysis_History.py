import pandas as pd
import streamlit as st

from core.database import fetch_history, init_db
from core.theme import apply_theme

apply_theme()
init_db()
st.title("Analysis History")
rows = fetch_history()
if not rows:
    st.info("No analyses recorded yet. Each completed analysis stage will be logged here.")
else:
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
