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
# The editorial look the Home page set: serif headlines, black rules.
SERIF = 'Georgia, "Times New Roman", serif'
INK = "#16191d"
RULE = "#d6d8dc"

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

/* Metric cards: square, a thin rule box with a black top rule, like a data panel */
div[data-testid="stMetric"] {{
    background: #ffffff; border: 1px solid {RULE}; border-top: 2px solid {INK};
    border-radius: 0; padding: 12px 14px 10px 14px;
}}
div[data-testid="stMetricValue"] {{ font-size: 1.55rem; font-variant-numeric: tabular-nums lining-nums; color: {INK}; }}
div[data-testid="stMetricLabel"] p {{
    font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.07em; color: {MUTED}; font-weight: 600;
}}
div[data-testid="stMetricDelta"] {{ font-variant-numeric: tabular-nums; }}

/* Page header: serif title, then a masthead strip (same as Home) */
.mast {{ border-top: 2px solid {INK}; border-bottom: 1px solid {INK}; padding: 7px 0; margin: 4px 0 10px 0;
         display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px 20px;
         font-size: 0.78rem; letter-spacing: 0.06em; text-transform: uppercase; color: {INK}; }}
.page-note {{ font-size: 0.8rem; color: {MUTED}; margin: 0 0 6px 0; }}

/* Section headings: small caps over a black rule, like Home's */
.section-title {{
    font-size: 0.78rem; letter-spacing: 0.08em; text-transform: uppercase; font-weight: 700; color: {INK};
    border-bottom: 2px solid {INK}; padding-bottom: 5px; margin: 34px 0 14px 0;
}}
.week-ending {{ font-size: 1.15rem; font-weight: 600; color: #2b2f36; margin: -8px 0 4px 0; }}
.explain {{ font-size: 0.86rem; color: #4a5563; margin: -4px 0 6px 0; line-height: 1.45; }}
.source-note {{ font-size: 0.78rem; color: #7a8494; }}

/* Tables */
.perf-table {{ width: 100%; border-collapse: collapse; font-size: 0.95rem; font-variant-numeric: tabular-nums; border: none !important; }}
.perf-table th {{
    text-align: right; font-weight: 600; color: {MUTED}; font-size: 0.78rem;
    text-transform: uppercase; letter-spacing: 0.06em; border-bottom: 2px solid {INK}; padding: 8px 10px;
}}
.perf-table th:first-child, .perf-table td:first-child {{ text-align: left; }}
.perf-table td {{ text-align: right; padding: 9px 10px; border-bottom: 1px solid {RULE}; white-space: nowrap; }}
.perf-table td:first-child {{ color: #2b2f36; font-weight: 500; white-space: normal; }}
.perf-table th, .perf-table td {{ border-left: none !important; border-right: none !important; border-top: none !important; }}
.perf-table tr:last-child td {{ border-bottom: none; }}
.perf-table .sub {{ display: block; font-size: 0.75rem; color: #7a8494; font-weight: 400; }}
.up {{ color: #1e7b34; }}
.down {{ color: #b3261e; }}

/* Credit conditions strip across the top of Rates & Credit: the four
   readings side by side, split by thin rules */
.cc-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); margin: 0 0 2px 0; }}
.cc-item {{ font-size: 0.88rem; line-height: 1.5; color: {INK}; padding: 0 14px; border-left: 1px solid {RULE};
            font-variant-numeric: lining-nums; }}
.cc-item:first-child {{ padding-left: 0; border-left: none; }}
.cc-item a.kp-src {{ font-size: 0.74rem; color: {NAVY}; text-decoration: underline; text-underline-offset: 2px; white-space: nowrap; }}
.cc-item b {{ display: block; font-size: 0.72rem; letter-spacing: 0.07em; text-transform: uppercase; margin-bottom: 2px; }}
@media (max-width: 1200px) {{
    .cc-grid {{ grid-template-columns: repeat(2, 1fr); row-gap: 12px; }}
    .cc-item:nth-child(3) {{ padding-left: 0; border-left: none; }}
}}
@media (max-width: 640px) {{
    .cc-grid {{ grid-template-columns: 1fr; row-gap: 10px; }}
    .cc-item {{ padding: 0; border-left: none; }}
}}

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
    div[data-testid="stMetric"] {{ padding: 10px 10px 8px 10px; }}
    div[data-testid="stMetricValue"] {{ font-size: 1.25rem; }}
    div[data-testid="stMetricLabel"] p {{ font-size: 0.7rem; }}

    .perf-table {{ font-size: 0.82rem; }}
    .perf-table th {{ font-size: 0.66rem; padding: 6px 4px; }}
    .perf-table td {{ padding: 8px 4px; }}
    .perf-table .hide-mobile {{ display: none; }}
    .explain {{ font-size: 0.82rem; }}
    .mast span:last-child:not(:first-child) {{ display: none; }}
}}
</style>
"""


def apply_style() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def page_header(title: str, left: str, right: str = "", note: str = "") -> None:
    """Serif page title, the masthead strip under it, and an optional small note."""
    st.title(title)
    right_html = f"<span>{right}</span>" if right else ""
    note_html = f'<div class="page-note">{note}</div>' if note else ""
    st.markdown(f'<div class="mast"><span>{left}</span>{right_html}</div>{note_html}', unsafe_allow_html=True)


def key_points_box(title: str, points: list[dict], note: str, verdict: str = "", color: str = "") -> None:
    """
    The "Key points of the day" panel under a page header: a small-caps title,
    an optional verdict on the right, the points side by side, and a note.
    Each point is {"label", "text" (plain text), "url", "provider"}, or
    {"label", "html"} for points the site wrote itself.
    """
    import html as _html

    cells = []
    for p in points:
        body = p.get("html") or _html.escape(p["text"])
        if p.get("url"):
            body += (f' <a class="kp-src" href="{_html.escape(p["url"])}" target="_blank" rel="noopener">'
                     f'{_html.escape(p.get("provider") or "Source")}</a>')
        cells.append(f'<div class="cc-item"><b>{_html.escape(p["label"])}</b>{body}</div>')
    serif = SERIF.replace(chr(34), chr(39))
    right = (f'<span style="font-family:{serif};font-size:1.35rem;font-weight:700;color:{color};'
             f'font-variant-numeric:lining-nums">{verdict}</span>') if verdict else ""
    st.markdown(
        f'<div class="credit-conditions" style="border:1px solid {RULE};border-top:2px solid {INK};'
        f'padding:14px 18px 10px 18px;margin:18px 0 6px 0;background:#ffffff">'
        f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:10px;'
        f'border-bottom:1px solid {RULE};padding-bottom:8px;margin-bottom:10px">'
        f'<span style="font-size:0.72rem;letter-spacing:0.08em;text-transform:uppercase;font-weight:700;color:{NAVY}">'
        f"{title}</span>{right}</div>"
        f'<div class="cc-grid">{"".join(cells)}</div>'
        f'<div style="font-size:0.74rem;color:{MUTED};margin-top:8px;border-top:1px solid {RULE};padding-top:7px">'
        f"{note}</div></div>",
        unsafe_allow_html=True,
    )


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
