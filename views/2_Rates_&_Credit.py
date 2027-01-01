import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data import SPREAD_LINKS, calculate_changes, corporate_spread, data_version, junk_stress, load_credit, load_saved_data, rates_asof, series_date, stock_date
from style import (
    AMBER, CHART_CONFIG, CHART_LAYOUT, GREEN, GRID, INK, MUTED, NAVY, RED, RULE, SERIF,
    apply_style, explain, key_points_box, page_header, pct_cell, section,
)
from keypoints import key_points
from news import news_section

st.set_page_config(page_title="Rates & Credit | Market & Credit Pulse", page_icon="🏦", layout="wide")
apply_style()

# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------


@st.cache_data(ttl=3600)
def get_data(version: tuple) -> tuple[pd.DataFrame, pd.DataFrame]:
    return load_saved_data(refresh=False)


@st.cache_data(ttl=3600)
def get_credit(version: tuple) -> pd.DataFrame:
    return load_credit()


_version = data_version()
prices, fred = get_data(_version)
credit = get_credit(_version)
stress = junk_stress(credit)
if fred.empty:
    st.title("Rates & Credit")
    get_data.clear()  # don't keep an empty result for an hour
    st.warning("Market data couldn't load just now. Please refresh this page in a minute.")
    st.stop()

fred_changes = calculate_changes(fred, "points")
latest_date = fred[["DGS2", "DGS10"]].dropna(how="all").index.max()
if pd.isna(latest_date):  # both yields missing: use the newest date of anything else
    latest_date = fred.dropna(how="all").index.max()


def series(name: str) -> pd.Series:
    return fred[name].dropna() if name in fred else pd.Series(dtype=float)


# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------

# Full-width header like the other pages; the credit conditions summary sits
# right under it as a full-width panel, the way market pages lead with a
# summary before the data.
page_header(
    "Rates & Credit",
    f"Past week through {latest_date:%B} {latest_date.day}, {latest_date.year}",
    "Rates and credit conditions",
    f"{rates_asof(fred)}.",
)

# --------------------------------------------------------------------------
# 0. Credit conditions today: a short summary built from the latest data, so
#    it changes on its own whenever the data refreshes (FRED daily, prices
#    after each close). Plain rules, no AI, so every word traces to a number.
# --------------------------------------------------------------------------

def _change(s: pd.Series, days: int):
    """Percent change since the last value on or before `days` earlier."""
    s = s.dropna()
    if s.empty:
        return None
    before = s[s.index <= s.index[-1] - pd.Timedelta(days=days)]
    return None if before.empty else (s.iloc[-1] / before.iloc[-1] - 1) * 100


def credit_conditions() -> tuple[str, str, list[str]] | None:
    # Uses only data the site may show: the Fed's bank survey, the New York
    # Fed's junk bond stress index and ETF prices.
    # Credit spreads belong to ICE, so they are linked, not used here.
    sloos = series("DRTSCILM")
    fund_w = {t: _change(prices[t], 7) if t in prices else None for t in ("HYG", "LQD", "KRE")}
    kre_w = fund_w["KRE"]
    if sloos.empty and kre_w is None:
        return None

    # Each signal counts toward tighter (+1) or easier (-1) conditions.
    score = 0
    score += 1 if not sloos.empty and sloos.iloc[-1] > 0 else (-1 if not sloos.empty and sloos.iloc[-1] < 0 else 0)
    score += 1 if kre_w is not None and kre_w < -3 else (-1 if kre_w is not None and kre_w > 3 else 0)
    if stress:
        score += 1 if stress["pct"] > 75 else (-1 if stress["pct"] < 25 else 0)
        score += 1 if stress["change"] >= 0.05 else (-1 if stress["change"] <= -0.05 else 0)
    if score >= 3:
        verdict, color = "Tightening", RED
    elif score >= 1:
        verdict, color = "Leaning tighter", AMBER
    elif score <= -2:
        verdict, color = "Easing", GREEN
    else:
        verdict, color = "Steady", NAVY

    lines = []
    for ticker, label, what in [
        ("HYG", "High yield", "junk bond fund HYG"),
        ("LQD", "Investment grade", "investment-grade bond fund LQD"),
    ]:
        move = fund_w[ticker]
        if move is not None:
            lines.append(f"<b>{label}:</b> The {what} is {'up' if move >= 0 else 'down'} {abs(move):.1f}% on the week.")
    if stress:
        lines.append(
            f"<b>Junk bond stress:</b> The New York Fed's index is {stress['value']:.2f} on a 0-to-1 scale "
            f"(week ending {stress['week']:%B} {stress['week'].day}), as high as or higher than "
            f"{stress['pct']:.0f}% of weeks since {stress['since']}."
        )
    bank_bits = []
    if kre_w is not None:
        bank_bits.append(f"regional bank stocks are {'down' if kre_w < 0 else 'up'} {abs(kre_w):.1f}% on the week")
    if not sloos.empty:
        v = sloos.iloc[-1]
        q = sloos.index[-1]
        bank_bits.append(
            f"a net {abs(v):.0f}% of banks are {'tightening' if v > 0 else 'easing'} business loan standards "
            f"(Q{(q.month - 1) // 3 + 1} {q.year} survey)" if abs(v) >= 0.5 else
            f"banks left business loan standards about unchanged (Q{(q.month - 1) // 3 + 1} {q.year} survey)"
        )
    if bank_bits:
        text = ", and ".join(bank_bits)
        lines.append(f"<b>Banks:</b> {text[0].upper()}{text[1:]}.")
    return verdict, color, lines


_conditions = credit_conditions()
# The panel is filled in after the Fed note below, so the key points can use
# the Fed facts too. It still shows here, right under the header.
key_points_slot = st.empty()

# --------------------------------------------------------------------------
# 1. Metric cards
# --------------------------------------------------------------------------

section("Rates, past week")
# Fed policy decision dates (the second day of each FOMC meeting), from the
# Fed's calendar: federalreserve.gov/monetarypolicy/fomccalendars.htm
# October 2027 is a strategy-only meeting with no decision, so it's left out.
FOMC_DECISIONS = [
    "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09",
    "2027-07-28", "2027-09-15", "2027-11-17", "2028-01-26",
]
# Market expectation for the next decision comes from the newest weekly
# commentary, from a hidden line like this at the bottom of the .md file:
#   <!-- fed-odds: 69% chance of another 25 bp hike | meeting=2027-01-27 |
#        source=CME FedWatch via Reuters | as_of=Dec 11 | url=https://... -->
# So updating the odds is part of writing each Monday's commentary.
def latest_fed_outlook() -> dict | None:
    folder = Path(__file__).resolve().parent.parent / "commentary"
    for path in sorted(folder.glob("*.md"), reverse=True):
        match = re.search(r"<!--\s*fed-odds:(.*?)-->", path.read_text(encoding="utf-8"), flags=re.S)
        if match:
            parts = [p.strip() for p in match.group(1).split("|")]
            outlook = {"text": parts[0]}
            outlook.update(p.split("=", 1) for p in parts[1:] if "=" in p)
            return outlook
    return None


FED_OUTLOOK = latest_fed_outlook()

CARDS = [
    # (FRED id, label, delta color)
    # Yields moving up or down isn't simply good or bad, so they're shown in gray.
    ("FED", "Fed Funds Target", "off"),
    ("DGS2", "2-Year Yield", "off"),
    ("DGS10", "10-Year Yield", "off"),
    ("T10Y2Y", "Yield Curve (10y−2y)", "off"),
]
upper, lower = series("DFEDTARU"), series("DFEDTARL")
has_range = not upper.empty and not lower.empty
# Show only cards that have data, so a missing series never shows "n/a".
CARDS = [c for c in CARDS if c[0] in fred_changes.index or (c[0] == "FED" and (has_range or "DFF" in fred_changes.index))]
cards = st.columns(len(CARDS))
for column, (code, label, delta_color) in zip(cards, CARDS):
    if code == "FED":
        # The Fed sets a range and only moves it at its meetings, so the card
        # shows the whole range with no weekly change.
        if has_range:
            column.metric(label, f"{lower.iloc[-1]:.2f}–{upper.iloc[-1]:.2f}%")
        else:
            column.metric("Fed Funds (effective)", f"{fred_changes.loc['DFF', 'Latest']:.2f}%")
        continue
    row = fred_changes.loc[code]
    weekly = row["Weekly (pp)"]
    column.metric(
        label=label,
        # The yield curve is a gap between two yields, so it's in pp like its change.
        value=f"{row['Latest']:+.2f} pp" if code == "T10Y2Y" else f"{row['Latest']:.2f}%",
        delta=None if pd.isna(weekly) else f"{weekly:+.2f} pp w/w",
        delta_color=delta_color,
    )

# A small note on the Fed: its last move, its next decision, and what markets expect.
parts = []
if has_range:
    moves = upper[upper.diff().fillna(0) != 0]
    if not moves.empty:
        last_move = moves.index[-1]
        step = upper.loc[last_move] - upper[upper.index < last_move].iloc[-1]
        verb = "raised" if step > 0 else "cut"
        parts.append(
            f"Last move: {verb} {abs(step) * 100:.0f} bp, effective {last_move:%B} {last_move.day}, {last_move.year} "
            "(Federal Reserve, via FRED)."
        )
today = pd.Timestamp.now(tz="America/New_York").normalize().tz_localize(None)
upcoming = [pd.Timestamp(d) for d in FOMC_DECISIONS if pd.Timestamp(d) >= today]
if upcoming:
    nxt = upcoming[0]
    parts.append(
        f"Next decision: {nxt:%B} {nxt.day}, {nxt.year} "
        f'(<a href="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm" target="_blank">Fed meeting calendar</a>).'
    )
    if FED_OUTLOOK and FED_OUTLOOK.get("meeting") == f"{nxt:%Y-%m-%d}":
        source = FED_OUTLOOK.get("source", "source")
        if FED_OUTLOOK.get("url"):
            source = f'<a href="{FED_OUTLOOK["url"]}" target="_blank">{source}</a>'
        as_of = f", {FED_OUTLOOK['as_of']}" if FED_OUTLOOK.get("as_of") else ""
        parts.append(f"Futures markets priced about a {FED_OUTLOOK['text']} ({source}{as_of}).")
if parts:
    st.markdown(
        f'<p style="font-size:0.9rem;color:#5b6573;margin:10px 0 0 0"><b>Fed:</b> {" ".join(parts)}</p>',
        unsafe_allow_html=True,
    )

# --------------------------------------------------------------------------
# Key points of the day (top of the page): written by Claude from the facts
# below plus the day's rates and credit headlines, a few times a day at most.
# Falls back to the rule-based credit readings if the AI isn't available.
# --------------------------------------------------------------------------

def _plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


if _conditions:
    verdict, color, lines = _conditions
    facts = [f"The site's credit conditions label today is {verdict}."] + [_plain(l) for l in lines]
    for code, name in [("DGS2", "2-year Treasury yield"), ("DGS10", "10-year Treasury yield")]:
        if code in fred_changes.index:
            r = fred_changes.loc[code]
            if not pd.isna(r["Weekly (pp)"]):
                facts.append(f"{name} {r['Latest']:.2f}%, {r['Weekly (pp)']:+.2f} pp on the week.")
    if "T10Y2Y" in fred_changes.index:
        facts.append(f"Yield curve (10-year minus 2-year) {fred_changes.loc['T10Y2Y', 'Latest']:+.2f} pp.")
    if has_range:
        facts.append(f"Fed funds target range {lower.iloc[-1]:.2f}% to {upper.iloc[-1]:.2f}%.")
    facts += [_plain(p) for p in parts]

    with key_points_slot.container():
        points = key_points("credit", facts, f"{fred.index[-1]:%Y-%m-%d}")
        if points:
            key_points_box(
                "Key points today", points,
                "Written by AI (Claude) from this page's data and the day's rates and credit headlines, "
                "checked so every number matches the data or the linked story. Updates as news and data come in. "
                "The label on the right is the site's own credit read, from four signals: junk bond stress "
                "versus its history, its change over four weeks, the bank lending survey and the weekly move in "
                "regional bank stocks.",
                verdict, color,
            )
        else:
            key_points_box(
                "Credit conditions today",
                [{"label": re.match(r"<b>(.*?):?</b>", l).group(1).rstrip(":"), "html": re.sub(r"^<b>.*?</b>\s*", "", l)}
                 for l in lines],
                "Updates on its own as new data comes in. The label counts four signals: junk bond "
                "stress versus its history, its change over four weeks, the bank lending survey and the weekly move "
                "in regional bank stocks.",
                verdict, color,
            )

# --------------------------------------------------------------------------
# 1b. Latest rates and credit news, with an AI summary and student takeaway
# --------------------------------------------------------------------------

section("Latest rates and credit news")
st.markdown(
    '<div class="news-hint">The newest stories on bonds, credit, banks and interest rates, from the Yahoo Finance '
    "feeds for high-yield, investment-grade and Treasury bond funds and regional banks.</div>",
    unsafe_allow_html=True,
)
news_section(["HYG", "JNK", "LQD", "BKLN", "TLT", "^TNX", "KRE"], "credit markets, interest rates and banks")

# --------------------------------------------------------------------------
# 2. Credit spreads. The chart is calculated from the Treasury's public-domain
#    corporate bond curve. The ICE BofA indexes can't be republished without
#    ICE's written approval, so those are linked, not shown.
# --------------------------------------------------------------------------

def fred_link(key: str, text: str) -> str:
    return f'<a href="{SPREAD_LINKS[key]}" target="_blank" rel="noopener">{text}</a>'


section("Corporate credit spreads, last 5 years")
spread = corporate_spread(fred)
if spread.empty:
    st.info("Corporate spread data couldn't load just now.")
else:
    broad = credit["FED_SPREAD"].dropna() if "FED_SPREAD" in credit else pd.Series(dtype=float)
    broad = broad[broad.index >= spread.index[0]]
    now, when = spread.iloc[-1], spread.index[-1]
    text = f"<b>Rated A or better: {now:.2f} pp in {when:%B %Y}</b>"
    if len(spread) > 1:
        step = now - spread.iloc[-2]
        text += (f", unchanged from {spread.index[-2]:%B}" if abs(step) < 0.005 else
                 f", {'wider' if step > 0 else 'narrower'} than {spread.index[-2]:%B}'s {spread.iloc[-2]:.2f} pp")
    text += "."
    if len(broad) > 1:
        text += (f" <b>Broad corporate: {broad.iloc[-1]:.2f} pp in {broad.index[-1]:%B %Y}</b>, "
                 f"from {broad.iloc[-2]:.2f} pp in {broad.index[-2]:%B}.")
    st.markdown(f'<p style="font-size:1rem;margin:2px 0 6px 0">{text}</p>', unsafe_allow_html=True)
    spread_chart = go.Figure()
    for s, name, color in [(broad, "Broad corporate", RED), (spread, "Rated A or better", NAVY)]:
        if not s.empty:
            spread_chart.add_trace(go.Scatter(
                x=s.index, y=s.values, name=name, mode="lines", line=dict(color=color, width=2),
                hovertemplate=name + ": %{y:.2f} pp<extra></extra>",
            ))
    spread_chart.update_layout(
        **{**CHART_LAYOUT, "margin": dict(l=0, r=8, t=30, b=4)},  # room for the legend on top
        height=320,
        showlegend=True,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        xaxis=dict(showgrid=False, tickformat="%Y", nticks=6, fixedrange=True),
        yaxis=dict(gridcolor=GRID, ticksuffix=" pp", rangemode="tozero", fixedrange=True, automargin=True),
    )
    st.plotly_chart(spread_chart, use_container_width=True, config=CHART_CONFIG)
    explain(
        "A spread is the extra yield companies pay over Treasuries to borrow. When it widens, investors are "
        "demanding more pay for the risk of default. Both lines are monthly. The broad line is the Federal Reserve's "
        "own spread for a large sample of U.S. nonfinancial companies. The other compares 10-year bonds rated A or "
        "better with the 10-year Treasury, calculated from U.S. Treasury and Federal Reserve data via FRED."
    )
st.markdown(
    f'<p style="font-size:1rem;margin:14px 0 6px 0">For daily spreads, see FRED: '
    f'{fred_link("IG", "investment-grade spread")} and {fred_link("HY", "high-yield spread")}.</p>',
    unsafe_allow_html=True,
)
explain(
    "The FRED spreads linked above belong to ICE, which doesn't allow other sites to republish them."
)

# --------------------------------------------------------------------------
# 3. Yield curve, last 5 years, inversions shaded
# --------------------------------------------------------------------------

section("Yield curve (10-year minus 2-year), last 5 years")
curve = series("T10Y2Y")
curve = curve[curve.index >= latest_date - pd.DateOffset(years=5)]

curve_chart = go.Figure()
# Red shading wherever the curve was below zero (inverted).
curve_chart.add_trace(go.Scatter(
    x=curve.index, y=curve.clip(upper=0).values, mode="lines", line=dict(width=0),
    fill="tozeroy", fillcolor="rgba(198, 40, 40, 0.18)", hoverinfo="skip", name="Inverted",
))
curve_chart.add_trace(go.Scatter(
    x=curve.index, y=curve.values, mode="lines", line=dict(color=NAVY, width=2),
    hovertemplate="%{x|%b %d, %Y}: %{y:+.2f} pp<extra></extra>", name="10y − 2y",
))
curve_chart.add_hline(y=0, line=dict(color="#9aa3b0", width=1))
inverted = curve[curve < 0]
if not inverted.empty:
    middle = inverted.index[len(inverted) // 2]
    curve_chart.add_annotation(
        x=middle, y=inverted.min(), text="Inverted", showarrow=False,
        yshift=-12, font=dict(color=RED, size=12),
    )
curve_chart.update_layout(
    **CHART_LAYOUT,
    height=320,
    showlegend=False,
    hovermode="x",
    xaxis=dict(showgrid=False, tickformat="%Y", nticks=6, fixedrange=True),
    yaxis=dict(gridcolor=GRID, ticksuffix=" pp", zeroline=False, fixedrange=True, automargin=True),
)
st.plotly_chart(curve_chart, use_container_width=True, config=CHART_CONFIG)
explain(
    "Normally long-term rates are higher than short-term rates. When the curve dips below zero "
    "(shaded red), it has often come before a recession."
)

# --------------------------------------------------------------------------
# 4. Junk bond stress: the New York Fed's CMDI, high-yield part
# --------------------------------------------------------------------------

section("Junk bond stress gauge")
if not stress:
    st.info("Junk bond stress data couldn't load just now.")
else:
    pct = stress["pct"]
    if pct < 25:
        level, level_color = f"Low vs. history since {stress['since']}", GREEN
    elif pct <= 75:
        level, level_color = f"Normal vs. history since {stress['since']}", AMBER
    else:
        level, level_color = f"High vs. history since {stress['since']}", RED
    gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=pct,
        number=dict(suffix="%", font=dict(size=34, color=level_color), valueformat=".0f"),
        gauge=dict(
            axis=dict(range=[0, 100], tickvals=[0, 25, 50, 75, 100], tickfont=dict(size=11)),
            bar=dict(color="#2b2f36", thickness=0.25),
            steps=[
                dict(range=[0, 25], color="rgba(46, 125, 50, 0.25)"),
                dict(range=[25, 75], color="rgba(183, 121, 31, 0.22)"),
                dict(range=[75, 100], color="rgba(198, 40, 40, 0.25)"),
            ],
            borderwidth=0,
        ),
        title=dict(text=f"<b style='color:{level_color}'>{level}</b>", font=dict(size=18)),
        domain=dict(x=[0, 1], y=[0, 1]),
    ))
    gauge.update_layout(**{**CHART_LAYOUT, "margin": dict(l=20, r=20, t=50, b=14)}, height=250)
    st.plotly_chart(gauge, use_container_width=True, config=CHART_CONFIG)

    stress_chart = go.Figure()
    for column, name, color in [("CMDI_HY", "High yield (junk)", RED), ("CMDI_IG", "Investment grade", NAVY)]:
        s = credit[column].dropna()
        s = s[s.index >= s.index[-1] - pd.DateOffset(years=5)]
        stress_chart.add_trace(go.Scatter(
            x=s.index, y=s.values, name=name, mode="lines", line=dict(color=color, width=2),
            hovertemplate=name + ": %{y:.2f}<extra></extra>",
        ))
    stress_chart.update_layout(
        **{**CHART_LAYOUT, "margin": dict(l=0, r=8, t=30, b=4)},
        height=280,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        xaxis=dict(showgrid=False, tickformat="%Y", nticks=6, fixedrange=True),
        yaxis=dict(gridcolor=GRID, tickformat=".1f", rangemode="tozero", fixedrange=True, automargin=True),
    )
    st.markdown('<p style="font-size:0.9rem;margin:8px 0 0 0"><b>Corporate bond stress, last 5 years</b></p>',
                unsafe_allow_html=True)
    st.plotly_chart(stress_chart, use_container_width=True, config=CHART_CONFIG)
    explain(
        f"The New York Fed scores how badly corporate bond markets are working, from 0 (calm) to 1 (severe distress). "
        f"The junk bond score was {stress['value']:.2f} for the week ending {stress['week']:%B} {stress['week'].day}, "
        f"and the gauge shows the share of weeks since {stress['since']} at or below that. It's a stress score, not a "
        "spread. Scores are weekly but published once a month, so the latest can be several weeks old."
    )
    st.markdown(
        '<p class="source-note">Source: Federal Reserve Bank of New York, Corporate Bond Market Distress Index Report, '
        '<a href="https://www.newyorkfed.org/research/policy/cmdi" target="_blank" rel="noopener">'
        "newyorkfed.org/research/policy/cmdi</a>. The percentile is this site's own calculation. "
        f"© {stress['week'].year} Federal Reserve Bank of New York. Content from the New York Fed subject to the "
        '<a href="https://www.newyorkfed.org/privacy/termsofuse" target="_blank" rel="noopener">Terms of Use</a> '
        "at newyorkfed.org. The index is not an official estimate of the New York Fed.</p>",
        unsafe_allow_html=True,
    )

# --------------------------------------------------------------------------
# 4b. High yield by credit rating
# --------------------------------------------------------------------------

section("High yield by credit rating")
# (key in SPREAD_LINKS, label, plain-English note on what the rating means)
RATINGS = [
    ("BB", "BB (strongest junk)",
     "One step below investment grade. Usually established companies with more debt than "
     "top-rated firms, but a solid ability to pay. Defaults are uncommon."),
    ("B", "Single-B",
     "Can pay today, but more exposed to a slowdown or a bad year. Defaults are more common "
     "than for BB, especially in recessions."),
    ("CCC", "CCC & lower (weakest)",
     "Companies at real risk of missing payments, some already struggling. Investors demand "
     "much higher pay, and this group usually feels credit stress first."),
]
for column, (code, label, meaning) in zip(st.columns(len(RATINGS)), RATINGS):
    column.markdown(
        f'<p style="margin:0 2px"><b>{label}</b></p>'
        f'<p class="rating-note" style="font-size:0.85rem;color:#5b6573;line-height:1.4;margin:6px 2px 6px 2px">{meaning}</p>'
        f'<p style="font-size:0.85rem;margin:0 2px 1rem 2px">{fred_link(code, "See the spread on FRED")}</p>',
        unsafe_allow_html=True,
    )
explain(
    "Ratings come from agencies like S&P and Moody's. BB and below is called high yield or junk. "
    "The lower the rating, the higher the chance of default, so the bigger the spread investors demand. "
    "Credit stress usually shows up first in the weakest borrowers, so a CCC spread widening faster than BB "
    "is an early warning sign."
)

# --------------------------------------------------------------------------
# 5. Bond and bank ETFs
# --------------------------------------------------------------------------

section("Bond and bank ETFs")
ETFS = {
    "LQD": "Investment-grade bonds",
    "HYG": "High-yield bonds",
    "KRE": "Regional banks",
    "KBE": "Banks",
}
if prices.empty:
    st.info("Price data couldn't load just now. Please refresh this page in a minute.")
else:
    etf_date = stock_date(prices)
    fred_last = series_date(fred, ["DGS2", "DGS10"])
    ahead = fred_last is not None and etf_date > fred_last
    st.markdown(
        f'<p style="font-size:0.85rem;color:#5b6573;margin:-4px 0 6px 0">ETF prices through the '
        f"{etf_date:%B} {etf_date.day} close"
        + (" (stock prices are a day or more ahead of the latest FRED rates above)" if ahead else "")
        + ".</p>",
        unsafe_allow_html=True,
    )
    etf_changes = calculate_changes(prices, "percent")
    rows_html = ""
    for ticker, name in ETFS.items():
        if ticker not in etf_changes.index:
            continue
        row = etf_changes.loc[ticker]
        rows_html += (
            f'<tr><td>{ticker}<span class="sub">{name}</span></td>'
            f'<td class="hide-mobile">{row["Latest"]:,.2f}</td>'
            f"{pct_cell(row['Weekly (%)'])}{pct_cell(row['Monthly (%)'])}{pct_cell(row['YTD (%)'])}</tr>"
        )
    st.markdown(
        f"""
        <table class="perf-table">
          <thead><tr><th>ETF</th><th class="hide-mobile">Last</th><th>1 Wk</th><th>1 Mo</th><th>YTD</th></tr></thead>
          <tbody>{rows_html}</tbody>
        </table>
        """,
        unsafe_allow_html=True,
    )
    explain(
        "Bond ETF prices fall when yields or spreads rise. Bank stocks are a quick read on how "
        "markets feel about lending and loan losses."
    )

# --------------------------------------------------------------------------
# 6. Senior Loan Officer Survey
# --------------------------------------------------------------------------

section("Banks tightening business loan standards (Senior Loan Officer Survey)")
sloos = series("DRTSCILM")
if sloos.empty:
    st.info("No survey data yet.")
else:
    labels = [f"{d.year} Q{(d.month - 1) // 3 + 1}" for d in sloos.index]
    survey_chart = go.Figure(go.Bar(
        x=labels,
        y=sloos.values,
        marker_color=[RED if v > 0 else GREEN for v in sloos.values],
        text=[f"{v:+.0f}" for v in sloos.values],
        textposition="outside",
        textfont=dict(size=11),
        cliponaxis=False,
        hovertemplate="%{x}: %{y:+.1f}% net tightening<extra></extra>",
    ))
    survey_chart.update_layout(
        **CHART_LAYOUT,
        height=320,
        showlegend=False,
        bargap=0.25,
        xaxis=dict(showgrid=False, tickangle=-45, fixedrange=True, nticks=12),
        yaxis=dict(
            gridcolor=GRID, ticksuffix="%", zeroline=True, zerolinecolor="#9aa3b0",
            fixedrange=True, automargin=True,
            range=[min(0, sloos.min()) * 1.2 - 5, max(0, sloos.max()) * 1.15 + 5],
        ),
    )
    st.plotly_chart(survey_chart, use_container_width=True, config=CHART_CONFIG)
    explain(
        "The share of banks making it harder for businesses to borrow, minus those making it easier. "
        "Red bars mean credit is getting tighter; green means it's loosening."
    )

st.markdown(
    f'<p class="source-note">Source: Board of Governors of the Federal Reserve System (Treasury yields, '
    f"fed funds target range, Senior Loan Officer Survey) Federal Reserve Bank of St. Louis (yield curve) and U.S. Department of the Treasury (high-quality corporate bond yields), retrieved from FRED; Board of Governors (broad corporate spread: Favara, Gilchrist, Lewis and Zakrajšek, FEDS Notes, 2016, updated monthly); Federal Reserve Bank of New York (bond market stress); Federal Reserve FOMC "
    f"meeting calendar; CME FedWatch odds as reported by Reuters; credit spreads are ICE BofA indexes, linked on FRED and not shown here; ETF prices from Yahoo Finance. Data as of "
    f"{latest_date:%Y-%m-%d} for Treasury yields"
    + (f", {stock_date(prices):%Y-%m-%d} close for ETF prices" if not prices.empty else "")
    + ". Weekly change is in percentage points (pp). Not investment advice.</p>",
    unsafe_allow_html=True,
)
