"""
News cards with AI summaries, for pages other than Equities (which has its
own sector news). Headlines come from Yahoo Finance's free news feeds; each
article is summarized once by Claude Haiku (see summaries.py) and the
summary is saved, so only new articles cost anything. The 10-cent daily AI
cap in summaries.py covers these too.
"""

from __future__ import annotations

import html
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import streamlit as st
import yfinance as yf

from style import INK, MUTED, NAVY, RULE, SERIF
from summaries import summarize_stories

_CSS = f"""
<style>
.news-card {{ display: flex; gap: 14px; padding: 14px 0; border-bottom: 1px solid {RULE}; align-items: flex-start; }}
.news-card:last-child {{ border-bottom: none; }}
.news-card img {{ width: 120px; height: 84px; object-fit: cover; flex-shrink: 0; }}
.news-title {{ font-family: {SERIF}; font-size: 1.06rem; font-weight: 700; line-height: 1.3; font-variant-numeric: lining-nums; }}
.news-title a {{ color: {INK}; text-decoration: none; }}
.news-title a:hover {{ color: {NAVY}; text-decoration: underline; }}
.news-meta {{ font-size: 0.78rem; color: #7a8494; margin: 3px 0 4px 0; }}
.news-summary {{ font-size: 0.88rem; color: #3d4652; line-height: 1.45; }}
.takeaway {{ margin-top: 8px; padding: 8px 10px; background: #f7f7f5; border-left: 2px solid {INK};
             font-size: 0.86rem; color: {INK}; line-height: 1.4; }}
.takeaway-label {{ display: block; font-size: 0.68rem; font-weight: 700; letter-spacing: 0.05em;
                   text-transform: uppercase; color: {NAVY}; margin-bottom: 2px; }}
.ai-tag {{ display: inline-block; font-size: 0.66rem; font-weight: 600; letter-spacing: 0.05em; color: {NAVY};
           border: 1px solid {NAVY}; padding: 0 4px; margin-right: 6px; vertical-align: 1px; }}
.news-hint {{ font-size: 0.78rem; color: {MUTED}; margin: -6px 0 4px 0; }}
@media (max-width: 640px) {{
    .news-card img {{ width: 84px; height: 64px; }}
    .news-title {{ font-size: 0.92rem; }}
    .news-summary {{ font-size: 0.84rem; }}
    .news-summary.blurb {{ display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }}
}}
</style>
"""


# Headline words that mark a story as about rates, credit or banks.
_KEYWORDS = re.compile(
    r"\b(bonds?|yields?|treasur\w*|credit|rates?|fed|federal reserve|fomc|powell|banks?|banking|lend\w*|loans?|"
    r"debt|spreads?|junk|high[- ]yield|investment[- ]grade|default\w*|borrow\w*|mortgage\w*|inflation|cpi|"
    r"refinanc\w*|private credit|leveraged|downgrade\w*|rating\w*|moody'?s|s&p global|fitch|coupon|duration)\b",
    re.I,
)


def _feed(ticker: str) -> list:
    try:
        return yf.Ticker(ticker).get_news(count=40) or []
    except Exception:
        return []


@st.cache_data(ttl=60 * 60 * 4, show_spinner=False)
def fetch_news(tickers: tuple[str, ...], slot: str, days: int = 7, limit: int = 6, keywords: bool = True) -> list[dict]:
    """
    The newest free stories across the tickers' Yahoo Finance feeds.
    `slot` changes every few hours, so the list refreshes through the day.
    """
    with ThreadPoolExecutor(max_workers=len(tickers)) as pool:
        raw = [item for feed in pool.map(_feed, tickers) for item in feed]
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    seen_titles, seen_blurbs, stories = set(), set(), []
    for item in raw:
        c = item.get("content") or {}
        title = (c.get("title") or "").strip()
        url = (c.get("clickThroughUrl") or c.get("canonicalUrl") or {}).get("url")
        if not title or not url or title in seen_titles:
            continue
        if ((c.get("finance") or {}).get("premiumFinance") or {}).get("isPremiumNews"):
            continue  # skip paywalled Yahoo Finance Plus stories
        try:
            published = datetime.fromisoformat(c.get("pubDate", "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if published < cutoff:
            continue
        blurb = (c.get("summary") or "").strip()
        if blurb and blurb[:120] in seen_blurbs:
            continue  # same story under a different headline
        seen_blurbs.add(blurb[:120])
        seen_titles.add(title)
        res = (c.get("thumbnail") or {}).get("resolutions") or []
        small = [r for r in res if r.get("tag") == "170x128"]
        stories.append({
            "title": title, "url": url, "summary": blurb, "published": published,
            "provider": (c.get("provider") or {}).get("displayName", ""),
            "thumbnail": (small or res)[0].get("url") if (small or res) else None,
        })
    stories.sort(key=lambda s: s["published"], reverse=True)
    # The fund feeds also carry general market stories, so keep the ones whose
    # headline is about the topic (if that leaves enough to fill the section).
    if keywords:
        on_topic = [s for s in stories if _KEYWORDS.search(s["title"])]
        if len(on_topic) >= 3:
            stories = on_topic
    return stories[:limit]


def _time_ago(moment: datetime) -> str:
    minutes = int((datetime.now(timezone.utc) - moment).total_seconds() // 60)
    if minutes < 60:
        return f"{max(minutes, 1)}m ago"
    if minutes < 60 * 24:
        return f"{minutes // 60}h ago"
    return f"{minutes // (60 * 24)}d ago"


def news_section(tickers: list[str], topic: str) -> None:
    """Headline cards for `topic`, with an AI summary and student takeaway each."""
    st.markdown(_CSS, unsafe_allow_html=True)
    now = datetime.now(timezone.utc)
    slot = f"{now:%Y-%m-%d}-{now.hour // 4}"  # a new list every 4 hours
    with st.spinner("Loading the latest headlines..."):
        stories = fetch_news(tuple(tickers), slot)
    if not stories:
        st.info("No headlines from Yahoo Finance in the past week. Try again later.")
        return

    summaries, error = {}, None
    with st.spinner("Writing plain-English summaries..."):
        try:
            summaries, error = summarize_stories(
                [{"url": s["url"], "title": s["title"], "provider": s["provider"], "summary": s["summary"]}
                 for s in stories],
                topic,
            )
        except Exception:
            summaries, error = {}, "The AI summaries didn't come through this time. Showing Yahoo's blurbs instead."

    cards = ""
    for s in stories:
        image = (f'<img src="{html.escape(s["thumbnail"])}" alt="" loading="lazy" onerror="this.remove()">'
                 if s["thumbnail"] else "")
        if s["url"] in summaries:
            ai = summaries[s["url"]]
            body = (f'<div class="news-summary"><span class="ai-tag">AI SUMMARY</span>{html.escape(ai["summary"])}</div>'
                    f'<div class="takeaway"><span class="takeaway-label">🎓 Key student takeaway</span>'
                    f'{html.escape(ai["takeaway"])}</div>')
        elif s["summary"]:
            body = f'<div class="news-summary blurb">{html.escape(s["summary"])}</div>'
        else:
            body = ""
        cards += (
            f'<div class="news-card">{image}<div>'
            f'<div class="news-title"><a href="{html.escape(s["url"])}" target="_blank" rel="noopener">'
            f'{html.escape(s["title"])}</a></div>'
            f'<div class="news-meta">{html.escape(s["provider"])} · {_time_ago(s["published"])}</div>'
            f"{body}</div></div>"
        )
    st.markdown(cards, unsafe_allow_html=True)
    note = "Headlines from Yahoo Finance, newest first; the list refreshes every few hours. Links open in a new tab."
    if summaries:
        note += " AI summaries are written by Claude from each article and may contain mistakes."
    st.markdown(f'<p class="source-note">{note}</p>', unsafe_allow_html=True)
    if error == "budget":
        st.caption("Today's AI summary budget is used up, so new stories show Yahoo's blurb until tomorrow.")
    elif error and error != "no_key":
        st.caption(f"⚠️ {error}")
