"""
Short, plain-English AI summaries of news articles, written by Claude.

How it works:
  1. For each headline, we try to download the article's text (best effort).
  2. We send all of an asset's new articles to Claude in ONE request and ask
     for a 2-3 sentence summary of each, written for a college student.
  3. Every summary is saved in data/summaries.json, keyed by the article's
     link, so an article is only ever summarized once. Revisiting the page
     costs nothing.

The Anthropic API key lives in .streamlit/secrets.toml as ANTHROPIC_API_KEY
(or in an ANTHROPIC_API_KEY environment variable), never in the code.
If there is no key, the page simply shows Yahoo's own one-line blurb instead.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
import os
import re
import tomllib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

import anthropic
from pydantic import BaseModel

PROJECT_DIR = Path(__file__).resolve().parent
SECRETS_FILE = PROJECT_DIR / ".streamlit" / "secrets.toml"
CACHE_FILE = PROJECT_DIR / "data" / "summaries.json"

# Claude Haiku 5.5: the low-cost model, about 40x cheaper than Opus and plenty
# good for short news summaries. Prices in US dollars per 1 million tokens.
MODEL = "claude-haiku-5-5"
PRICE_PER_M_INPUT = 0.10
PRICE_PER_M_OUTPUT = 0.50

# Hard daily spending cap. Once today's AI spend reaches this, the site stops
# asking Claude and shows Yahoo's own blurbs until tomorrow (UTC).
DAILY_BUDGET_USD = 0.10

MAX_ARTICLE_CHARS = 4000  # enough for the gist, keeps each request cheap
# Claude's thinking counts toward this limit too. 3,000 was too tight: the
# answer got cut off mid-JSON. 8,000 leaves plenty of room and still costs
# at most 0.4 cents.
MAX_OUTPUT_TOKENS = 8000
SPEND_FILE = PROJECT_DIR / "data" / "ai_spend.json"

SYSTEM_PROMPT = """You write news summaries for "Market & Credit Pulse", a weekly markets \
website by a finance student. Readers are college students who know basic finance terms \
(stocks, bonds, interest rates, inflation) but not trader jargon.

For each article, write a summary of 2-3 short, complete sentences (about 40-60 words) that \
says what happened and why it matters for that sector. Pick the most important facts rather \
than squeezing everything in, and always finish the last sentence. Explain any jargon in plain words. Stay \
neutral and factual: report what the article says, do not give investment advice or your \
own predictions. If the article text is missing or cut off, summarize from the headline \
and blurb, do not invent numbers or quotes, and do not mention that the text was \
missing or cut off.

Then add one "key student takeaway": a single sentence (under 30 words) naming the finance \
concept the story illustrates and what a student should learn from it, for example how \
oil supply shocks feed into energy company profits, or why rising yields pressure growth \
stocks. Teach the idea; do not tell anyone to buy or sell."""


# --------------------------------------------------------------------------
# API key
# --------------------------------------------------------------------------

def get_anthropic_api_key() -> str | None:
    if SECRETS_FILE.exists():
        with open(SECRETS_FILE, "rb") as f:
            key = tomllib.load(f).get("ANTHROPIC_API_KEY", "")
        if key and not key.startswith("paste-"):
            return key.strip()
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    return key or None


# --------------------------------------------------------------------------
# Article text (best effort)
# --------------------------------------------------------------------------

class _ParagraphCollector(HTMLParser):
    """Collects the text inside <p> tags of an article page."""

    def __init__(self):
        super().__init__()
        self.in_p = 0
        self.skip = 0
        self.paragraphs: list[str] = []
        self._current: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag == "p":
            self.in_p += 1
            self._current = []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1
        elif tag == "p" and self.in_p:
            self.in_p -= 1
            text = re.sub(r"\s+", " ", "".join(self._current)).strip()
            if len(text) > 40:  # skip captions, bylines, buttons
                self.paragraphs.append(text)

    def handle_data(self, data):
        if self.in_p and not self.skip:
            self._current.append(data)


def fetch_article_text(url: str) -> str:
    """Download an article and return its paragraphs as plain text, or '' on failure."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (market-credit-pulse)"})
        with urllib.request.urlopen(request, timeout=8) as response:
            page = response.read(800_000).decode("utf-8", errors="ignore")
    except Exception:
        return ""
    parser = _ParagraphCollector()
    try:
        parser.feed(page)
    except Exception:
        return ""
    return " ".join(parser.paragraphs)[:MAX_ARTICLE_CHARS]


# --------------------------------------------------------------------------
# Cache on disk
# --------------------------------------------------------------------------

def _load_cache() -> dict[str, dict]:
    """Saved summaries: {article url: {"summary": ..., "takeaway": ...}}."""
    try:
        cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}
    # Older entries were plain summary strings with no takeaway: drop them so
    # those articles get re-summarized with a takeaway.
    return {url: v for url, v in cache.items() if isinstance(v, dict) and v.get("takeaway")}


def _save_cache(cache: dict[str, dict]) -> None:
    try:
        CACHE_FILE.parent.mkdir(exist_ok=True)
        CACHE_FILE.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass  # a read-only disk just means we re-summarize later


# --------------------------------------------------------------------------
# Summarizing
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# Daily spending cap
# --------------------------------------------------------------------------

def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def spent_today() -> float:
    """US dollars spent on AI summaries so far today (UTC)."""
    try:
        record = json.loads(SPEND_FILE.read_text(encoding="utf-8"))
    except Exception:
        return 0.0
    return float(record.get(_today(), 0.0))


def _record_spend(dollars: float) -> None:
    try:
        record = json.loads(SPEND_FILE.read_text(encoding="utf-8"))
    except Exception:
        record = {}
    today = _today()
    record = {today: float(record.get(today, 0.0)) + dollars}  # keep only today
    try:
        SPEND_FILE.parent.mkdir(exist_ok=True)
        SPEND_FILE.write_text(json.dumps(record), encoding="utf-8")
    except Exception:
        pass


def _cost_of(usage) -> float:
    """Exact cost of one request from the token counts the API returns."""
    input_tokens = (
        (usage.input_tokens or 0)
        + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * 1.25
        + (getattr(usage, "cache_read_input_tokens", 0) or 0) * 0.1
    )
    return input_tokens * PRICE_PER_M_INPUT / 1e6 + (usage.output_tokens or 0) * PRICE_PER_M_OUTPUT / 1e6


def _worst_case_cost(prompt: str) -> float:
    """Upper bound before sending: ~4 characters per token, full output used."""
    input_tokens = (len(prompt) + len(SYSTEM_PROMPT)) / 3  # generous estimate
    return input_tokens * PRICE_PER_M_INPUT / 1e6 + MAX_OUTPUT_TOKENS * PRICE_PER_M_OUTPUT / 1e6


class ArticleSummary(BaseModel):
    article_number: int
    summary: str
    takeaway: str


class SummaryBatch(BaseModel):
    summaries: list[ArticleSummary]


def _looks_complete(text: str) -> bool:
    return text.strip().rstrip('"\u201d\')').endswith((".", "!", "?"))


def summarize_stories(stories: list[dict], asset_name: str) -> tuple[dict[str, dict], str | None]:
    """
    Return ({article url: {"summary": ..., "takeaway": ...}}, error message or None).

    Only articles not already in data/summaries.json are sent to Claude.
    """
    cache = _load_cache()
    results = {s["url"]: cache[s["url"]] for s in stories if s["url"] in cache}
    to_do = [s for s in stories if s["url"] not in cache]
    if not to_do:
        return results, None

    api_key = get_anthropic_api_key()
    if not api_key:
        return results, "no_key"

    # Download all the articles at the same time instead of one by one.
    with ThreadPoolExecutor(max_workers=8) as pool:
        texts = list(pool.map(fetch_article_text, [story["url"] for story in to_do]))

    blocks = []
    for number, (story, text) in enumerate(zip(to_do, texts), start=1):
        text = text or "(article text unavailable)"
        blocks.append(
            f"<article number=\"{number}\">\n"
            f"Headline: {story['title']}\n"
            f"Source: {story['provider']}\n"
            f"Blurb: {story['summary'] or '(none)'}\n"
            f"Text: {text}\n"
            f"</article>"
        )
    prompt = (
        f"These are this week's news articles about {asset_name}. "
        f"Write one summary and one key student takeaway per article, using its article number.\n\n" + "\n\n".join(blocks)
    )

    # Never go over the daily budget, even by one request.
    if spent_today() + _worst_case_cost(prompt) > DAILY_BUDGET_USD:
        return results, "budget"

    client = anthropic.Anthropic(api_key=api_key)
    try:
        response = client.messages.parse(
            model=MODEL,
            max_tokens=MAX_OUTPUT_TOKENS,
            system=SYSTEM_PROMPT,
            output_config={"effort": "medium"},  # a bit more care for quality; still ~0.3 cents a batch
            messages=[{"role": "user", "content": prompt}],
            output_format=SummaryBatch,
        )
    except anthropic.AuthenticationError:
        return results, "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY in secrets.toml."
    except anthropic.RateLimitError:
        return results, "Too many summary requests right now. Try again in a minute."
    except anthropic.APIStatusError as error:
        return results, f"The AI summary service returned an error ({error.status_code})."
    except anthropic.APIConnectionError:
        return results, "Couldn't reach the AI summary service. Check your internet connection."
    except Exception:
        # The reply came back but wasn't valid (usually cut off). We were still
        # billed for it, so count the worst case against today's budget.
        _record_spend(_worst_case_cost(prompt))
        return results, "The AI summaries didn't come through this time. Showing Yahoo's blurbs instead."

    _record_spend(_cost_of(response.usage))

    if response.stop_reason in ("refusal", "max_tokens") or response.parsed_output is None:
        return results, "AI summaries weren't available for these articles."

    for item in response.parsed_output.summaries:
        if 1 <= item.article_number <= len(to_do):
            url = to_do[item.article_number - 1]["url"]
            if not _looks_complete(item.summary) or not _looks_complete(item.takeaway):
                continue  # don't save a cut-off sentence; it'll be retried next time
            cache[url] = {"summary": item.summary.strip(), "takeaway": item.takeaway.strip()}
            results[url] = cache[url]
    _save_cache(cache)
    return results, None
