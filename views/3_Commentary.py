"""
Commentary page: my weekly write-up.

Each week's commentary is a Markdown file in the commentary/ folder, named by
the week-ending date (for example commentary/2026-12-11.md). The newest one
shows first; older weeks can be picked from the list at the bottom.
To publish a new week, add a new file there.
"""

from datetime import date
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Commentary | Market & Credit Pulse", layout="wide")

FOLDER = Path(__file__).resolve().parent.parent / "commentary"
SERIF = 'Georgia, "Times New Roman", serif'
INK = "#16191d"

st.markdown(
    f"""
    <style>
    .mast {{ border-top: 2px solid {INK}; border-bottom: 1px solid {INK}; padding: 7px 0; margin: 4px 0 22px 0;
             display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px 20px;
             font-size: 0.78rem; letter-spacing: 0.06em; text-transform: uppercase; color: {INK}; }}
    div.st-key-article {{ max-width: 720px; }}
    div.st-key-article h2 {{ font-family: {SERIF}; font-size: 1.45rem; font-weight: 700; color: {INK};
                             border-top: 1px solid {INK}; padding: 14px 0 2px 0; margin-top: 18px;
                             font-variant-numeric: lining-nums; }}
    div.st-key-article p {{ font-family: {SERIF}; font-size: 1.08rem; line-height: 1.7; color: {INK};
                            font-variant-numeric: lining-nums; }}
    div.st-key-article a {{ color: #1f4e79; text-decoration: underline; text-underline-offset: 3px; }}
    div.st-key-article em {{ color: #5b6573; font-size: 0.95rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)

issues = sorted(FOLDER.glob("*.md"), reverse=True) if FOLDER.exists() else []

st.title("Commentary")

if not issues:
    st.info("Coming soon: my weekly write-up on markets and credit.")
    st.stop()


def label(path: Path) -> str:
    d = date.fromisoformat(path.stem)
    return f"Week ending {d:%B} {d.day}, {d.year}"


choice = issues[0]
if len(issues) > 1:
    choice = st.selectbox("Past weeks", issues, format_func=label)

st.markdown(
    f'<div class="mast"><span>{label(choice)}</span><span>Weekly market and credit commentary</span></div>',
    unsafe_allow_html=True,
)
with st.container(key="article"):
    st.markdown(choice.read_text(encoding="utf-8"))
