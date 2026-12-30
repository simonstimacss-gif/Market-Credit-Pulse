"""
"Key points of the day" for the Equities and Rates & Credit pages.

How it works:
  1. The page passes in the day's facts, written from the data (index moves,
     yields, bond funds, and so on).
  2. We pull the last two days of market headlines from Yahoo Finance.
  3. Claude (Haiku, the low-cost model) turns facts + headlines into four short
     key points in ONE request, at most a few times a day per page.
  4. Every number in a key point is checked against the facts and headlines.
     A point with a number that isn't in either is dropped, so the AI can't
     make up figures.

Results are saved in data/keypoints.json, keyed by page, today's date and the
data date, so a page asks Claude again only when a new day starts or new data
arrives. Spending counts toward the same 10-cent daily cap as the news
summaries. If there is no key, the cap is hit or anything fails, the page
falls back to its rule-based summary.
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import anthropic
import yfinance as yf
from pydantic import BaseModel

from summaries import (
    DAILY_BUDGET_USD, MODEL, PRICE_PER_M_INPUT, PRICE_PER_M_OUTPUT,
    _cost_of, _record_spend, get_anthropic_api_key, spent_today,
)

PROJECT_DIR = Path(__file__).resolve().parent
CACHE_FILE = PROJECT_DIR / "data" / "keypoints.json"
MAX_OUTPUT_TOKENS = 3000

# Whose news feeds each page reads from.
NEWS_TICKERS = {
    "equities": ["^GSPC", "SPY", "QQQ", "^DJI"],
    "credit": ["^TNX", "TLT", "HYG", "LQD", "KRE"],
}

SYSTEM_PROMPT = """You write the "Key points of the day" box for "Market & Credit Pulse", a \
markets website by a finance student. Readers are college students and finance professionals.

You get FACTS (numbers from the site's own data) and HEADLINES (today's market news, numbered).
Write exactly 4 key points, most important first. Each point has:
- label: 1 to 3 words, such as "Stocks", "Fed", "High yield", "Banks", "Oil"
- text: one or two short sentences, under 40 words in all
- source: the number of the headline the point relies on, or 0 if it only uses FACTS

Rules:
- Every number must come from FACTS or from a headline, copied exactly. Never compute, round \
differently or invent a number.
- Tie the news to the moves where the headlines support it ("as oil fell..."); if no headline \
explains a move, just state the move. Do not guess at causes.
- Plain, neutral, factual wording like a wire-service market wrap. No advice, no predictions, \
no hype words.
- Cover different things: do not repeat one fact across points.

Also give news_tone: "positive", "negative" or "mixed", the overall tone of the HEADLINES alone for this page's market. Use "mixed" unless the headlines clearly lean one way."""


class KeyPoint(BaseModel):
    label: str
    text: str
    source: int


class KeyPoints(BaseModel):
    points: list[KeyPoint]
    news_tone: str  # "positive", "negative" or "mixed": the overall tone of the headlines


# --------------------------------------------------------------------------
# Headlines
# --------------------------------------------------------------------------

def _feed(ticker: str) -> list:
    try:
        return yf.Ticker(ticker).get_news(count=20) or []
    except Exception:
        return []


def recent_headlines(page: str, days: int = 2, limit: int = 10) -> list[dict]:
    """The newest free headlines from the page's news feeds."""
    with ThreadPoolExecutor(max_workers=5) as pool:
        raw = [item for feed in pool.map(_feed, NEWS_TICKERS[page]) for item in feed]
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    seen, stories = set(), []
    for item in raw:
        c = item.get("content") or {}
        title = (c.get("title") or "").strip()
        url = (c.get("clickThroughUrl") or c.get("canonicalUrl") or {}).get("url")
        if not title or not url or title in seen:
            continue
        if ((c.get("finance") or {}).get("premiumFinance") or {}).get("isPremiumNews"):
            continue
        try:
            published = datetime.fromisoformat(c.get("pubDate", "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if published < cutoff:
            continue
        seen.add(title)
        stories.append({
            "title": title, "url": url, "published": published,
            "blurb": (c.get("summary") or "").strip()[:300],
            "provider": (c.get("provider") or {}).get("displayName", ""),
        })
    stories.sort(key=lambda s: s["published"], reverse=True)
    return stories[:limit]


# --------------------------------------------------------------------------
# Cache
# --------------------------------------------------------------------------

def _cache_key(page: str, today: str, data_date: str) -> str:
    # "v2": points written before credit spread numbers were removed are never reused.
    return f"{page}|{today}|{data_date}|v2"


def _load() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(cache: dict) -> None:
    try:
        CACHE_FILE.parent.mkdir(exist_ok=True)
        CACHE_FILE.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


# --------------------------------------------------------------------------
# Number check
# --------------------------------------------------------------------------

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUMBER.findall(text)}


def _numbers_ok(point: str, source_text: str) -> bool:
    """True if every number in the point appears in the facts or headlines."""
    allowed = _numbers(source_text)
    return all(n in allowed for n in _numbers(point))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def key_points(page: str, facts: list[str], data_date: str) -> list[dict] | None:
    """
    Return [{"label", "text", "url", "provider"}] for the page, or None to
    fall back to the rule-based summary.
    """
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = _cache_key(page, today, data_date)
    cache = _load()
    if key in cache and isinstance(cache[key], dict):
        return cache[key]["points"]

    api_key = get_anthropic_api_key()
    if not api_key:
        return None

    headlines = recent_headlines(page)
    facts_text = "\n".join(f"- {f}" for f in facts)
    news_text = "\n".join(
        f"[{i}] {h['title']} ({h['provider']}). {h['blurb']}" for i, h in enumerate(headlines, start=1)
    ) or "(no headlines available)"
    focus = {
        "equities": "This box is on the Equities page: focus on stocks, sectors and what moved them.",
        "credit": "This box is on the Rates & Credit page: focus on the Fed, Treasury yields, corporate bonds "
                  "and banks. Mention stocks only if a headline ties them to rates or credit.",
    }[page]
    prompt = f"{focus}\n\nFACTS\n{facts_text}\n\nHEADLINES\n{news_text}"

    worst = (len(prompt) + len(SYSTEM_PROMPT)) / 3 * PRICE_PER_M_INPUT / 1e6 + MAX_OUTPUT_TOKENS * PRICE_PER_M_OUTPUT / 1e6
    if spent_today() + worst > DAILY_BUDGET_USD:
        return None

    try:
        response = anthropic.Anthropic(api_key=api_key).messages.parse(
            model=MODEL,
            max_tokens=MAX_OUTPUT_TOKENS,
            system=SYSTEM_PROMPT,
            output_config={"effort": "low"},
            messages=[{"role": "user", "content": prompt}],
            output_format=KeyPoints,
        )
    except anthropic.APIError:
        return None
    except Exception:
        _record_spend(worst)  # billed even if the reply couldn't be read
        return None
    _record_spend(_cost_of(response.usage))
    if response.stop_reason in ("refusal", "max_tokens") or response.parsed_output is None:
        return None

    points = []
    for p in response.parsed_output.points:
        text = p.text.strip()
        source = headlines[p.source - 1] if 1 <= p.source <= len(headlines) else None
        checked_against = facts_text + "\n" + (f"{source['title']} {source['blurb']}" if source else "")
        if not text or not _numbers_ok(text, checked_against):
            continue  # a number we can't trace back: leave the point out
        points.append({
            "label": p.label.strip(),
            "text": text,
            "url": source["url"] if source else None,
            "provider": source["provider"] if source else None,
        })
    if len(points) < 2:
        return None

    # Keep only today's entries so the file stays small.
    tone = response.parsed_output.news_tone.strip().lower()
    cache = {k: v for k, v in cache.items() if f"|{today}|" in k}
    cache[key] = {"points": points[:4], "tone": tone if tone in ("positive", "negative", "mixed") else "mixed"}
    _save(cache)
    return points[:4]


def news_tone(page: str, data_date: str) -> str | None:
    """The headline tone saved with today's key points, or None if there are none."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    entry = _load().get(_cache_key(page, today, data_date))
    return entry.get("tone") if isinstance(entry, dict) else None
