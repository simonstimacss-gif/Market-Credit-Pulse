import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data import calculate_changes, load_saved_data

st.set_page_config(page_title="Equities | Market & Credit Pulse", page_icon="📈", layout="wide")

# --------------------------------------------------------------------------
# Look and feel
# --------------------------------------------------------------------------

NAVY = "#1f4e79"
GREEN = "#2e7d32"
RED = "#c62828"
GRID = "#e6e9ef"
MUTED = "#5b6573"
FONT = "Source Sans Pro, Segoe UI, Helvetica, Arial, sans-serif"

# Plotly settings shared by every chart: no floating toolbar, and no
# drag-to-zoom, so swiping on a phone scrolls the page instead of the chart.
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False, "responsive": True}

st.markdown(
    f"""
    <style>
    /* Metric cards */
    div[data-testid="stMetric"] {{
        background: #ffffff;
        border: 1px solid {GRID};
        border-top: 3px solid {NAVY};
        border-radius: 6px;
        padding: 14px 16px 10px 16px;
    }}
    div[data-testid="stMetricValue"] {{ font-size: 1.6rem; }}
    div[data-testid="stMetricLabel"] p {{
        font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; color: {MUTED};
    }}

    /* Section headings */
    .section-title {{
        font-size: 1.05rem; font-weight: 600; color: {NAVY};
        border-bottom: 1px solid {GRID}; padding-bottom: 6px; margin: 28px 0 12px 0;
    }}
    .week-ending {{ font-size: 1.15rem; font-weight: 600; color: #2b2f36; margin: -8px 0 4px 0; }}
    .source-note {{ font-size: 0.78rem; color: #7a8494; }}

    /* Performance table */
    .perf-table {{ width: 100%; border-collapse: collapse; font-size: 0.95rem; font-variant-numeric: tabular-nums; }}
    .perf-table th {{
        text-align: right; font-weight: 600; color: {MUTED}; font-size: 0.78rem;
        text-transform: uppercase; letter-spacing: 0.04em;
        border-bottom: 2px solid {NAVY}; padding: 8px 10px;
    }}
    .perf-table th:first-child, .perf-table td:first-child {{ text-align: left; }}
    .perf-table td {{ text-align: right; padding: 9px 10px; border-bottom: 1px solid {GRID}; white-space: nowrap; }}
    .perf-table td:first-child {{ color: #2b2f36; font-weight: 500; white-space: normal; }}
    .perf-table th, .perf-table td {{ border-left: none !important; border-right: none !important; border-top: none !important; }}
    .perf-table {{ border: none !important; }}
    .perf-table tr:last-child td {{ border-bottom: none; }}
    .up {{ color: {GREEN}; }}
    .down {{ color: {RED}; }}

    /* ---------- Phones ---------- */
    @media (max-width: 640px) {{
        .block-container {{ padding: 2.5rem 0.9rem 2rem 0.9rem !important; }}
        h1 {{ font-size: 2rem !important; }}

        /* Show the metric cards two per row instead of one long stack */
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) {{
            flex-wrap: wrap !important; gap: 0.5rem !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) > div[data-testid="stColumn"] {{
            flex: 1 1 calc(50% - 0.5rem) !important; min-width: calc(50% - 0.5rem) !important;
        }}
        div[data-testid="stMetric"] {{ padding: 10px 10px 8px 10px; }}
        div[data-testid="stMetricValue"] {{ font-size: 1.25rem; }}
        div[data-testid="stMetricLabel"] p {{ font-size: 0.7rem; }}

        /* Tighter table that fits a phone without sideways scrolling */
        .perf-table {{ font-size: 0.82rem; }}
        .perf-table th {{ font-size: 0.66rem; padding: 6px 4px; }}
        .perf-table td {{ padding: 8px 4px; }}
        .perf-table .last {{ display: none; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


def section(title: str) -> None:
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------

@st.cache_data(ttl=3600)
def get_prices() -> pd.DataFrame:
    prices, _ = load_saved_data()
    return prices


prices = get_prices()
if prices.empty:
    st.title("Equities")
    st.warning("No price data yet. Run `python data.py` in the project folder, then refresh this page.")
    st.stop()

changes = calculate_changes(prices, "percent")
week_ending = prices.index.max()

INDEXES = ["^GSPC", "^IXIC", "^DJI", "^RUT"]
SHORT_NAMES = {
    "^GSPC": "S&P 500",
    "^IXIC": "Nasdaq",
    "^DJI": "Dow",
    "^RUT": "Russell 2000",
    "^VIX": "VIX",
    "CL=F": "WTI Crude Oil",
    "GC=F": "Gold",
    "DX-Y.NYB": "US Dollar Index",
}
# Short sector names so the chart labels fit on a phone screen.
SECTORS = {
    "XLK": "Technology",
    "XLF": "Financials",
    "XLV": "Health Care",
    "XLE": "Energy",
    "XLY": "Cons. Discretionary",
    "XLP": "Cons. Staples",
    "XLI": "Industrials",
    "XLU": "Utilities",
    "XLB": "Materials",
    "XLRE": "Real Estate",
    "XLC": "Comm. Services",
}

# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------

st.title("Equities")
st.markdown(
    f'<div class="week-ending">Week ending {week_ending:%B} {week_ending.day}, {week_ending.year}</div>',
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# 1. Metric cards
# --------------------------------------------------------------------------

section("Major indexes this week")
cards = st.columns(5)
for column, ticker in zip(cards, INDEXES + ["^VIX"]):
    if ticker not in changes.index:
        column.metric(SHORT_NAMES[ticker], "n/a")
        continue
    row = changes.loc[ticker]
    weekly = row["Weekly (%)"]
    column.metric(
        label=SHORT_NAMES[ticker],
        value=f"{row['Latest']:,.2f}",
        delta=None if pd.isna(weekly) else f"{weekly:+.2f}% w/w",
        # A rising VIX means more fear, so show its increases in red.
        delta_color="inverse" if ticker == "^VIX" else "normal",
    )

# --------------------------------------------------------------------------
# 2. Returns table (plain HTML, so it can reshape itself on small screens)
# --------------------------------------------------------------------------

section("Performance summary")


def pct_cell(value) -> str:
    if pd.isna(value):
        return "<td>–</td>"
    css = "up" if value >= 0 else "down"
    return f'<td class="{css}">{value:+.2f}%</td>'


rows_html = ""
for ticker in [t for t in INDEXES + ["CL=F", "GC=F", "DX-Y.NYB"] if t in changes.index]:
    row = changes.loc[ticker]
    rows_html += (
        f"<tr><td>{SHORT_NAMES[ticker]}</td>"
        f'<td class="last">{row["Latest"]:,.2f}</td>'
        f"{pct_cell(row['Weekly (%)'])}{pct_cell(row['Monthly (%)'])}{pct_cell(row['YTD (%)'])}</tr>"
    )

st.markdown(
    f"""
    <table class="perf-table">
      <thead><tr><th>Asset</th><th class="last">Last</th><th>1 Wk</th><th>1 Mo</th><th>YTD</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# 3. Sector bar chart
# --------------------------------------------------------------------------

section("Sector performance, week")
sector_data = (
    changes.loc[[s for s in SECTORS if s in changes.index], ["Weekly (%)"]]
    .assign(Name=lambda df: [SECTORS[t] for t in df.index])
    .sort_values("Weekly (%)", ascending=True)  # plotly draws bottom-up, so best ends on top
)
values = sector_data["Weekly (%)"]

sector_chart = go.Figure(
    go.Bar(
        x=values,
        y=sector_data["Name"],
        orientation="h",
        marker_color=[GREEN if v >= 0 else RED for v in values],
        text=[f"{v:+.1f}%" for v in values],
        textposition="outside",
        textfont=dict(size=12),
        cliponaxis=False,
        customdata=sector_data.index,
        hovertemplate="%{y} (%{customdata}): %{x:+.2f}%<extra></extra>",
    )
)
sector_chart.update_layout(
    height=400,
    bargap=0.25,
    margin=dict(l=0, r=8, t=4, b=4),
    plot_bgcolor="white",
    paper_bgcolor="white",
    font=dict(family=FONT, size=12, color="#2b2f36"),
    # Room on both sides so the "+1.2%" labels never collide with the sector names.
    xaxis=dict(
        ticksuffix="%", gridcolor=GRID, zeroline=True, zerolinecolor="#9aa3b0",
        nticks=5, fixedrange=True,
        range=[min(0, values.min()) * 1.3 - 0.4, max(0, values.max()) * 1.3 + 0.4],
    ),
    yaxis=dict(showgrid=False, fixedrange=True, automargin=True),
    showlegend=False,
    dragmode=False,
)
st.plotly_chart(sector_chart, use_container_width=True, config=CHART_CONFIG)

# --------------------------------------------------------------------------
# 4. S&P 500 line chart
# --------------------------------------------------------------------------

section("S&P 500, last 3 months")
spx = prices["^GSPC"].dropna()
spx = spx.loc[spx.index >= week_ending - pd.DateOffset(months=3)]

spx_chart = go.Figure(
    go.Scatter(
        x=spx.index,
        y=spx.values,
        mode="lines",
        line=dict(color=NAVY, width=2.2),
        fill="tozeroy",
        fillcolor="rgba(31, 78, 121, 0.06)",
        hovertemplate="%{x|%b %d, %Y}: %{y:,.2f}<extra></extra>",
    )
)
padding = (spx.max() - spx.min()) * 0.1
spx_chart.update_layout(
    height=340,
    margin=dict(l=0, r=8, t=4, b=4),
    plot_bgcolor="white",
    paper_bgcolor="white",
    font=dict(family=FONT, size=12, color="#2b2f36"),
    xaxis=dict(showgrid=False, tickformat="%b %d", nticks=5, fixedrange=True),
    yaxis=dict(
        gridcolor=GRID, tickformat=",.0f", nticks=5, fixedrange=True, automargin=True,
        range=[spx.min() - padding, spx.max() + padding],
    ),
    showlegend=False,
    dragmode=False,
    hovermode="x",
)
st.plotly_chart(spx_chart, use_container_width=True, config=CHART_CONFIG)

st.markdown(
    f'<p class="source-note">Source: Yahoo Finance via yfinance. Prices as of close on '
    f"{week_ending:%Y-%m-%d}. Weekly change compares with the last close on or before 7 days earlier. "
    "Not investment advice.</p>",
    unsafe_allow_html=True,
)
