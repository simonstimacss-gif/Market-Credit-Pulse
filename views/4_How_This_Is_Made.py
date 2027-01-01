"""How This Is Made: how I built the site with Claude Code, and the data and methods behind it."""

import streamlit as st

st.set_page_config(page_title="How This Is Made | Market & Credit Pulse", layout="wide")

SERIF = 'Georgia, "Times New Roman", serif'
INK = "#16191d"
RULE = "#d6d8dc"
MUTED = "#5b6573"

st.markdown(
    f"""
    <style>
    .mast {{ border-top: 2px solid {INK}; border-bottom: 1px solid {INK}; padding: 7px 0; margin: 4px 0 18px 0;
             font-size: 0.78rem; letter-spacing: 0.06em; text-transform: uppercase; color: {INK}; }}
    div.st-key-howto {{ max-width: 760px; }}
    div.st-key-howto h2 {{ font-family: {SERIF}; font-size: 1.45rem; font-weight: 700; color: {INK};
                           border-top: 1px solid {INK}; padding: 14px 0 2px 0; margin-top: 22px; }}
    div.st-key-howto h3 {{ font-size: 0.8rem; letter-spacing: 0.08em; text-transform: uppercase; color: {MUTED};
                           font-weight: 700; margin: 14px 0 2px 0; padding: 0; }}
    div.st-key-howto p, div.st-key-howto li {{ font-family: {SERIF}; font-size: 1.05rem; line-height: 1.7;
                                               color: {INK}; font-variant-numeric: lining-nums; }}
    div.st-key-howto table {{ font-size: 0.92rem; border-collapse: collapse; width: 100%; }}
    div.st-key-howto th {{ text-align: left; border-bottom: 2px solid {INK}; padding: 6px 8px 6px 0; font-size: 0.78rem;
                           text-transform: uppercase; letter-spacing: 0.05em; color: {MUTED}; }}
    div.st-key-howto td {{ border-bottom: 1px solid {RULE}; padding: 7px 8px 7px 0; vertical-align: top; }}
    div.st-key-howto th, div.st-key-howto td {{ border-left: none; border-right: none; border-top: none; }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("How This Is Made")
st.markdown('<div class="mast">Tools, data and methods behind the site</div>', unsafe_allow_html=True)

with st.container(key="howto"):
    st.markdown(
        """
I'm a finance student, not a software engineer. I built this site with **Claude Code**, Anthropic's AI
coding assistant, which runs on my computer and can read, write and run code in my project folder.
Working with it felt less like using a website builder and more like directing a developer: I decided
what the site should be, it wrote the code, and I reviewed every step before anything went live.

## How I worked with Claude Code

I built the site in a few sessions, one piece at a time. Each step started with me describing what
I wanted in plain English, for example "build the Rates & Credit page with the investment-grade and
high-yield spreads, a yield curve chart with the inverted stretch shaded, and a credit stress gauge."
Claude Code then wrote the Python, ran the site on my machine, took screenshots on desktop and phone
sizes, and showed me the result. Nothing was pushed to GitHub until I said so.

### What I decided

- **What the site covers** and what goes on each page: the indexes, sectors, rates, spreads and bank
  data I think a credit-focused recap needs.
- **The design.** My first version looked like a template, so I asked for something closer to a bank
  research note: serif headlines, thin rules, dense tables, and real numbers up front.
- **The AI budget.** Early testing cost more than I wanted, so I set a hard cap of 10 cents a day and
  had Claude Code switch the article summaries to a cheaper model.
- **How the numbers are calculated**, such as using end price ÷ start price − 1 for returns and
  dividend-adjusted closes (total return).
- **What the commentary says.** The weekly write-up is mine. Claude helps me draft and organize it,
  but I edit it and decide what it argues.

### What Claude Code did

- Wrote and debugged all of the code: data downloads, calculations, charts, page layouts and the
  phone version.
- Kept my API keys out of GitHub, and checked that no key was in any file before every push.
- Tested each page in a browser at desktop and phone sizes before showing me.
- Checked my commentary against the data. It caught that "every sector declined" was only true if the
  week ran through Monday, so I fixed the line to match the Friday-to-Friday week. It also built me a
  spreadsheet of every number I cited so I could check them myself. When I wrote my own view of the
  market, it checked each claim too: it pointed out that credit premiums had actually risen, not fallen,
  and that defaults hadn't picked up yet, so I reworded both to match the facts.

### What I learned

The AI is fast, but it's only as good as the questions you ask and the checking you do. The most
useful moments were when I pushed back: on the look of the site, on what a chart should show, and on
whether a number really said what I wrote. Every figure on this site traces back to a public source.

## Data and methods

| What | Source | How it's used |
|---|---|---|
| Stock indexes, sector ETFs, oil, gold, the dollar, bond and bank ETFs | Yahoo Finance, via the `yfinance` library | Daily dividend-adjusted closes |
| Treasury yields (2-year, 10-year) and the yield curve | Federal Reserve Board (yields) and St. Louis Fed (curve), via FRED | Daily |
| The Fed's target range for the fed funds rate (and the effective rate) | Federal Reserve, via FRED | Daily |
| Fed meeting (FOMC) dates | Federal Reserve meeting calendar | Entered by hand |
| Market odds of the next Fed move | CME FedWatch, as reported by Reuters | Entered by hand each week, with its date |
| Corporate credit spread, bonds rated A or better | U.S. Treasury high-quality corporate bond curve and Federal Reserve 10-year Treasury yield, via FRED | Monthly averages; 10-year corporate spot rate minus 10-year Treasury yield |
| Broad corporate credit spread | Federal Reserve Board ([FEDS Notes](https://www.federalreserve.gov/econres/notes/feds-notes/updating-the-recession-risk-and-the-excess-bond-premium-20161006.html)) | Monthly |
| Junk bond and investment-grade stress | New York Fed, [Corporate Bond Market Distress Index](https://www.newyorkfed.org/research/policy/cmdi) | Weekly scores, published monthly; the percentile is my own calculation |
| Corporate credit spreads: investment grade, high yield, and by rating | ICE BofA indexes, on FRED | Linked only. ICE owns these numbers and doesn't allow them to be republished without written approval |
| Bank lending standards | Federal Reserve Senior Loan Officer Survey, via FRED | Quarterly |
| Inflation (consumer prices), in the commentary | U.S. Bureau of Labor Statistics CPI, via FRED, and news reports of each release (CNBC) | Monthly; 12-month rates use CPI that is not seasonally adjusted |
| News and outside research in the commentary | Yahoo Finance, CNBC, Reuters, Moody's and the Federal Reserve | Linked in the text wherever it's used |
| Sector news | Yahoo Finance headlines | Past 7 days, refreshed once a day |

- **Price changes** are end price ÷ start price − 1. Weekly compares with the last close at least 7 days
  earlier, monthly with one month earlier, and YTD with December 31.
- **Yields** change in percentage points (pp), so 4.50% to 4.75% is +0.25 pp.
- **Key points today** (top of Equities and Rates & Credit) are written by Claude Haiku from the page's
  own numbers plus the last two days of market headlines from Yahoo Finance. Before a point is shown,
  the site checks that every number in it appears in the data or in the linked story, and drops any
  point that fails. They refresh when a new day starts or new data arrives, well under a cent a day,
  inside the same 10-cent daily cap. If the AI isn't available, Rates & Credit shows its rule-based
  readings instead.
- **The daily stock read** (Bullish, Leaning bullish, Neutral, Leaning bearish or Bearish, top right of
  Equities) is set by simple rules. Six signals each count +1 or −1: the S&P 500's move on the day
  (±0.5%) and on the week (±1%), whether it sits above its 50-day average, how many of the 11 sectors
  rose on the week (8 or more, or 3 or fewer), the VIX's weekly move (±5%), and whether the day's
  headlines read positive or negative (judged by Claude alongside the key points). A total of 3 or more
  reads "Bullish", 1 or 2 "Leaning bullish", 0 "Neutral", and the same on the bearish side.
- **The credit label** (Tightening, Leaning tighter, Steady or Easing, top right of Rates & Credit) is
  set by simple rules from the latest data, not by AI. It counts four signals: where the New York Fed's junk bond stress index ranks since 2005
  (top or bottom quarter), its change over four weeks (0.05 or more), whether more banks are tightening than
  easing business loan standards in the Fed's survey, and whether regional bank stocks moved more than 3% on
  the week. Each counts +1 for tighter or −1 for easier. A total of 3 or more reads "Tightening", 1 or 2
  "Leaning tighter", 0 or −1 "Steady", and −2 or lower "Easing". Until late December 2026 it used three
  signals from ICE's credit spreads, which were removed along with those numbers.
- **High yield by rating** explains the BB, single-B and CCC & lower groups and links to each spread. The
  gap between CCC and BB is worth watching because stress usually shows up first in the weakest borrowers.
- **Latest rates and credit news** (Rates & Credit) pulls the newest stories from the Yahoo Finance
  feeds for high-yield, investment-grade, loan and Treasury bond funds and regional banks, keeps the
  ones whose headline is about bonds, rates, credit or banks, and refreshes every few hours. Each story
  gets the same AI summary and student takeaway as the sector news, written once per article.
- **Sector news and summaries** refresh once a day. Each article is summarized by Claude Haiku from its
  text, for college students, only once, and AI use is capped at 10 cents a day. If the cap is hit,
  the site shows Yahoo's own blurbs instead.
- **If a source is down**, the site keeps the last number it downloaded and tries again about 30 minutes later.
- **Dates.** Stocks are dated by the S&P 500's last completed close. Before the 4pm ET close, the site
  shows the previous day's close, never a half-finished day. Treasury yields
  carry their own date, from their last reading, because FRED data often runs a day or more
  behind stocks and doesn't always update on the same day.
- **The markets pages** (Home, Equities, Rates & Credit) refresh every 6 hours and after each close, so
  they move day to day. **The commentary** is weekly and always covers a Friday-to-Friday week, with charts
  drawn from the data as it stood that Friday.

## Terms and privacy

- **FRED.** This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of
  St. Louis. By using this site, you agree to be bound by the [FRED® API Terms of Use](https://fred.stlouisfed.org/docs/api/terms_of_use.html).
- **Privacy.** This site doesn't ask for or store personal information. It's hosted on Streamlit Community
  Cloud, which may collect usage data under its [own privacy policy](https://streamlit.io/privacy-policy).

## Built with

Python, Streamlit, pandas, Plotly, yfinance, fredapi, the Anthropic API, and Claude Code.

*Not investment advice. This is a student project.*
        """
    )
