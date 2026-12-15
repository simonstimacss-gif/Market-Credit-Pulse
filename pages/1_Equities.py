import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data import TICKERS, calculate_changes, load_saved_data

st.set_page_config(page_title="Equities | Market & Credit Pulse", page_icon="📈", layout="wide")

# --------------------------------------------------------------------------
# Look and feel
# --------------------------------------------------------------------------

NAVY = "#1f4e79"
GREEN = "#2e7d32"
RED = "#c62828"
GRID = "#e6e9ef"
FONT = "Inter, Segoe UI, Helvetica, Arial, sans-serif"

st.markdown(
    f"""
    <style>
    div[data-testid="stMetric"] {{
        background: #ffffff;
        border: 1px solid {GRID};
        border-top: 3px solid {NAVY};
        border-radius: 6px;
        padding: 14px 16px 10px 16px;
    }}
    div[data-testid="stMetricValue"] {{ font-size: 1.6rem; }}
    div[data-testid="stMetricLabel"] p {{
        font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; color: #5b6573;
    }}
    .section-title {{
        font-size: 1.05rem; font-weight: 600; color: {NAVY};
        border-bottom: 1px solid {GRID}; padding-bottom: 6px; margin: 28px 0 12px 0;
    }}
    .source-note {{ font-size: 0.78rem; color: #7a8494; }}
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
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLY", "XLP", "XLI", "XLU", "XLB", "XLRE", "XLC"]

# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------

st.title("Equities")
st.markdown(f"#### Week ending {week_ending:%B} {week_ending.day}, {week_ending.year}")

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
# 2. Returns table
# --------------------------------------------------------------------------

section("Performance summary")
table_tickers = [t for t in INDEXES + ["CL=F", "GC=F", "DX-Y.NYB"] if t in changes.index]
table = changes.loc[table_tickers, ["Latest", "Weekly (%)", "Monthly (%)", "YTD (%)"]].copy()
table.index = [SHORT_NAMES[t] for t in table_tickers]
table.index.name = "Asset"
table.columns = ["Last", "1 Week", "1 Month", "Year to Date"]


def color_returns(value):
    if pd.isna(value):
        return ""
    return f"color: {GREEN if value >= 0 else RED}; font-weight: 500"


styled = (
    table.style
    .format({"Last": "{:,.2f}", "1 Week": "{:+.2f}%", "1 Month": "{:+.2f}%", "Year to Date": "{:+.2f}%"}, na_rep="–")
    .map(color_returns, subset=["1 Week", "1 Month", "Year to Date"])
)
st.dataframe(styled, use_container_width=True)

# --------------------------------------------------------------------------
# 3. Sector bar chart
# --------------------------------------------------------------------------

section("Sector performance, week")
sector_data = (
    changes.loc[[s for s in SECTORS if s in changes.index], ["Weekly (%)"]]
    .assign(Name=lambda df: [f"{TICKERS[t]} ({t})" for t in df.index])
    .sort_values("Weekly (%)", ascending=True)  # plotly draws bottom-up, so best ends on top
)
bar_colors = [GREEN if v >= 0 else RED for v in sector_data["Weekly (%)"]]

sector_chart = go.Figure(
    go.Bar(
        x=sector_data["Weekly (%)"],
        y=sector_data["Name"],
        orientation="h",
        marker_color=bar_colors,
        text=[f"{v:+.2f}%" for v in sector_data["Weekly (%)"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x:+.2f}%<extra></extra>",
    )
)
sector_chart.update_layout(
    height=420,
    margin=dict(l=10, r=40, t=10, b=10),
    plot_bgcolor="white",
    paper_bgcolor="white",
    font=dict(family=FONT, size=13, color="#2b2f36"),
    # Leave room on both sides so the "+1.23%" labels never collide with the sector names.
    xaxis=dict(
        ticksuffix="%", gridcolor=GRID, zeroline=True, zerolinecolor="#9aa3b0",
        range=[
            min(0, sector_data["Weekly (%)"].min()) * 1.25 - 0.5,
            max(0, sector_data["Weekly (%)"].max()) * 1.25 + 0.5,
        ],
    ),
    yaxis=dict(showgrid=False),
    showlegend=False,
)
st.plotly_chart(sector_chart, use_container_width=True)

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
    height=380,
    margin=dict(l=10, r=10, t=10, b=10),
    plot_bgcolor="white",
    paper_bgcolor="white",
    font=dict(family=FONT, size=13, color="#2b2f36"),
    xaxis=dict(showgrid=False, tickformat="%b %d"),
    yaxis=dict(gridcolor=GRID, tickformat=",.0f", range=[spx.min() - padding, spx.max() + padding]),
    showlegend=False,
)
st.plotly_chart(spx_chart, use_container_width=True)

st.markdown(
    f'<p class="source-note">Source: Yahoo Finance via yfinance. Prices as of close on '
    f"{week_ending:%Y-%m-%d}. Weekly change compares with the last close on or before 7 days earlier. "
    "Not investment advice.</p>",
    unsafe_allow_html=True,
)
