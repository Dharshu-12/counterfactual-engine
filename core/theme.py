"""Midnight Intelligence styling and small UI helpers shared by every page."""
import streamlit as st

from core.config import COLORS as C

_CSS = f"""
<style>
.block-container {{ padding-top: 2rem; max-width: 1200px; }}
h1, h2, h3 {{ letter-spacing: -0.01em; }}
.cie-card {{
    background: {C['card']}; border: 1px solid {C['border']};
    border-radius: 12px; padding: 1.1rem 1.25rem; height: 100%;
}}
.cie-card h4 {{ margin: 0 0 .35rem 0; color: {C['teal']}; font-size: 1rem; }}
.cie-card p {{ margin: 0; color: {C['muted']}; font-size: .9rem; line-height: 1.45; }}
.cie-chip {{
    display: inline-block; padding: .1rem .55rem; border-radius: 999px;
    border: 1px solid {C['gold']}; color: {C['gold']}; font-size: .75rem;
}}
.cie-hero {{
    background: linear-gradient(135deg, {C['card']} 0%, {C['bg']} 100%);
    border: 1px solid {C['border']}; border-left: 4px solid {C['teal']};
    border-radius: 14px; padding: 1.6rem 1.8rem; margin-bottom: 1.2rem;
}}
.cie-hero h1 {{ margin: 0 0 .3rem 0; }}
.cie-hero p {{ margin: 0; color: {C['muted']}; }}
</style>
"""


def apply_theme() -> None:
    """Call once at the top of every page."""
    st.markdown(_CSS, unsafe_allow_html=True)


def card(title: str, body: str, chip: str | None = None) -> None:
    chip_html = f'<span class="cie-chip">{chip}</span>' if chip else ""
    st.markdown(
        f'<div class="cie-card"><h4>{title}</h4><p>{body}</p><div style="margin-top:.6rem">{chip_html}</div></div>',
        unsafe_allow_html=True,
    )


def coming_soon(title: str, phase: int, what: str) -> None:
    """Honest placeholder: states plainly that the module is not built yet."""
    apply_theme()
    st.title(title)
    st.info(f"Not built yet. This page is implemented in **Phase {phase}**.")
    st.markdown(f"**What it will do:** {what}")
