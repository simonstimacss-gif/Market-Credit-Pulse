import html
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

from data import calculate_changes, data_version, load_saved_data, stock_date
from keypoints import key_points, news_tone
from style import INK, MUTED as _MUTED, RULE, SERIF, apply_style, key_points_box, page_header
from summaries import summarize_stories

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

apply_style()  # the site-wide look: cards, section heads, tables

st.markdown(
    f"""
    <style>
    .chart-hint {{ font-size: 0.78rem; color: #7a8494; margin: -6px 0 4px 0; }}

    /* News section */
    #sector-news {{ scroll-margin-top: 70px; }}  /* keep the heading clear of the top bar */
    .news-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 12px; flex-wrap: wrap; }}
    .news-head a {{ font-size: 0.85rem; color: {NAVY}; text-decoration: none; }}
    .news-card {{
        display: flex; gap: 14px; padding: 14px 0; border-bottom: 1px solid {RULE}; align-items: flex-start;
    }}
    .news-card:last-child {{ border-bottom: none; }}
    .news-card img {{ width: 120px; height: 84px; object-fit: cover; border-radius: 0; flex-shrink: 0; }}
    .news-title {{ font-family: {SERIF}; font-size: 1.06rem; font-weight: 700; line-height: 1.3;
                   font-variant-numeric: lining-nums; }}
    .news-title a {{ color: {INK}; text-decoration: none; }}
    .news-title a:hover {{ color: {NAVY}; text-decoration: underline; }}
    .news-meta {{ font-size: 0.78rem; color: #7a8494; margin: 3px 0 4px 0; }}
    .news-summary {{ font-size: 0.88rem; color: #3d4652; line-height: 1.45; }}
    .takeaway {{
        margin-top: 8px; padding: 8px 10px; background: #f7f7f5; border-left: 2px solid {INK};
        border-radius: 0; font-size: 0.86rem; color: {INK}; line-height: 1.4;
    }}
    .takeaway-label {{
        display: block; font-size: 0.68rem; font-weight: 700; letter-spacing: 0.05em;
        text-transform: uppercase; color: {NAVY}; margin-bottom: 2px;
    }}
    .ai-tag {{
        display: inline-block; font-size: 0.66rem; font-weight: 600; letter-spacing: 0.05em;
        color: {NAVY}; background: transparent; border: 1px solid {NAVY}; border-radius: 0; padding: 0 4px; margin-right: 6px;
        vertical-align: 1px;
    }}

    /* ---------- Phones ---------- */
    @media (max-width: 640px) {{
        .perf-table .last {{ display: none; }}

        .news-card img {{ width: 84px; height: 64px; }}
        .news-title {{ font-size: 0.92rem; }}
        .news-summary {{ font-size: 0.84rem; }}
        /* Yahoo's own blurbs can be long; AI summaries are already short */
        .news-summary.blurb {{
            display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden;
        }}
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
def get_prices(version: tuple) -> pd.DataFrame:
    prices, _ = load_saved_data(refresh=False)
    return prices


prices = get_prices(data_version())
if prices.empty:
    st.title("Equities")
    get_prices.clear()  # don't keep an empty result for an hour
    st.warning("Market data couldn't load just now. Please refresh this page in a minute.")
    st.stop()

changes = calculate_changes(prices, "percent")
week_ending = stock_date(prices)  # the S&P 500's last completed close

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

SECTOR_FULL_NAMES = {
    "XLK": "Technology",
    "XLF": "Financials",
    "XLV": "Health Care",
    "XLE": "Energy",
    "XLY": "Consumer Discretionary",
    "XLP": "Consumer Staples",
    "XLI": "Industrials",
    "XLU": "Utilities",
    "XLB": "Materials",
    "XLRE": "Real Estate",
    "XLC": "Communication Services",
}

# Yahoo has only a few stories a week on each sector ETF, so we also pull news
# on the sector's biggest companies. (Largest holdings as of late 2026; update
# occasionally.)
SECTOR_NEWS_TICKERS = {
    "XLK": ["XLK", "NVDA", "AAPL", "MSFT"],
    "XLF": ["XLF", "JPM", "BRK-B", "V"],
    "XLV": ["XLV", "LLY", "UNH", "JNJ"],
    "XLE": ["XLE", "XOM", "CVX", "COP"],
    "XLY": ["XLY", "AMZN", "TSLA", "HD"],
    "XLP": ["XLP", "COST", "WMT", "PG"],
    "XLI": ["XLI", "GE", "CAT", "RTX"],
    "XLU": ["XLU", "NEE", "SO", "DUK"],
    "XLB": ["XLB", "LIN", "SHW", "FCX"],
    "XLRE": ["XLRE", "PLD", "AMT", "EQIX"],
    "XLC": ["XLC", "META", "GOOGL", "NFLX"],
}


def _fetch_raw_news(ticker: str) -> list:
    try:
        return yf.Ticker(ticker).get_news(count=40) or []
    except Exception:
        return []


@st.cache_data(ttl=60 * 60 * 26, show_spinner=False)
def get_news(tickers: tuple[str, ...], day: str, days: int = 7, limit: int = 8) -> list[dict]:
    """
    The past 7 days of headlines for a sector from Yahoo Finance, combining the news
    feeds of the sector ETF and its biggest companies.

    Refreshed once a day: `day` is today's date, so the cached list is reused
    all day and a new one is fetched the next day. Because the headlines only
    change daily, each sector needs at most one AI summary batch per day
    (11 sectors x about 0.4 cents = under 5 cents, inside the 10-cent cap).

    Yahoo's feed lists the newest stories first; it doesn't rank them by
    popularity. We keep free stories from the last `days` days, drop
    duplicates, and return the newest `limit` of them.
    """
    with ThreadPoolExecutor(max_workers=len(tickers)) as pool:
        raw = [item for feed in pool.map(_fetch_raw_news, tickers) for item in feed]

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    seen_titles = set()
    seen_blurbs = set()
    stories = []
    for item in raw:
        content = item.get("content") or {}
        title = (content.get("title") or "").strip()
        url = (content.get("clickThroughUrl") or content.get("canonicalUrl") or {}).get("url")
        if not title or not url or title in seen_titles:
            continue
        if ((content.get("finance") or {}).get("premiumFinance") or {}).get("isPremiumNews"):
            continue  # skip paywalled Yahoo Finance Plus stories
        try:
            published = datetime.fromisoformat(content.get("pubDate", "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if published < cutoff:
            continue

        thumbnail = None
        resolutions = (content.get("thumbnail") or {}).get("resolutions") or []
        small = [r for r in resolutions if r.get("tag") == "170x128"]
        if small or resolutions:
            thumbnail = (small or resolutions)[0].get("url")

        blurb = (content.get("summary") or "").strip()
        if blurb and blurb[:120] in seen_blurbs:
            continue  # same story syndicated under a different headline
        seen_blurbs.add(blurb[:120])
        seen_titles.add(title)
        stories.append({
            "title": title,
            "url": url,
            "summary": (content.get("summary") or "").strip(),
            "provider": (content.get("provider") or {}).get("displayName", ""),
            "published": published,
            "thumbnail": thumbnail,
        })

    stories.sort(key=lambda s: s["published"], reverse=True)
    return stories[:limit]


def time_ago(moment: datetime) -> str:
    minutes = int((datetime.now(timezone.utc) - moment).total_seconds() // 60)
    if minutes < 60:
        return f"{max(minutes, 1)}m ago"
    if minutes < 60 * 24:
        return f"{minutes // 60}h ago"
    return f"{minutes // (60 * 24)}d ago"


def stories_key(stories: list[dict]) -> list[tuple]:
    """A hashable copy of the stories, so Streamlit can cache by it."""
    return [(s["url"], s["title"], s["provider"], s["summary"]) for s in stories]


def get_ai_summaries(story_tuples: tuple, asset_name: str) -> tuple[dict, str | None]:
    # No Streamlit cache needed: summarize_stories saves every summary to
    # data/summaries.json, so each article is only ever sent to Claude once.
    stories = [{"url": u, "title": t, "provider": p, "summary": b} for u, t, p, b in story_tuples]
    return summarize_stories(stories, asset_name)


# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------

page_header(
    "Equities",
    f"Past week through {week_ending:%B} {week_ending.day}, {week_ending.year}",
    "Indexes, sectors and news",
)


# --------------------------------------------------------------------------
# Key points of the day: written by Claude from the facts below plus the
# day's market headlines, a few times a day at most. Hidden if the AI isn't
# available, since the cards right below already show the numbers.
# --------------------------------------------------------------------------

def _day_change(ticker: str):
    s = prices[ticker].dropna() if ticker in prices else pd.Series(dtype=float)
    return (s.iloc[-1] / s.iloc[-2] - 1) * 100 if len(s) > 1 else None


facts = []
for t in INDEXES + ["^VIX", "CL=F", "GC=F", "DX-Y.NYB"]:
    if t not in changes.index:
        continue
    r, d = changes.loc[t], _day_change(t)
    bits = [f"{SHORT_NAMES[t]} at {r['Latest']:,.2f}"]
    if d is not None:
        bits.append(f"{d:+.2f}% on the day")
    if not pd.isna(r["Weekly (%)"]):
        bits.append(f"{r['Weekly (%)']:+.2f}% on the week")
    if not pd.isna(r["YTD (%)"]):
        bits.append(f"{r['YTD (%)']:+.2f}% year to date")
    facts.append(", ".join(bits) + ".")
_sector_week = {SECTOR_FULL_NAMES[t]: changes.loc[t, "Weekly (%)"] for t in SECTORS if t in changes.index}
_sector_week = {k: v for k, v in _sector_week.items() if not pd.isna(v)}
if _sector_week:
    facts.append("Sector moves on the week: " + "; ".join(
        f"{k} {v:+.2f}%" for k, v in sorted(_sector_week.items(), key=lambda kv: -kv[1])) + ".")
facts.append(f"Prices through the {week_ending:%B} {week_ending.day} close.")

with st.spinner("Writing today's key points..."):
    _points = key_points("equities", facts, f"{week_ending:%Y-%m-%d}")


def market_read() -> tuple[str, str] | None:
    """
    The day's read for stocks, from six signals that each count +1 (bullish),
    -1 (bearish) or 0: the S&P 500's day and week, its 50-day trend, how many
    sectors rose on the week, the VIX's weekly move, and the headline tone.
    """
    spx = prices["^GSPC"].dropna() if "^GSPC" in prices else pd.Series(dtype=float)
    if len(spx) < 50:
        return None
    score = 0
    day = _day_change("^GSPC")
    if day is not None:
        score += 1 if day > 0.5 else (-1 if day < -0.5 else 0)
    week = changes.loc["^GSPC", "Weekly (%)"]
    if not pd.isna(week):
        score += 1 if week > 1 else (-1 if week < -1 else 0)
    score += 1 if spx.iloc[-1] > spx.iloc[-50:].mean() else -1
    if _sector_week:
        up = sum(v > 0 for v in _sector_week.values())
        score += 1 if up >= 8 else (-1 if up <= 3 else 0)
    if "^VIX" in changes.index and not pd.isna(changes.loc["^VIX", "Weekly (%)"]):
        v = changes.loc["^VIX", "Weekly (%)"]
        score += 1 if v < -5 else (-1 if v > 5 else 0)
    tone = news_tone("equities", f"{week_ending:%Y-%m-%d}")
    score += {"positive": 1, "negative": -1}.get(tone, 0)
    if score >= 3:
        return "Bullish", GREEN
    if score >= 1:
        return "Leaning bullish", GREEN
    if score <= -3:
        return "Bearish", RED
    if score <= -1:
        return "Leaning bearish", RED
    return "Neutral", NAVY


_read = market_read()
_read_note = (
    " The label on the right is the site's own daily read, from six signals: the S&P 500's move on the day "
    "and on the week, whether it sits above its 50-day average, how many of the 11 sectors rose on the week, "
    "the VIX's weekly move, and the tone of the day's headlines. Not investment advice."
) if _read else ""
if _points or _read:
    key_points_box(
        "Key points today", _points or [],
        ("Written by AI (Claude) from this page's data and the day's market headlines, checked so every "
         "number matches the data or the linked story. Updates as news and data come in." if _points else "")
        + _read_note,
        *(_read or ("", "")),
    )

# --------------------------------------------------------------------------
# 1. Metric cards
# --------------------------------------------------------------------------

section("Major indexes, past week")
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
st.markdown('<div class="chart-hint">Pick a sector for the latest headlines from the past 7 days, with AI summaries.</div>', unsafe_allow_html=True)

# One button per sector, best to worst like the chart. Tapping one opens its
# news below; tapping it again closes it.
sector_order = list(reversed(sector_data.index))
selected_sector = st.pills(
    "Sector news",
    options=sector_order,
    format_func=lambda t: f"{SECTORS[t]} {sector_data.loc[t, 'Weekly (%)']:+.1f}%",
    selection_mode="single",
    key="sector_pick",
    label_visibility="collapsed",
)

# --------------------------------------------------------------------------
# 3b. News for the tapped sector
# --------------------------------------------------------------------------

if selected_sector:
    name = SECTOR_FULL_NAMES[selected_sector]
    st.markdown('<div id="sector-news"></div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="section-title news-head"><span>{name} sector: latest headlines, past 7 days</span></div>'
        f'<div class="chart-hint">Headlines and summaries refresh once a day. Updated {datetime.now():%B} {datetime.now().day}.</div>',
        unsafe_allow_html=True,
    )
    with st.spinner(f"Loading {name} news..."):
        stories = get_news(tuple(SECTOR_NEWS_TICKERS[selected_sector]), day=datetime.now().strftime("%Y-%m-%d"))
    ai_summaries, ai_error = {}, None
    if stories:
        with st.spinner("Writing plain-English summaries..."):
            try:
                ai_summaries, ai_error = get_ai_summaries(tuple(stories_key(stories)), f"the {name} sector")
            except Exception:
                # Never let a summary problem break the page.
                ai_summaries, ai_error = {}, "The AI summaries didn't come through this time. Showing Yahoo's blurbs instead."

    if not stories:
        st.info(f"No {name} headlines from Yahoo Finance in the past 7 days. Try again later.")
    else:
        cards = ""
        for story in stories:
            image = (
                f'<img src="{html.escape(story["thumbnail"])}" alt="" loading="lazy" onerror="this.remove()">'
                if story["thumbnail"] else ""
            )
            if story["url"] in ai_summaries:
                ai = ai_summaries[story["url"]]
                summary = (
                    f'<div class="news-summary"><span class="ai-tag">AI SUMMARY</span>'
                    f'{html.escape(ai["summary"])}</div>'
                    f'<div class="takeaway"><span class="takeaway-label">🎓 Key student takeaway</span>'
                    f'{html.escape(ai["takeaway"])}</div>'
                )
            elif story["summary"]:
                summary = f'<div class="news-summary blurb">{html.escape(story["summary"])}</div>'
            else:
                summary = ""
            cards += (
                f'<div class="news-card">{image}<div>'
                f'<div class="news-title"><a href="{html.escape(story["url"])}" target="_blank" rel="noopener">'
                f'{html.escape(story["title"])}</a></div>'
                f'<div class="news-meta">{html.escape(story["provider"])} · {time_ago(story["published"])}</div>'
                f"{summary}</div></div>"
            )
        st.markdown(cards, unsafe_allow_html=True)
        note = "Headlines from Yahoo Finance, newest first. Links open in a new tab."
        if ai_summaries:
            note += " AI summaries are written by Claude from each article and may contain mistakes."
        st.markdown(f'<p class="source-note">{note}</p>', unsafe_allow_html=True)
        if ai_error == "budget":
            st.caption("Today's AI summary budget is used up, so new stories show Yahoo's blurb until tomorrow.")
        elif ai_error and ai_error != "no_key":
            st.caption(f"⚠️ {ai_error}")

    components.html(
        """<script>
        // Scroll down to the news after the page reloads. Try a few times,
        // because the charts above can still be drawing and push it down.
        [300, 900, 1800].forEach(function (delay) {
            setTimeout(function () {
                var target = window.parent.document.getElementById("sector-news");
                if (target) target.scrollIntoView({behavior: delay === 300 ? "smooth" : "auto", block: "start"});
            }, delay);
        });
        </script>""",
        height=0,
    )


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
