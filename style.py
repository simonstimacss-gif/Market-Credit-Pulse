"""
Shared look and feel for the site's pages: colors, card and table styles,
section headings, and phone layout rules. Call `apply_style()` once near the
top of a page.
"""

import streamlit as st

NAVY = "#1f4e79"
GREEN = "#2e7d32"
RED = "#c62828"
AMBER = "#b7791f"
GRID = "#e6e9ef"
MUTED = "#5b6573"
FONT = "Source Sans Pro, Segoe UI, Helvetica, Arial, sans-serif"

# Plotly settings for every chart: no floating toolbar, and no drag-to-zoom,
# so swiping on a phone scrolls the page instead of the chart.
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False, "responsive": True}

# Layout settings most charts share.
CHART_LAYOUT = dict(
    plot_bgcolor="white",
    paper_bgcolor="white",
    font=dict(family=FONT, size=12, color="#2b2f36"),
    margin=dict(l=0, r=8, t=4, b=4),
    dragmode=False,
)

_CSS = f"""
<style>
/* Hide Streamlit's own buttons in the top-right corner (Fork, GitHub, the
   three-dot menu) so only the site's navigation shows. The nav bar lives in
   the same toolbar, so only the action buttons and menu are hidden. */
div[data-testid="stToolbarActions"],
span[data-testid="stMainMenu"],
div[data-testid="stAppDeployButton"] {{ display: none !important; }}

/* Metric cards */
div[data-testid="stMetric"] {{
    background: #ffffff; border: 1px solid {GRID}; border-top: 3px solid {NAVY};
    border-radius: 6px; padding: 14px 16px 10px 16px;
}}
div[data-testid="stMetricValue"] {{ font-size: 1.6rem; }}
div[data-testid="stMetricLabel"] p {{
    font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; color: {MUTED};
}}

/* Headings and notes */
.section-title {{
    font-size: 1.05rem; font-weight: 600; color: {NAVY};
    border-bottom: 1px solid {GRID}; padding-bottom: 6px; margin: 28px 0 12px 0;
}}
.week-ending {{ font-size: 1.15rem; font-weight: 600; color: #2b2f36; margin: -8px 0 4px 0; }}
.explain {{ font-size: 0.86rem; color: #4a5563; margin: -4px 0 6px 0; line-height: 1.45; }}
.source-note {{ font-size: 0.78rem; color: #7a8494; }}

/* Tables */
.perf-table {{ width: 100%; border-collapse: collapse; font-size: 0.95rem; font-variant-numeric: tabular-nums; border: none !important; }}
.perf-table th {{
    text-align: right; font-weight: 600; color: {MUTED}; font-size: 0.78rem;
    text-transform: uppercase; letter-spacing: 0.04em; border-bottom: 2px solid {NAVY}; padding: 8px 10px;
}}
.perf-table th:first-child, .perf-table td:first-child {{ text-align: left; }}
.perf-table td {{ text-align: right; padding: 9px 10px; border-bottom: 1px solid {GRID}; white-space: nowrap; }}
.perf-table td:first-child {{ color: #2b2f36; font-weight: 500; white-space: normal; }}
.perf-table th, .perf-table td {{ border-left: none !important; border-right: none !important; border-top: none !important; }}
.perf-table tr:last-child td {{ border-bottom: none; }}
.perf-table .sub {{ display: block; font-size: 0.75rem; color: #7a8494; font-weight: 400; }}
.up {{ color: {GREEN}; }}
.down {{ color: {RED}; }}

/* ---------- Mid-width screens (small laptops, tablets) ----------
   A row of six metric cards is too narrow below ~1200px and cuts text off
   ("4.00–4…"), so it wraps to three per line. */
@media (min-width: 641px) and (max-width: 1200px) {{
    div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"]:nth-child(6)):has(div[data-testid="stMetric"]) {{
        flex-wrap: wrap !important; row-gap: 0.75rem !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"]:nth-child(6)):has(div[data-testid="stMetric"]) > div[data-testid="stColumn"] {{
        flex: 1 1 calc(33.3% - 1rem) !important; min-width: calc(33.3% - 1rem) !important;
    }}
}}

/* ---------- Phones ---------- */
@media (max-width: 640px) {{
    .block-container {{ padding: 2.5rem 0.9rem 2rem 0.9rem !important; }}
    h1 {{ font-size: 2rem !important; }}

    /* Metric cards two per row instead of one long stack */
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) {{
        flex-wrap: wrap !important; gap: 0.5rem !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) > div[data-testid="stColumn"] {{
        flex: 1 1 calc(50% - 0.5rem) !important; min-width: calc(50% - 0.5rem) !important;
    }}
    /* Rating cards carry a note underneath, so give each the full width */
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]):has(.rating-note) > div[data-testid="stColumn"] {{
        flex: 1 1 100% !important; min-width: 100% !important;
    }}
    /* The summary/cards row stacks full width on phones, summary first */
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]):has(.credit-conditions) {{
        flex-direction: column !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]):has(.credit-conditions) > div[data-testid="stColumn"] {{
        flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important;
    }}
    div[data-testid="stColumn"]:has(.credit-conditions) {{ order: -1; }}
    div[data-testid="stMetric"] {{ padding: 10px 10px 8px 10px; }}
    div[data-testid="stMetricValue"] {{ font-size: 1.25rem; }}
    div[data-testid="stMetricLabel"] p {{ font-size: 0.7rem; }}

    .perf-table {{ font-size: 0.82rem; }}
    .perf-table th {{ font-size: 0.66rem; padding: 6px 4px; }}
    .perf-table td {{ padding: 8px 4px; }}
    .perf-table .hide-mobile {{ display: none; }}
    .explain {{ font-size: 0.82rem; }}
}}
</style>
"""


def apply_style() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)


def explain(text: str) -> None:
    """The one-line plain-English explanation under a chart."""
    st.markdown(f'<div class="explain">{text}</div>', unsafe_allow_html=True)


def pct_cell(value, suffix: str = "%") -> str:
    """A green/red table cell for a change."""
    import pandas as pd

    if pd.isna(value):
        return "<td>–</td>"
    css = "up" if value >= 0 else "down"
    return f'<td class="{css}">{value:+.2f}{suffix}</td>'
