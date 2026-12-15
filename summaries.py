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

MODEL = "claude-opus-5-5"
MAX_ARTICLE_CHARS = 6000  # enough for the gist, keeps each request cheap

SYSTEM_PROMPT = """You write news summaries for "Market & Credit Pulse", a weekly markets \
website by a finance student. Readers are college students who know basic finance terms \
(stocks, bonds, interest rates, inflation) but not trader jargon.

For each article, write a summary of 2-3 short sentences (under 60 words) that says what \
happened and why it matters for that market. Explain any jargon in plain words. Stay \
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

class ArticleSummary(BaseModel):
    article_number: int
    summary: str
    takeaway: str


class SummaryBatch(BaseModel):
    summaries: list[ArticleSummary]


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

    client = anthropic.Anthropic(api_key=api_key)
    try:
        response = client.beta.messages.parse(
            model=MODEL,
            max_tokens=8000,
            system=SYSTEM_PROMPT,
            output_config={"effort": "low"},  # simple task: keep it fast and cheap
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # if a request is ever declined, retry on a fallback model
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

    if response.stop_reason == "refusal" or response.parsed_output is None:
        return results, "AI summaries weren't available for these articles."

    for item in response.parsed_output.summaries:
        if 1 <= item.article_number <= len(to_do):
            url = to_do[item.article_number - 1]["url"]
            cache[url] = {"summary": item.summary.strip(), "takeaway": item.takeaway.strip()}
            results[url] = cache[url]
    _save_cache(cache)
    return results, None
