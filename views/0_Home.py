"""
Home page, laid out like the front page of a research note: a dated masthead
line, a lead story written from the week's numbers (no AI cost), a market
table, and links into each section.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data import HY_LONG_RUN, calculate_changes, data_version, load_saved_data, stock_date
from style import CHART_CONFIG, CHART_LAYOUT, GREEN, MUTED, NAVY, RED, apply_style

st.set_page_config(page_title="Market & Credit Pulse", layout="wide")
apply_style()

SECTORS = {
    "XLK": "Technology", "XLF": "Financials", "XLV": "Health Care", "XLE": "Energy",
    "XLY": "Consumer Discretionary", "XLP": "Consumer Staples", "XLI": "Industrials",
    "XLU": "Utilities", "XLB": "Materials", "XLRE": "Real Estate", "XLC": "Communication Services",
}

SERIF = 'Georgia, "Times New Roman", serif'
INK = "#16191d"
RULE = "#d6d8dc"

st.markdown(
    f"""
    <style>
    .mast {{ border-top: 2px solid {INK}; border-bottom: 1px solid {INK}; padding: 7px 0; margin: 4px 0 26px 0;
             display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px 20px;
             font-size: 0.78rem; letter-spacing: 0.06em; text-transform: uppercase; color: {INK}; }}
    .kicker {{ font-size: 0.74rem; letter-spacing: 0.08em; text-transform: uppercase; color: {NAVY}; font-weight: 700; }}
    .headline {{ font-family: {SERIF}; font-size: 2.35rem; line-height: 1.15; font-weight: 700; color: {INK};
                 margin: 6px 0 12px 0; letter-spacing: -0.01em; }}
    .dek {{ font-family: {SERIF}; font-size: 1.15rem; line-height: 1.5; color: #3d434b; margin: 0 0 18px 0; }}
    .story p {{ font-family: {SERIF}; font-size: 1.04rem; line-height: 1.65; color: {INK}; margin: 0 0 14px 0; }}
    .story b {{ font-family: Source Sans Pro, Segoe UI, sans-serif; font-size: 0.82rem; letter-spacing: 0.06em;
                text-transform: uppercase; margin-right: 4px; }}
    .rule-head {{ font-size: 0.78rem; letter-spacing: 0.08em; text-transform: uppercase; font-weight: 700;
                  color: {INK}; border-bottom: 2px solid {INK}; padding-bottom: 5px; margin: 0 0 2px 0; }}

    .mkt {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; font-variant-numeric: tabular-nums; border: none !important; }}
    .mkt td {{ padding: 7px 2px; border: none !important; border-bottom: 1px solid {RULE} !important; }}
    .mkt td:nth-child(2), .mkt td:nth-child(3) {{ text-align: right; }}
    .mkt td:first-child {{ color: {INK}; }}
    .mkt tr.grp td {{ font-size: 0.7rem; letter-spacing: 0.08em; text-transform: uppercase; color: {MUTED};
                      padding-top: 14px; border-bottom: 1px solid {INK} !important; }}
    .mkt .up {{ color: #1e7b34; }} .mkt .down {{ color: #b3261e; }} .mkt .flat {{ color: {MUTED}; }}
    .asof {{ font-size: 0.74rem; color: {MUTED}; margin-top: 6px; }}

    div[class*="st-key-issue_"] {{ padding-top: 6px; }}
    .headline, .dek, .story p, .issue-title {{ font-variant-numeric: lining-nums; }}
    .issue-title {{ font-family: {SERIF}; font-size: 1.3rem; font-weight: 700; color: {INK}; margin: 4px 0 6px 0; }}
    .chart-label {{ font-size: 0.72rem; letter-spacing: 0.06em; text-transform: uppercase; color: {MUTED}; margin-bottom: 2px; }}
    .issue-point {{ font-family: {SERIF}; font-size: 0.98rem; line-height: 1.5; color: {INK}; margin-top: 4px;
                    font-variant-numeric: lining-nums; }}
    div[class*="st-key-issue_"] a[data-testid="stPageLink-NavLink"] {{ padding-left: 0; }}
    div[class*="st-key-issue_"] a[data-testid="stPageLink-NavLink"] p,
    div[class*="st-key-lead"] a[data-testid="stPageLink-NavLink"] p {{ color: {NAVY}; font-weight: 600; text-decoration: underline; text-underline-offset: 3px; }}

    @media (max-width: 640px) {{
        .headline {{ font-size: 1.75rem; }}
        .dek {{ font-size: 1.02rem; }}
        .mast span:last-child {{ display: none; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=3600)
def get_data(version: tuple):
    prices, fred = load_saved_data(refresh=False)
    price_chg = calculate_changes(prices, "percent") if not prices.empty else pd.DataFrame()
    fred_chg = calculate_changes(fred, "points") if not fred.empty else pd.DataFrame()
    return prices, fred, price_chg, fred_chg


prices, fred, price_chg, fred_chg = get_data(data_version())

if prices.empty or fred.empty:
    get_data.clear()  # don't keep an empty result for an hour
    st.markdown(
        '<div class="headline">Loading market data</div><p>The data couldn\'t load just now. '
        "Please refresh this page in a minute.</p>",
        unsafe_allow_html=True,
    )
    st.stop()


def latest(table: pd.DataFrame, key: str):
    return table.loc[key, "Latest"] if key in table.index else None


def weekly(table: pd.DataFrame, key: str):
    col = [c for c in table.columns if c.startswith("Weekly")][0]
    return table.loc[key, col] if key in table.index else None


def pct_word(value: float) -> str:
    return "rose" if value >= 0 else "fell"


def long_date(day: pd.Timestamp) -> str:
    return f"{day:%B} {day.day}, {day.year}"


# Stocks: the S&P 500's last completed close (today's row only appears after
# the 4pm ET close). Rates and credit: the latest FRED reading, which can be a
# day behind or ahead of stocks, so it gets its own date.
week_end = stock_date(prices)
week_label = long_date(week_end)
rates_date = fred[["DGS2", "DGS10", "BAMLC0A0CM", "BAMLH0A0HYM2"]].dropna(how="all").index.max()
rates_label = long_date(rates_date)

# --------------------------------------------------------------------------
# Numbers used in the write-up
# --------------------------------------------------------------------------

sp_w = weekly(price_chg, "^GSPC")
sector_moves = {name: weekly(price_chg, t) for t, name in SECTORS.items() if weekly(price_chg, t) is not None}
best = max(sector_moves, key=sector_moves.get) if sector_moves else None
worst = min(sector_moves, key=sector_moves.get) if sector_moves else None

ten, ten_w = latest(fred_chg, "DGS10"), weekly(fred_chg, "DGS10")
two_w = weekly(fred_chg, "DGS2")
curve = latest(fred_chg, "T10Y2Y")
hy, hy_w = latest(fred_chg, "BAMLH0A0HYM2"), weekly(fred_chg, "BAMLH0A0HYM2")
fed_hi, fed_lo = latest(fred_chg, "DFEDTARU"), latest(fred_chg, "DFEDTARL")
ig, ig_w = latest(fred_chg, "BAMLC0A0CM"), weekly(fred_chg, "BAMLC0A0CM")

hy_hist = fred["BAMLH0A0HYM2"].dropna()
hy_hist = hy_hist[hy_hist.index >= hy_hist.index.max() - pd.DateOffset(years=5)]
pctile = (hy_hist <= hy_hist.iloc[-1]).mean() * 100
# The percentile only covers the ~3 years FRED shares, so it's paired with
# the long-run average for the historical verdict.
vs_3y = "tight" if pctile < 25 else ("normal" if pctile <= 75 else "wide")
historically = "tight" if hy < HY_LONG_RUN["avg"] else "wide"
joiner = "but still" if (vs_3y == "wide") != (historically == "wide") else "and"
spread_context = (
    f"{vs_3y} for the past three years (wider than {pctile:.0f}% of days) {joiner} {historically} by historical "
    f"standards (long-run average {HY_LONG_RUN['avg']:.2f}%)"
)

# --------------------------------------------------------------------------
# Masthead line
# --------------------------------------------------------------------------

st.markdown(
    f'<div class="mast"><span>Past week through {week_label}</span>'
    "<span>Weekly recap of stocks, rates and credit</span></div>"
    f'<div class="asof" style="margin:-10px 0 16px 0">Stocks as of the {week_end:%B} {week_end.day} close. '
    f"Rates and credit as of {rates_date:%B} {rates_date.day}.</div>",
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Lead story (left) and market table (right)
# --------------------------------------------------------------------------

stock_verb = "rise" if sp_w >= 0 else "fall"
spread_verb = "widen" if hy_w > 0 else "tighten"
headline = f"Stocks {stock_verb} {abs(sp_w):.1f}% as high-yield spreads {spread_verb} to {hy:.2f}%"
dek = (
    f"The 10-year Treasury yield {pct_word(ten_w)} to {ten:.2f}%. High-yield spreads are {spread_context}."
)

stocks_p = f"<b>Stocks.</b> The S&amp;P 500 {pct_word(sp_w)} {abs(sp_w):.1f}% on the week."
if best and worst:
    stocks_p += (
        f" {best} held up best ({sector_moves[best]:+.1f}%), and {worst} was the weakest sector "
        f"({sector_moves[worst]:+.1f}%)."
    )
fed_sentence = ""
if fed_hi is not None and fed_lo is not None:
    fed_sentence = f" The Fed's target range for its policy rate is {fed_lo:.2f}% to {fed_hi:.2f}%."
rates_p = (
    f"<b>Rates.</b>{fed_sentence} The 2-year yield moved {two_w:+.2f} pp and the 10-year {ten_w:+.2f} pp. "
    + (
        f"The curve (10-year minus 2-year) is {curve:+.2f} pp, still upward sloping after the 2022–24 inversion."
        if curve >= 0
        else f"The curve is inverted at {curve:+.2f} pp."
    )
)
credit_p = (
    f"<b>Credit.</b> Investment-grade spreads moved {ig_w:+.2f} pp to {ig:.2f}% and high-yield "
    f"{hy_w:+.2f} pp to {hy:.2f}%. When spreads widen, lenders are asking for more pay to take on default risk."
)

ROWS = [
    ("Equities", None),
    ("S&P 500", ("p", "^GSPC", "{:,.0f}", "pct")),
    ("Nasdaq", ("p", "^IXIC", "{:,.0f}", "pct")),
    ("Dow Jones", ("p", "^DJI", "{:,.0f}", "pct")),
    ("Russell 2000", ("p", "^RUT", "{:,.0f}", "pct")),
    ("VIX", ("p", "^VIX", "{:.2f}", "pct_inverse")),
    ("Rates", None),
    ("Fed funds target", "FED"),
    ("2-yr Treasury", ("f", "DGS2", "{:.2f}%", "pp")),
    ("10-yr Treasury", ("f", "DGS10", "{:.2f}%", "pp")),
    ("Credit spreads", None),
    ("Investment grade", ("f", "BAMLC0A0CM", "{:.2f}%", "pp_inverse")),
    ("High yield", ("f", "BAMLH0A0HYM2", "{:.2f}%", "pp_inverse")),
    ("CCC & lower", ("f", "BAMLH0A3HYC", "{:.2f}%", "pp_inverse")),
    ("Commodities", None),
    ("WTI crude", ("p", "CL=F", "${:,.2f}", "pct")),
    ("Gold", ("p", "GC=F", "${:,.0f}", "pct")),
]

rows_html = []
for label, spec in ROWS:
    if spec is None:
        rows_html.append(f'<tr class="grp"><td colspan="3">{label}</td></tr>')
        continue
    if spec == "FED":
        # The Fed sets a range and only moves it at meetings: show the range, no weekly change.
        if fed_hi is not None and fed_lo is not None:
            rows_html.append(f'<tr><td>{label}</td><td>{fed_lo:.2f}–{fed_hi:.2f}%</td><td class="flat"></td></tr>')
        continue
    which, key, fmt, kind = spec
    table = price_chg if which == "p" else fred_chg
    value, change = latest(table, key), weekly(table, key)
    if value is None:
        continue
    if change is None or pd.isna(change):
        chg = '<td class="flat">–</td>'
    else:
        up = change >= 0
        if kind == "pp":
            css = "flat"
        elif kind.endswith("inverse"):
            css = "down" if up else "up"
        else:
            css = "up" if up else "down"
        text = f"{change:+.2f}" if kind.startswith("pp") else f"{change:+.2f}%"
        chg = f'<td class="{css}">{text}</td>'
    rows_html.append(f"<tr><td>{label}</td><td>{fmt.format(value)}</td>{chg}</tr>")

lead, side = st.columns([1.75, 1], gap="large")
with lead:
    with st.container(key="lead"):
        st.markdown(
            f'<div class="kicker">The past week</div><div class="headline">{headline}</div>'
            f'<div class="dek">{dek}</div><div class="story"><p>{stocks_p}</p><p>{rates_p}</p><p>{credit_p}</p></div>',
            unsafe_allow_html=True,
        )

        # Chart of the week: stocks vs. credit over the last year. The spread
        # axis is flipped so that when credit gets riskier (spreads widen) the
        # red line falls, the same direction as falling stock prices.
        start = week_end - pd.DateOffset(years=1)
        spx = prices["^GSPC"].dropna()
        spx = spx[spx.index >= start]
        hy_line = fred["BAMLH0A0HYM2"].dropna()
        hy_line = hy_line[hy_line.index >= start]

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=spx.index, y=spx, name="S&P 500 (left)", line=dict(color=INK, width=1.8),
            hovertemplate="%{x|%b %d, %Y}<br>S&P 500: %{y:,.0f}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=hy_line.index, y=hy_line, name="High-yield spread, % (right, inverted)", yaxis="y2",
            line=dict(color=RED, width=1.6),
            hovertemplate="%{x|%b %d, %Y}<br>HY spread: %{y:.2f}%<extra></extra>",
        ))
        fig.update_layout(
            **{**CHART_LAYOUT, "margin": dict(l=0, r=0, t=30, b=0)},
            height=300,
            hovermode="x unified",
            showlegend=True,
            legend=dict(orientation="h", x=0, y=1.12, font=dict(size=11), bgcolor="rgba(0,0,0,0)"),
            xaxis=dict(showgrid=False, fixedrange=True, linecolor=INK, ticks="outside", tickformat="%b '%y"),
            yaxis=dict(gridcolor=RULE, fixedrange=True, tickformat=",.0f", zeroline=False),
            yaxis2=dict(overlaying="y", side="right", autorange="reversed", showgrid=False, fixedrange=True,
                        tickformat=".1f", ticksuffix="%", nticks=5, zeroline=False, tickfont=dict(color=RED)),
        )
        st.markdown(
            '<div class="rule-head" style="margin-top:22px">Chart of the week '
            '<span style="font-weight:400;color:#5b6573">&nbsp;Stocks vs. credit, past 12 months</span></div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(fig, config=CHART_CONFIG, width="stretch")
        st.markdown(
            '<div class="asof">The spread axis is flipped, so both lines fall when investors get more worried. '
            "When the red line drops faster than stocks, the bond market is pricing in more risk than the "
            "stock market. Sources: Yahoo Finance, ICE BofA via FRED.</div>",
            unsafe_allow_html=True,
        )
with side:
    st.markdown(
        '<div class="rule-head">Markets &nbsp;<span style="font-weight:400;color:#5b6573">1-week change</span></div>'
        f'<table class="mkt">{"".join(rows_html)}</table>'
        f'<div class="asof">Yields and spreads change in percentage points. Sources: Yahoo Finance (stocks, '
        "commodities); FRED (Treasury yields, Fed funds target range from the Federal Reserve, ICE BofA spreads). "
        f'Stocks as of the {week_end:%B} {week_end.day} close; '
        f'rates and credit as of {rates_date:%B} {rates_date.day}.</div>',
        unsafe_allow_html=True,
    )

# --------------------------------------------------------------------------
# In this issue
# --------------------------------------------------------------------------

st.markdown('<div style="height:28px"></div><div class="rule-head">In this issue</div>', unsafe_allow_html=True)

SHORT = {
    "Technology": "Tech", "Financials": "Financials", "Health Care": "Health", "Energy": "Energy",
    "Consumer Discretionary": "Discr.", "Consumer Staples": "Staples", "Industrials": "Industrials",
    "Utilities": "Utilities", "Materials": "Materials", "Real Estate": "Real Est.",
    "Communication Services": "Comm.",
}
MINI = dict(height=150, margin=dict(l=0, r=0, t=4, b=0), showlegend=False)


def mini_layout(fig: go.Figure, **extra) -> go.Figure:
    fig.update_layout(**{**CHART_LAYOUT, **MINI, **extra})
    fig.update_xaxes(fixedrange=True, showgrid=False, tickfont=dict(size=10))
    fig.update_yaxes(fixedrange=True, gridcolor=RULE, zeroline=False, tickfont=dict(size=10))
    return fig


# Equities: every sector's weekly move, worst to best.
sectors_sorted = sorted(sector_moves.items(), key=lambda kv: kv[1])
eq_fig = mini_layout(go.Figure(go.Bar(
    x=[v for _, v in sectors_sorted], y=[SHORT[k] for k, _ in sectors_sorted], orientation="h",
    marker_color=[GREEN if v >= 0 else RED for _, v in sectors_sorted],
    hovertemplate="%{y}: %{x:+.1f}%<extra></extra>",
)), height=210)
eq_fig.update_xaxes(ticksuffix="%", showgrid=True, gridcolor=RULE, zeroline=True, zerolinecolor=INK, zerolinewidth=1)
n_down = sum(1 for v in sector_moves.values() if v < 0)
n_sec = len(sector_moves)
eq_point = (
    (f"Every sector fell over the past week. " if n_down == n_sec else f"{n_down} of {n_sec} sectors fell over the past week. ")
    + f"{worst} was hit hardest ({sector_moves[worst]:+.1f}%), and {best} "
    + ("fell the least" if sector_moves[best] < 0 else "did best")
    + f" ({sector_moves[best]:+.1f}%)."
)

# Rates & Credit: 2-year and 10-year yields over the past year.
yr_start = week_end - pd.DateOffset(years=1)
two = fred["DGS2"].dropna()
two = two[two.index >= yr_start]
tenl = fred["DGS10"].dropna()
tenl = tenl[tenl.index >= yr_start]
rc_fig = go.Figure()
rc_fig.add_trace(go.Scatter(x=tenl.index, y=tenl, name="10-yr", line=dict(color=INK, width=1.6),
                            hovertemplate="10-yr: %{y:.2f}%<extra></extra>"))
rc_fig.add_trace(go.Scatter(x=two.index, y=two, name="2-yr", line=dict(color=NAVY, width=1.6, dash="dot"),
                            hovertemplate="2-yr: %{y:.2f}%<extra></extra>"))
rc_fig = mini_layout(rc_fig, height=210, showlegend=True, hovermode="x unified",
                     legend=dict(orientation="h", x=0, y=1.14, font=dict(size=10), bgcolor="rgba(0,0,0,0)"))
rc_fig.update_xaxes(tickformat="%b", linecolor=INK)
rc_fig.update_yaxes(ticksuffix="%", tickformat=".1f")
rc_point = (
    f"At {hy:.2f}%, the high-yield spread is {spread_context}. "
    f"The 10-year yield sits {curve:+.2f} pp above the 2-year."
)

# Commentary: the week across asset classes, in one picture.
ASSETS = [("S&P 500", "^GSPC"), ("Nasdaq", "^IXIC"), ("Small caps", "^RUT"), ("Oil", "CL=F"),
          ("Gold", "GC=F"), ("Dollar", "DX-Y.NYB"), ("IG bonds", "LQD"), ("HY bonds", "HYG")]
asset_moves = [(name, weekly(price_chg, t)) for name, t in ASSETS if weekly(price_chg, t) is not None]
asset_moves.sort(key=lambda kv: kv[1])
cm_fig = mini_layout(go.Figure(go.Bar(
    x=[v for _, v in asset_moves], y=[n for n, _ in asset_moves], orientation="h",
    marker_color=[GREEN if v >= 0 else RED for _, v in asset_moves],
    hovertemplate="%{y}: %{x:+.1f}%<extra></extra>",
)), height=210)
cm_fig.update_xaxes(ticksuffix="%", showgrid=True, gridcolor=RULE, zeroline=True, zerolinecolor=INK, zerolinewidth=1)
up_assets = [n for n, v in asset_moves if v >= 0]
if not up_assets:
    cm_point = "A risk-off week: none of the major assets finished higher. "
elif len(up_assets) <= len(asset_moves) / 3:
    cm_point = f"A risk-off week: only {' and '.join(up_assets)} finished higher. "
else:
    cm_point = f"A mixed week: {len(up_assets)} of {len(asset_moves)} major assets finished higher. "
cm_point += "My take on why, and what I'm watching next."

ISSUE = [
    ("issue_eq", "Equities", "Sectors, past week", eq_fig, eq_point, "views/1_Equities.py"),
    ("issue_rc", "Rates & Credit", "Treasury yields, past 12 months", rc_fig, rc_point, "views/2_Rates_&_Credit.py"),
    ("issue_cm", "Commentary", "The week across markets", cm_fig, cm_point, "views/3_Commentary.py"),
]
for col, (key, title, chart_label, fig, point, target) in zip(st.columns(3, gap="large"), ISSUE):
    with col:
        with st.container(key=key):
            st.markdown(f'<div class="issue-title">{title}</div><div class="chart-label">{chart_label}</div>',
                        unsafe_allow_html=True)
            st.plotly_chart(fig, config=CHART_CONFIG, width="stretch", key=f"{key}_chart")
            st.markdown(f'<div class="issue-point">{point}</div>', unsafe_allow_html=True)
            st.page_link(target, label="Read")
