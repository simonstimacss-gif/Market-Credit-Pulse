"""
Download market and credit data for Market & Credit Pulse.

Run it from the project folder (with the virtual environment active):

    python data.py

It saves:
    data/prices.csv  daily closing prices from Yahoo Finance (yfinance)
    data/fred.csv    interest rate and credit series from FRED (fredapi)

and prints a summary of what loaded and the latest weekly, monthly and
year-to-date changes.

On the live site you never need to run it by hand: the pages call
load_saved_data(), which downloads the data itself when the files are
missing (a fresh server) and refreshes them in the background once they are
more than REFRESH_AFTER_HOURS old, so the site stays current every day.
"""

from __future__ import annotations

import io
import os
import threading
import time
import tomllib
import urllib.request
from datetime import datetime, timedelta
from datetime import time as clock_time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf
from fredapi import Fred

# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
PRICES_CSV = DATA_DIR / "prices.csv"
FRED_CSV = DATA_DIR / "fred.csv"
CREDIT_CSV = DATA_DIR / "credit.csv"
SECRETS_FILE = PROJECT_DIR / ".streamlit" / "secrets.toml"

YEARS_OF_HISTORY = 5
REFRESH_AFTER_HOURS = 6  # re-download when the saved data is older than this

# Corporate credit spreads (the ICE BofA indexes) belong to ICE Data Indices,
# which doesn't allow them to be republished without its written approval, even
# though FRED shows them. So the site never downloads or displays those numbers:
# it links to them instead. Don't add BAML... series to FRED_SERIES.
SPREAD_LINKS = {
    "IG": "https://fred.stlouisfed.org/series/BAMLC0A0CM",
    "HY": "https://fred.stlouisfed.org/series/BAMLH0A0HYM2",
    "BB": "https://fred.stlouisfed.org/series/BAMLH0A1HYBB",
    "B": "https://fred.stlouisfed.org/series/BAMLH0A2HYB",
    "CCC": "https://fred.stlouisfed.org/series/BAMLH0A3HYC",
}

# U.S. stocks close at 4pm New York time. Before then, today's prices are
# still moving, so today's row is left out and the last full close is used.
MARKET_TZ = ZoneInfo("America/New_York")
MARKET_CLOSE = clock_time(16, 0)
# Download again after this time on weekdays, to pick up the new close.
AFTER_CLOSE_REFRESH = clock_time(16, 30)

# Yahoo Finance tickers and a plain-English name for each.
TICKERS = {
    "^GSPC": "S&P 500",
    "^IXIC": "Nasdaq Composite",
    "^DJI": "Dow Jones Industrial Average",
    "^RUT": "Russell 2000",
    "^VIX": "VIX (volatility index)",
    "CL=F": "WTI crude oil",
    "GC=F": "Gold",
    "DX-Y.NYB": "US Dollar Index",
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
    "LQD": "Investment-grade corporate bonds ETF",
    "HYG": "High-yield corporate bonds ETF",
    "KRE": "Regional banks",
    "KBE": "Banks",
}

# FRED series IDs and a plain-English name for each.
# All of these are measured in percent, so their changes are in percentage points.
FRED_SERIES = {
    "DGS2": "2-year Treasury yield",
    "DGS10": "10-year Treasury yield",
    "T10Y2Y": "10-year minus 2-year Treasury spread",
    "DRTSCILM": "Banks tightening C&I loan standards, net % (quarterly)",
    # Both monthly and public domain. Their gap is the site's corporate spread.
    "HQMCB10YR": "10-year high-quality corporate bond yield (Treasury HQM curve, monthly average)",
    "GS10": "10-year Treasury yield (monthly average)",
    "DFF": "Federal funds rate (effective)",
    "DFEDTARU": "Fed funds target range, upper limit",
    "DFEDTARL": "Fed funds target range, lower limit",
}


# --------------------------------------------------------------------------
# API key
# --------------------------------------------------------------------------

def get_fred_api_key() -> str | None:
    """
    Find the FRED API key without ever writing it into the code.

    Looks in .streamlit/secrets.toml first (the same file the Streamlit app
    uses), then in a FRED_API_KEY environment variable.
    """
    if SECRETS_FILE.exists():
        with open(SECRETS_FILE, "rb") as f:
            key = tomllib.load(f).get("FRED_API_KEY", "")
        if key and key != "paste-your-key-here":
            return key.strip()
    key = os.environ.get("FRED_API_KEY", "").strip()
    return key or None


# --------------------------------------------------------------------------
# Downloading
# --------------------------------------------------------------------------

def _with_retries(fetch, waits: tuple[float, ...] = (1, 3)):
    """Call fetch(), trying again after short waits. Sources sometimes refuse one request in a burst."""
    for wait in waits:
        try:
            return fetch()
        except Exception:
            time.sleep(wait)
    return fetch()


def keep_last_good(new: pd.DataFrame, path: Path, expected) -> pd.DataFrame:
    """
    Fill any expected column missing from a new download with the copy saved
    last time, so one failed request never makes a number vanish from the site.
    """
    missing = [c for c in expected if c not in new.columns]
    if new.empty or not missing or not path.exists():
        return new
    old = pd.read_csv(path, index_col="Date", parse_dates=True)
    kept = old[[c for c in missing if c in old.columns]].dropna(how="all")
    if kept.empty:
        return new
    table = new.join(kept, how="outer").sort_index()
    table.index.name = "Date"
    return table


def download_prices(tickers: list[str], years: int = YEARS_OF_HISTORY) -> tuple[pd.DataFrame, list[str]]:
    """
    Download daily closing prices for each ticker, one at a time, so one bad
    ticker can't break the rest. Returns (prices table, list of failed tickers).
    """
    start = pd.Timestamp.today().normalize() - pd.DateOffset(years=years)
    columns = {}
    failed = []
    for ticker in tickers:
        try:
            def fetch():
                history = yf.download(ticker, start=start, progress=False, auto_adjust=True)
                if history is None or history.empty:
                    raise ValueError("no data returned")
                return history

            history = _with_retries(fetch)
            close = history["Close"]
            if isinstance(close, pd.DataFrame):  # newer yfinance returns one column per ticker
                close = close.iloc[:, 0]
            columns[ticker] = close.dropna()
        except Exception as error:
            print(f"  ! {ticker}: failed ({error})")
            failed.append(ticker)

    prices = pd.DataFrame(columns)
    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    prices.index.name = "Date"
    return completed_days_only(prices.sort_index()), failed


def completed_days_only(prices: pd.DataFrame) -> pd.DataFrame:
    """
    Drop today's row until the 4pm New York close (and any future-dated row),
    so a half-finished trading day is never shown as a close.
    """
    now = datetime.now(MARKET_TZ)
    today = pd.Timestamp(now.date())
    last_complete = today if now.time() >= MARKET_CLOSE else today - pd.Timedelta(days=1)
    return prices[prices.index <= last_complete]


def series_date(fred: pd.DataFrame, columns: list[str]):
    """The latest date any of these FRED series has a value for (each series
    keeps its own last observation, so their dates can differ)."""
    cols = [c for c in columns if c in fred.columns]
    dates = [fred[c].dropna().index.max() for c in cols if not fred[c].dropna().empty]
    return max(dates) if dates else None


def rates_asof(fred: pd.DataFrame) -> str:
    """'Treasury yields as of December 11'."""
    d = series_date(fred, ["DGS2", "DGS10"])
    return f"Treasury yields as of {d:%B} {d.day}" if d is not None else "Treasury yield date unavailable"


# The Fed Board's corporate bond spread (public domain, updated monthly) and the
# New York Fed's Corporate Bond Market Distress Index, or CMDI (weekly values,
# published monthly; reuse is allowed with credit under newyorkfed.org's terms).
FED_SPREAD_URL = "https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv"
CMDI_URL = "https://www.newyorkfed.org/medialibrary/research/interactives/data/cmdi/cmdi_interactive_data.xlsx"


def download_credit() -> pd.DataFrame:
    """
    FED_SPREAD (percentage points, monthly), CMDI_HY and CMDI_IG (0 to 1,
    weekly) in one table. Raises if either file can't be read or looks wrong.
    """
    def fetch(url: str) -> io.BytesIO:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (market-credit-pulse)"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return io.BytesIO(response.read())

    spread = pd.read_csv(fetch(FED_SPREAD_URL), index_col="date", parse_dates=True)["gz_spread"]
    cmdi = pd.read_excel(fetch(CMDI_URL), index_col="eow_friday", parse_dates=True)
    table = pd.DataFrame({
        "FED_SPREAD": spread.dropna(), "CMDI_HY": cmdi["HY CMDI"].dropna(), "CMDI_IG": cmdi["IG CMDI"].dropna(),
    }).sort_index()
    if table.dropna(how="all").empty or not table["CMDI_HY"].dropna().between(0, 1).all():
        raise ValueError("unexpected credit data")
    table.index.name = "Date"
    return table


def load_credit() -> pd.DataFrame:
    """The saved credit table, or an empty one if it hasn't downloaded yet."""
    return pd.read_csv(CREDIT_CSV, index_col="Date", parse_dates=True) if CREDIT_CSV.exists() else pd.DataFrame()


def junk_stress(credit: pd.DataFrame) -> dict | None:
    """The latest junk bond stress reading, its rank since 2005 and its 4-week change."""
    if "CMDI_HY" not in credit:
        return None
    s = credit["CMDI_HY"].dropna()
    before = s[s.index <= s.index[-1] - pd.Timedelta(days=28)] if not s.empty else s
    if before.empty:
        return None
    return {
        "value": s.iloc[-1], "week": s.index[-1], "since": s.index[0].year,
        "pct": (s <= s.iloc[-1]).mean() * 100, "change": round(s.iloc[-1] - before.iloc[-1], 4),
    }


def corporate_spread(fred: pd.DataFrame) -> pd.Series:
    """
    Extra yield on 10-year corporate bonds rated A or better over the 10-year
    Treasury, in percentage points, by month. Calculated from the U.S.
    Treasury's own corporate bond curve, which is public domain.
    """
    if "HQMCB10YR" not in fred or "GS10" not in fred:
        return pd.Series(dtype=float)
    return (fred["HQMCB10YR"] - fred["GS10"]).dropna()


def stock_date(prices: pd.DataFrame) -> pd.Timestamp:
    """The date of the S&P 500's last completed close: the as-of date for stocks."""
    if "^GSPC" in prices and prices["^GSPC"].notna().any():
        return prices["^GSPC"].dropna().index.max()
    return prices.dropna(how="all").index.max()


def last_after_close_mark() -> datetime:
    """The most recent weekday 4:30pm in New York, by which the day's close is in."""
    moment = datetime.now(MARKET_TZ)
    mark = moment.replace(hour=AFTER_CLOSE_REFRESH.hour, minute=AFTER_CLOSE_REFRESH.minute, second=0, microsecond=0)
    if mark > moment:
        mark -= timedelta(days=1)
    while mark.weekday() >= 5:  # Saturday or Sunday
        mark -= timedelta(days=1)
    return mark


def download_fred(series_ids: list[str], api_key: str | None, years: int = YEARS_OF_HISTORY) -> tuple[pd.DataFrame, list[str]]:
    """
    Download each FRED series, one at a time, so one bad series can't break the
    rest. Returns (FRED table, list of failed series).
    """
    if not api_key:
        print("  ! No FRED API key found. Add it to .streamlit/secrets.toml (see README).")
        return pd.DataFrame(), list(series_ids)

    fred = Fred(api_key=api_key)
    start = pd.Timestamp.today().normalize() - pd.DateOffset(years=years)
    columns = {}
    failed = []
    for series_id in series_ids:
        try:
            def fetch():
                series = fred.get_series(series_id, observation_start=start).dropna()
                if series.empty:
                    raise ValueError("no data returned")
                return series

            series = _with_retries(fetch)
            columns[series_id] = series
        except Exception as error:
            message = str(error).replace(api_key, "***")  # never print the key
            print(f"  ! {series_id}: failed ({message})")
            failed.append(series_id)

    table = pd.DataFrame(columns)
    table.index = pd.to_datetime(table.index)
    table.index.name = "Date"
    return table.sort_index(), failed


# --------------------------------------------------------------------------
# Changes
# --------------------------------------------------------------------------

def _value_on_or_before(series: pd.Series, date: pd.Timestamp) -> float | None:
    """Last available value on or before a date (skips weekends and holidays)."""
    earlier = series.loc[:date]
    return earlier.iloc[-1] if not earlier.empty else None


def calculate_changes(table: pd.DataFrame, kind: str) -> pd.DataFrame:
    """
    Weekly, monthly and year-to-date changes for every column in a table.

    kind="percent": for prices, change = (latest / earlier - 1) * 100, in %.
    kind="points":  for yields, change = latest - earlier, in
                    percentage points (e.g. 4.50% -> 4.75% is +0.25 pp).

    Each change compares the latest value with the last value on or before:
        Weekly  7 days earlier
        Monthly 1 calendar month earlier
        YTD     December 31 of last year

    Series updated less often than the window (e.g. the quarterly bank
    lending survey) get a blank weekly/monthly change instead of a misleading one.
    """
    if kind not in ("percent", "points"):
        raise ValueError('kind must be "percent" or "points"')

    rows = []
    for column in table.columns:
        series = table[column].dropna()
        if series.empty:
            continue
        latest_date = series.index[-1]
        latest = series.iloc[-1]
        # Typical days between observations: ~1 for daily data, ~91 for quarterly.
        gap_days = series.index.to_series().diff().dt.days.median() if len(series) > 1 else 0
        lookbacks = {
            "Weekly": (latest_date - pd.Timedelta(days=7), 7),
            "Monthly": (latest_date - pd.DateOffset(months=1), 31),
            "YTD": (pd.Timestamp(year=latest_date.year - 1, month=12, day=31), None),
        }
        row = {"Series": column, "Latest date": latest_date.date(), "Latest": latest}
        for label, (past_date, window_days) in lookbacks.items():
            # A quarterly series has no "weekly" or "monthly" change, so leave it blank.
            if window_days is not None and gap_days > window_days:
                row[label] = None
                continue
            past = _value_on_or_before(series, past_date)
            if past is None or pd.isna(past):
                row[label] = None
            elif kind == "percent":
                row[label] = (latest / past - 1) * 100
            else:
                row[label] = latest - past
        rows.append(row)

    unit = "%" if kind == "percent" else "pp"
    result = pd.DataFrame(rows).set_index("Series")
    return result.rename(columns={"Weekly": f"Weekly ({unit})", "Monthly": f"Monthly ({unit})", "YTD": f"YTD ({unit})"})


# --------------------------------------------------------------------------
# Loading saved data (for the Streamlit pages later)
# --------------------------------------------------------------------------

def download_all() -> tuple[pd.DataFrame, list[str], pd.DataFrame, list[str]]:
    """
    Download everything and save it. Each file is written to a temporary name
    and then swapped in, so a page never reads a half-written file. A failed
    download never replaces good saved data with an empty table.
    """
    global _incomplete
    DATA_DIR.mkdir(exist_ok=True)
    prices, failed_prices = download_prices(list(TICKERS))
    prices = keep_last_good(prices, PRICES_CSV, TICKERS)
    if not prices.empty:
        prices.to_csv(PRICES_CSV.with_suffix(".tmp"))
        os.replace(PRICES_CSV.with_suffix(".tmp"), PRICES_CSV)
    fred, failed_fred = download_fred(list(FRED_SERIES), get_fred_api_key())
    _incomplete = bool(failed_prices or failed_fred)  # try again in 30 minutes, not 6 hours
    fred = keep_last_good(fred, FRED_CSV, FRED_SERIES)
    if not fred.empty:
        fred.to_csv(FRED_CSV.with_suffix(".tmp"))
        os.replace(FRED_CSV.with_suffix(".tmp"), FRED_CSV)
    try:
        download_credit().to_csv(CREDIT_CSV.with_suffix(".tmp"))
        os.replace(CREDIT_CSV.with_suffix(".tmp"), CREDIT_CSV)
    except Exception as error:  # keep the last good copy; the page works without it
        print(f"  ! credit data: failed ({error})")
    return prices, failed_prices, fred, failed_fred


_download_lock = threading.Lock()
_last_attempt = 0.0
_incomplete = False  # did the last download miss a ticker or series?


def _hours_old(path: Path) -> float:
    return (time.time() - path.stat().st_mtime) / 3600


def _download_if_due() -> None:
    """Download once, even if several visitors arrive at the same moment."""
    global _last_attempt
    if not _download_lock.acquire(blocking=False):
        return  # another visitor already started it
    try:
        _last_attempt = time.time()
        download_all()
    except Exception as error:
        print(f"  ! data refresh failed ({error})")
    finally:
        _download_lock.release()


_columns_checked = False


def _missing_series() -> bool:
    """
    True if the saved files lack a ticker or FRED series this code expects,
    e.g. a series added in an update. Checked once per server start, so a
    series FRED can't supply doesn't trigger a download on every visit.
    """
    global _columns_checked
    if _columns_checked or not PRICES_CSV.exists():
        return False
    _columns_checked = True
    price_cols = set(pd.read_csv(PRICES_CSV, nrows=0).columns)
    fred_cols = set(pd.read_csv(FRED_CSV, nrows=0).columns) if FRED_CSV.exists() else set()
    return not CREDIT_CSV.exists() or not set(TICKERS) <= price_cols or not set(FRED_SERIES) <= fred_cols


def ensure_fresh_data() -> None:
    """
    Make sure the saved data exists and is recent.

    - Last download missed something: try again in the background.
    - No saved files (a fresh server): download now, so the page has data.
    - Files older than REFRESH_AFTER_HOURS, or saved before the latest
      weekday 4:30pm New York time (so the new close is missing): refresh in
      the background, so visitors see the current data right away and the
      new data on the next load.
    Failed attempts wait 30 minutes before trying again.
    """
    missing_series = _missing_series()
    if not PRICES_CSV.exists() or missing_series:
        with _download_lock:  # if a download is already running, wait for it
            if not PRICES_CSV.exists() or missing_series:
                try:
                    download_all()
                except Exception as error:
                    print(f"  ! data download failed ({error})")
        return
    files = [f for f in (PRICES_CSV, FRED_CSV) if f.exists()]
    missed_close = PRICES_CSV.stat().st_mtime < last_after_close_mark().timestamp()
    stale = _incomplete or len(files) < 2 or missed_close or max(_hours_old(f) for f in files) > REFRESH_AFTER_HOURS
    if stale and time.time() - _last_attempt > 30 * 60:
        threading.Thread(target=_download_if_due, daemon=True).start()


def data_version() -> tuple[float, ...]:
    """
    Make sure the data is there and recent, then return the files' save
    times. Pages pass this to their cached loader, so the cache refreshes the
    moment new data lands instead of holding the old copy for an hour.
    """
    ensure_fresh_data()
    return tuple(f.stat().st_mtime if f.exists() else 0.0 for f in (PRICES_CSV, FRED_CSV, CREDIT_CSV))


def load_saved_data(refresh: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Read data/prices.csv and data/fred.csv back in. With refresh=True (the
    default, used by the website) it first makes sure they exist and are recent.
    """
    if refresh:
        ensure_fresh_data()
    prices = pd.read_csv(PRICES_CSV, index_col="Date", parse_dates=True) if PRICES_CSV.exists() else pd.DataFrame()
    if not prices.empty:
        prices = completed_days_only(prices)  # in case the file was saved mid-session
    fred = pd.read_csv(FRED_CSV, index_col="Date", parse_dates=True) if FRED_CSV.exists() else pd.DataFrame()
    # Ignore series the site no longer uses, in case an older saved file has them.
    fred = fred[[c for c in fred.columns if c in FRED_SERIES]]
    # Every expected column always exists, empty if it never downloaded, so a
    # page can look any of them up without crashing.
    if not prices.empty:
        prices = prices.reindex(columns=list(TICKERS))
    if not fred.empty:
        fred = fred.reindex(columns=list(FRED_SERIES))
    return prices, fred


# --------------------------------------------------------------------------
# Run everything
# --------------------------------------------------------------------------

def main() -> None:
    print(f"Downloading {len(TICKERS)} tickers from Yahoo Finance and {len(FRED_SERIES)} series from FRED...")
    prices, failed_prices, fred, failed_fred = download_all()

    pd.set_option("display.width", 140)
    pd.set_option("display.max_columns", 10)

    print("\n=== Summary ===")
    print(f"Prices: {prices.shape[1]}/{len(TICKERS)} loaded", end="")
    if not prices.empty:
        print(f", {prices.index.min().date()} to {prices.index.max().date()} -> {PRICES_CSV.relative_to(PROJECT_DIR)}")
    else:
        print()
    if failed_prices:
        print(f"  Failed: {', '.join(failed_prices)}")

    print(f"FRED:   {fred.shape[1]}/{len(FRED_SERIES)} loaded", end="")
    if not fred.empty:
        print(f", {fred.index.min().date()} to {fred.index.max().date()} -> {FRED_CSV.relative_to(PROJECT_DIR)}")
    else:
        print()
    if failed_fred:
        print(f"  Failed: {', '.join(failed_fred)}")

    if not prices.empty:
        print("\n=== Price returns (%) ===")
        print(calculate_changes(prices, "percent").round(2).to_string())
    if not fred.empty:
        print("\n=== Rate changes (percentage points) ===")
        print(calculate_changes(fred, "points").round(2).to_string())


if __name__ == "__main__":
    main()
