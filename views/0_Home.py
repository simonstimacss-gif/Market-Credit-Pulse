"""
Home page: a front page in the style of a research or ratings site.
A banner with the week's date, a strip of key numbers, the week in brief
(written from the data, no AI cost), and cards that lead to each section.
"""

import pandas as pd
import streamlit as st

from data import calculate_changes, load_saved_data
from style import GREEN, GRID, MUTED, NAVY, RED, apply_style

st.set_page_config(page_title="Market & Credit Pulse", layout="wide")
apply_style()

SECTORS = {
    "XLK": "Technology", "XLF": "Financials", "XLV": "Health Care", "XLE": "Energy",
    "XLY": "Consumer Discretionary", "XLP": "Consumer Staples", "XLI": "Industrials",
    "XLU": "Utilities", "XLB": "Materials", "XLRE": "Real Estate", "XLC": "Communication Services",
}

st.markdown(
    f"""
    <style>
    .hero {{
        background: linear-gradient(120deg, #14304d 0%, {NAVY} 60%, #2a6496 100%);
        color: #ffffff; border-radius: 10px; padding: 38px 40px 34px 40px; margin-bottom: 18px;
    }}
    .hero .eyebrow {{
        font-size: 0.78rem; letter-spacing: 0.14em; text-transform: uppercase; color: #b9cde3; font-weight: 600;
    }}
    .hero h1 {{ color: #ffffff !important; font-size: 2.6rem !important; margin: 6px 0 8px 0; padding: 0; line-height: 1.15; }}
    .hero p {{ color: #dbe6f2; font-size: 1.05rem; margin: 0; max-width: 680px; line-height: 1.5; }}

    .ticker {{
        display: grid; grid-template-columns: repeat(8, 1fr); border: 1px solid {GRID};
        border-radius: 8px; background: #ffffff; margin-bottom: 8px;
    }}
    .tick {{ padding: 12px 14px; border-right: 1px solid {GRID}; }}
    .tick:last-child {{ border-right: none; }}
    .tick .name {{ font-size: 0.7rem; color: {MUTED}; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; }}
    .tick .val {{ font-size: 1.12rem; font-weight: 600; color: #1d2430; font-variant-numeric: tabular-nums; margin-top: 2px; }}
    .tick .chg {{ font-size: 0.8rem; font-variant-numeric: tabular-nums; }}
    .tick .flat {{ color: {MUTED}; }}
    .asof {{ font-size: 0.75rem; color: #7a8494; margin-bottom: 4px; }}

    .brief {{ border-left: 3px solid {NAVY}; padding: 2px 0 2px 16px; margin: 0 0 14px 0; }}
    .brief .tag {{ font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase; color: {NAVY}; font-weight: 700; }}
    .brief p {{ margin: 2px 0 0 0; color: #2b2f36; font-size: 0.98rem; line-height: 1.5; }}

    .pill {{ display: inline-block; padding: 1px 9px; border-radius: 12px; font-size: 0.78rem; font-weight: 600; }}

    /* Section cards */
    div[class*="st-key-card_"] {{
        background: #ffffff; border: 1px solid {GRID}; border-top: 3px solid {NAVY};
        border-radius: 8px; padding: 18px 18px 8px 18px; height: 100%;
    }}
    .card-kicker {{ font-size: 0.7rem; letter-spacing: 0.12em; text-transform: uppercase; color: {MUTED}; font-weight: 600; }}
    .card-title {{ font-size: 1.2rem; font-weight: 700; color: #14304d; margin: 2px 0 6px 0; }}
    .card-stat {{ font-size: 1.5rem; font-weight: 600; font-variant-numeric: tabular-nums; margin: 4px 0 0 0; }}
    .card-stat-label {{ font-size: 0.78rem; color: {MUTED}; margin-bottom: 8px; }}
    .card-body {{ font-size: 0.9rem; color: #4a5563; line-height: 1.45; min-height: 3.9em; }}
    div[class*="st-key-card_"] a[data-testid="stPageLink-NavLink"] p {{ color: {NAVY}; font-weight: 600; }}

    @media (max-width: 900px) {{
        .ticker {{ grid-template-columns: repeat(4, 1fr); }}
        .tick:nth-child(4) {{ border-right: none; }}
        .tick:nth-child(-n+4) {{ border-bottom: 1px solid {GRID}; }}
    }}
    @media (max-width: 640px) {{
        .hero {{ padding: 26px 20px 24px 20px; border-radius: 8px; }}
        .hero h1 {{ font-size: 1.9rem !important; }}
        .hero p {{ font-size: 0.95rem; }}
        .ticker {{ grid-template-columns: repeat(2, 1fr); }}
        .tick {{ padding: 10px 12px; border-bottom: 1px solid {GRID}; }}
        .tick:nth-child(4) {{ border-right: 1px solid {GRID}; }}
        .tick:nth-child(even) {{ border-right: none; }}
        .tick:nth-last-child(-n+2) {{ border-bottom: none; }}
        .card-body {{ min-height: 0; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=3600)
def get_data():
    prices, fred = load_saved_data()
    price_chg = calculate_changes(prices, "percent") if not prices.empty else pd.DataFrame()
    fred_chg = calculate_changes(fred, "points") if not fred.empty else pd.DataFrame()
    return prices, fred, price_chg, fred_chg


prices, fred, price_chg, fred_chg = get_data()

if prices.empty or fred.empty:
    st.markdown(
        '<div class="hero"><div class="eyebrow">Weekly market &amp; credit recap</div>'
        "<h1>Market &amp; Credit Pulse</h1><p>No data yet. Run <code>python data.py</code> in the project folder, "
        "then refresh.</p></div>",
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


week_end = max(prices.dropna(how="all").index.max(), fred[["DGS10"]].dropna().index.max())
week_label = f"{week_end:%B} {week_end.day}, {week_end.year}"

# --------------------------------------------------------------------------
# Banner
# --------------------------------------------------------------------------

st.markdown(
    f"""
    <div class="hero">
      <div class="eyebrow">Weekly recap &nbsp;·&nbsp; Week ending {week_label}</div>
      <h1>Market &amp; Credit Pulse</h1>
      <p>What moved in stocks, interest rates and credit markets this week, and why it matters,
      explained in plain English by a finance student.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Key numbers strip
# --------------------------------------------------------------------------

TICKS = [
    # (label, table, key, value format, change kind)
    ("S&P 500", "p", "^GSPC", "{:,.0f}", "pct"),
    ("Nasdaq", "p", "^IXIC", "{:,.0f}", "pct"),
    ("Dow Jones", "p", "^DJI", "{:,.0f}", "pct"),
    ("VIX", "p", "^VIX", "{:.2f}", "pct_inverse"),
    ("10-Yr Treasury", "f", "DGS10", "{:.2f}%", "pp"),
    ("2-Yr Treasury", "f", "DGS2", "{:.2f}%", "pp"),
    ("HY Spread", "f", "BAMLH0A0HYM2", "{:.2f}%", "pp_inverse"),
    ("WTI Oil", "p", "CL=F", "${:,.2f}", "pct"),
]

cells = []
for label, which, key, fmt, kind in TICKS:
    table = price_chg if which == "p" else fred_chg
    value, change = latest(table, key), weekly(table, key)
    if value is None:
        continue
    if change is None or pd.isna(change):
        chg_html = '<span class="flat">–</span>'
    else:
        up = change >= 0
        if kind == "pp":  # yields: up or down isn't simply good or bad
            color = MUTED
        elif kind.endswith("inverse"):  # VIX and spreads: up means more stress
            color = RED if up else GREEN
        else:
            color = GREEN if up else RED
        text = f"{change:+.2f} pp" if kind.startswith("pp") else f"{change:+.2f}%"
        arrow = "▲" if change >= 0 else "▼"
        chg_html = f'<span class="chg" style="color:{color}">{arrow} {text}</span>'
    cells.append(
        f'<div class="tick"><div class="name">{label}</div>'
        f'<div class="val">{fmt.format(value)}</div>{chg_html}</div>'
    )

st.markdown(f'<div class="ticker">{"".join(cells)}</div>', unsafe_allow_html=True)
st.markdown(f'<div class="asof">Weekly change. Data as of {week_label}.</div>', unsafe_allow_html=True)

# --------------------------------------------------------------------------
# The week in brief (written from the numbers)
# --------------------------------------------------------------------------

sp_w = weekly(price_chg, "^GSPC")
sector_moves = {name: weekly(price_chg, t) for t, name in SECTORS.items() if weekly(price_chg, t) is not None}
best = max(sector_moves, key=sector_moves.get) if sector_moves else None
worst = min(sector_moves, key=sector_moves.get) if sector_moves else None

ten, ten_w = latest(fred_chg, "DGS10"), weekly(fred_chg, "DGS10")
curve = latest(fred_chg, "T10Y2Y")
hy, hy_w = latest(fred_chg, "BAMLH0A0HYM2"), weekly(fred_chg, "BAMLH0A0HYM2")
ig_w = weekly(fred_chg, "BAMLC0A0CM")

hy_hist = fred["BAMLH0A0HYM2"].dropna()
hy_hist = hy_hist[hy_hist.index >= hy_hist.index.max() - pd.DateOffset(years=5)]
pctile = (hy_hist <= hy_hist.iloc[-1]).mean() * 100
if pctile < 25:
    stress, stress_color, stress_bg = "Low", GREEN, "#e8f3ea"
elif pctile <= 75:
    stress, stress_color, stress_bg = "Normal", "#8a5a00", "#fbf1dc"
else:
    stress, stress_color, stress_bg = "Elevated", RED, "#fbe9e9"

stocks_text = f"The S&P 500 {pct_word(sp_w)} {abs(sp_w):.1f}% this week."
if best and worst:
    stocks_text += (
        f" {best} led the sectors ({sector_moves[best]:+.1f}%), while {worst} lagged ({sector_moves[worst]:+.1f}%)."
    )

rates_text = (
    f"The 10-year Treasury yield {pct_word(ten_w)} {abs(ten_w):.2f} percentage points to {ten:.2f}%. "
    + (
        f"The yield curve sits at {curve:+.2f} pp, so long-term rates are still above short-term ones."
        if curve >= 0
        else f"The yield curve is inverted at {curve:+.2f} pp, meaning short-term rates are above long-term ones."
    )
)

spread_dir = "widened" if hy_w > 0 else "tightened"
credit_text = (
    f"High-yield spreads {spread_dir} {abs(hy_w):.2f} pp to {hy:.2f}%, and investment-grade spreads moved "
    f"{ig_w:+.2f} pp. Credit stress reads "
    f'<span class="pill" style="color:{stress_color};background:{stress_bg}">{stress}</span> '
    f"(HY spread at the {pctile:.0f}th percentile of its recent history)."
)

section_html = '<div class="section-title">The week in brief</div>'
brief_html = "".join(
    f'<div class="brief"><div class="tag">{tag}</div><p>{text}</p></div>'
    for tag, text in [("Stocks", stocks_text), ("Rates", rates_text), ("Credit", credit_text)]
)
st.markdown(section_html + brief_html, unsafe_allow_html=True)

# --------------------------------------------------------------------------
# Section cards
# --------------------------------------------------------------------------

st.markdown('<div class="section-title">Explore this week\'s research</div>', unsafe_allow_html=True)

CARDS = [
    (
        "card_eq", "Markets", "Equities",
        f'<span style="color:{GREEN if sp_w >= 0 else RED}">{sp_w:+.2f}%</span>', "S&P 500, week",
        "Index and sector performance, the week's top news by sector, and AI summaries for students.",
        "views/1_Equities.py", "Read the equities recap",
    ),
    (
        "card_rc", "Fixed income", "Rates & Credit",
        f'<span style="color:{stress_color}">{stress}</span>', "Credit stress gauge",
        "Treasury yields, the yield curve, corporate credit spreads, bank stocks and lending standards.",
        "views/2_Rates_&_Credit.py", "Read the rates & credit recap",
    ),
    (
        "card_cm", "Analysis", "Commentary",
        '<span style="color:#14304d">Weekly</span>', "My take on the numbers",
        "What happened, why it matters, and what I'm watching next week.",
        "views/3_Commentary.py", "Read the commentary",
    ),
]

cols = st.columns(len(CARDS), gap="medium")
for col, (key, kicker, title, stat, stat_label, body, target, link) in zip(cols, CARDS):
    with col:
        with st.container(key=key):
            st.markdown(
                f'<div class="card-kicker">{kicker}</div><div class="card-title">{title}</div>'
                f'<div class="card-stat">{stat}</div><div class="card-stat-label">{stat_label}</div>'
                f'<div class="card-body">{body}</div>',
                unsafe_allow_html=True,
            )
            st.page_link(target, label=f"{link} →")

