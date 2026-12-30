"""
Commentary: my weekly write-up.

Each week's commentary is a Markdown file in the commentary/ folder, named by
the week-ending date (for example commentary/2026-12-11.md). To publish a new
week, add a new file there.

  /Commentary                    the list of every week, newest first
  /Commentary?week=2026-12-11    that week's commentary on its own page

On a week's page, each "## Section" gets a key chart beside it, drawn from the
data as it stood on that week-ending date, so old weeks keep their own charts.
"""

import re
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data import data_version, load_saved_data
from style import CHART_CONFIG, CHART_LAYOUT, GREEN, MUTED, NAVY, RED

st.set_page_config(page_title="Commentary | Market & Credit Pulse", layout="wide")

FOLDER = Path(__file__).resolve().parent.parent / "commentary"
SERIF = 'Georgia, "Times New Roman", serif'
INK = "#16191d"
RULE = "#d6d8dc"

st.markdown(
    f"""
    <style>
    .mast {{ border-top: 2px solid {INK}; border-bottom: 1px solid {INK}; padding: 7px 0; margin: 4px 0 18px 0;
             display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px 20px;
             font-size: 0.78rem; letter-spacing: 0.06em; text-transform: uppercase; color: {INK}; }}
    .sec-head {{ font-family: {SERIF}; font-size: 1.45rem; font-weight: 700; color: {INK};
                 border-top: 1px solid {INK}; padding-top: 14px; margin-top: 22px; font-variant-numeric: lining-nums; }}
    div[class*="st-key-body_"] p {{ font-family: {SERIF}; font-size: 1.08rem; line-height: 1.7; color: {INK};
                                    font-variant-numeric: lining-nums; }}
    div[class*="st-key-body_"] a, .archive a {{ color: {NAVY}; text-decoration: underline; text-underline-offset: 3px; }}
    .chart-label {{ font-size: 0.72rem; letter-spacing: 0.06em; text-transform: uppercase; color: {MUTED};
                    margin: 6px 0 2px 0; font-weight: 600; }}
    .chart-note {{ font-size: 0.78rem; color: {MUTED}; line-height: 1.45; }}
    .disclaimer {{ font-family: {SERIF}; font-style: italic; color: {MUTED}; margin-top: 26px;
                   border-top: 1px solid {RULE}; padding-top: 12px; }}
    .back a {{ font-size: 0.85rem; color: {NAVY}; }}

    .archive-row {{ border-top: 1px solid {RULE}; padding: 16px 0 14px 0; }}
    .archive-row:first-child {{ border-top: none; padding-top: 4px; }}
    .archive-date {{ font-size: 0.74rem; letter-spacing: 0.08em; text-transform: uppercase; color: {MUTED}; }}
    .archive-title {{ font-family: {SERIF}; font-size: 1.35rem; font-weight: 700; margin: 2px 0 4px 0;
                      font-variant-numeric: lining-nums; }}
    .archive-title a {{ color: {INK}; text-decoration: none; }}
    .archive-title a:hover {{ text-decoration: underline; }}
    .archive-dek {{ font-family: {SERIF}; font-size: 1rem; color: #3d434b; line-height: 1.55; max-width: 760px;
                    font-variant-numeric: lining-nums; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------
# Reading the commentary files
# --------------------------------------------------------------------------

def week_files() -> list[Path]:
    return sorted(FOLDER.glob("*.md"), reverse=True) if FOLDER.exists() else []


def week_label(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def split_sections(text: str) -> tuple[list[tuple[str, str]], str]:
    """Split a write-up into (heading, body) pairs, plus the closing disclaimer if there is one."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)  # hidden notes, e.g. the Fed odds line
    sections, heading, lines = [], None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if heading is not None:
                sections.append((heading, "\n".join(lines).strip()))
            heading, lines = line[3:].strip(), []
        else:
            lines.append(line)
    if heading is not None:
        sections.append((heading, "\n".join(lines).strip()))

    disclaimer = ""
    if sections:
        last_heading, last_body = sections[-1]
        paragraphs = last_body.split("\n\n")
        final = paragraphs[-1].strip()
        if final.startswith("*") and final.endswith("*"):
            disclaimer = final.strip("*")
            sections[-1] = (last_heading, "\n\n".join(paragraphs[:-1]).strip())
    return sections, disclaimer


def first_sentence(text: str) -> str:
    plain = text.split("\n\n")[0]
    # A sentence ends at ". " after a lowercase letter or digit, so "U.S." doesn't cut it short.
    match = re.search(r"(?<=[a-z0-9)])\.\s", plain)
    return plain[: match.start() + 1] if match else plain


# --------------------------------------------------------------------------
# Data, as it stood on a given week-ending date
# --------------------------------------------------------------------------

@st.cache_data(ttl=3600)
def get_data(version: tuple):
    return load_saved_data(refresh=False)


prices, fred = get_data(data_version())
if prices.empty or fred.empty:
    get_data.clear()  # charts are skipped this time; don't keep an empty result for an hour


def week_change(table: pd.DataFrame, col: str, end: pd.Timestamp, kind: str) -> float | None:
    if col not in table:
        return None
    s = table[col].dropna()
    now, before = s[s.index <= end], s[s.index <= end - pd.Timedelta(days=7)]
    if now.empty or before.empty:
        return None
    a, b = now.iloc[-1], before.iloc[-1]
    return (a / b - 1) * 100 if kind == "pct" else a - b


def last_year(table: pd.DataFrame, col: str, end: pd.Timestamp) -> pd.Series:
    if col not in table:
        return pd.Series(dtype=float)
    s = table[col].dropna()
    return s[(s.index <= end) & (s.index > end - pd.DateOffset(years=1))]


def base_fig(height: int = 260, **extra) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(**{**CHART_LAYOUT, "height": height, "margin": dict(l=0, r=0, t=6, b=0),
                         "showlegend": False, **extra})
    fig.update_xaxes(fixedrange=True, showgrid=False, tickfont=dict(size=10))
    fig.update_yaxes(fixedrange=True, gridcolor=RULE, zeroline=False, tickfont=dict(size=10))
    return fig


def bars(items: list[tuple[str, float]], suffix: str = "%") -> go.Figure:
    items = sorted(items, key=lambda kv: kv[1])
    fig = base_fig(height=40 + 22 * len(items))
    fig.add_trace(go.Bar(
        x=[v for _, v in items], y=[k for k, _ in items], orientation="h",
        marker_color=[GREEN if v >= 0 else RED for _, v in items],
        hovertemplate="%{y}: %{x:+.2f}" + suffix + "<extra></extra>",
    ))
    fig.update_xaxes(ticksuffix=suffix, showgrid=True, gridcolor=RULE, zeroline=True, zerolinecolor=INK)
    return fig


SECTORS = {
    "XLK": "Tech", "XLF": "Financials", "XLV": "Health care", "XLE": "Energy", "XLY": "Discretionary",
    "XLP": "Staples", "XLI": "Industrials", "XLU": "Utilities", "XLB": "Materials", "XLRE": "Real estate",
    "XLC": "Comm. services",
}


def chart_equities(end):
    moves = [(n, week_change(prices, t, end, "pct")) for t, n in SECTORS.items()]
    moves = [(n, v) for n, v in moves if v is not None]
    return "Sector returns, week", bars(moves), "S&P 500 sector ETFs. Source: Yahoo Finance."


def chart_rates(end):
    curve = last_year(fred, "T10Y2Y", end)
    fig = base_fig()
    fig.add_trace(go.Scatter(x=curve.index, y=curve, line=dict(color=INK, width=1.6),
                             hovertemplate="%{x|%b %d}: %{y:+.2f} pp<extra></extra>"))
    fig.add_hline(y=0, line=dict(color=RED, width=1, dash="dot"))
    fig.update_xaxes(tickformat="%b '%y", linecolor=INK)
    fig.update_yaxes(ticksuffix=" pp", tickformat=".2f")
    return ("Yield curve (10-yr minus 2-yr), past year", fig,
            "Below the dotted line, the curve is inverted. Source: FRED.")


def chart_credit(end):
    fig = base_fig(showlegend=True, hovermode="x unified",
                   legend=dict(orientation="h", x=0, y=1.12, font=dict(size=10), bgcolor="rgba(0,0,0,0)"))
    fig.update_layout(margin=dict(l=0, r=0, t=26, b=0))
    for ticker, name, color in [("HYG", "High yield (HYG)", RED), ("LQD", "Investment grade (LQD)", NAVY)]:
        s = last_year(prices, ticker, end)
        if s.empty:
            continue
        s = (s / s.iloc[0] - 1) * 100
        fig.add_trace(go.Scatter(x=s.index, y=s, name=name, line=dict(color=color, width=1.6),
                                 hovertemplate=ticker + ": %{y:+.1f}%<extra></extra>"))
    fig.update_xaxes(tickformat="%b '%y", linecolor=INK)
    fig.update_yaxes(ticksuffix="%", tickformat=".0f")
    return ("Corporate bond funds, past year", fig,
            "Total return of the HYG and LQD bond ETFs since the start of the chart. Source: Yahoo Finance.")


def chart_investors(end):
    assets = [("S&P 500", "^GSPC"), ("Nasdaq", "^IXIC"), ("Small caps", "^RUT"), ("Oil", "CL=F"),
              ("Gold", "GC=F"), ("Dollar", "DX-Y.NYB"), ("IG bonds", "LQD"), ("HY bonds", "HYG")]
    moves = [(n, week_change(prices, t, end, "pct")) for n, t in assets]
    moves = [(n, v) for n, v in moves if v is not None]
    return "The week across markets", bars(moves), "Weekly price change. Source: Yahoo Finance."


def chart_lending(end):
    s = fred["DRTSCILM"].dropna() if "DRTSCILM" in fred else pd.Series(dtype=float)
    s = s[s.index <= end].tail(8)
    labels = [f"{d.year} Q{(d.month - 1) // 3 + 1}" for d in s.index]
    fig = base_fig()
    fig.add_trace(go.Bar(x=labels, y=s, marker_color=[RED if v > 0 else GREEN for v in s],
                         text=[f"{v:+.0f}" for v in s], textposition="outside", textfont=dict(size=10),
                         hovertemplate="%{x}: %{y:+.1f}%<extra></extra>"))
    fig.update_yaxes(ticksuffix="%", zeroline=True, zerolinecolor=INK)
    fig.update_xaxes(tickangle=-45)
    return ("Banks tightening business loan standards", fig,
            "Net share of banks tightening (red) or easing (green). Source: Fed Senior Loan Officer Survey.")


def pick_chart(heading: str):
    h = heading.lower()
    if "invest" in h:
        return chart_investors
    if "credit" in h and "mean" in h:
        return chart_lending
    if "equit" in h or "stock" in h:
        return chart_equities
    if "rate" in h:
        return chart_rates
    if "credit" in h:
        return chart_credit
    return None


# --------------------------------------------------------------------------
# Page: one week, or the list of weeks
# --------------------------------------------------------------------------

files = week_files()
by_date = {f.stem: f for f in files}
week = st.query_params.get("week")

if week in by_date:
    path = by_date[week]
    d = date.fromisoformat(week)
    end = pd.Timestamp(d)
    sections, disclaimer = split_sections(path.read_text(encoding="utf-8"))

    st.markdown('<div class="back"><a href="/Commentary" target="_self">← All commentary</a></div>',
                unsafe_allow_html=True)
    st.title(f"Week ending {week_label(d)}")
    st.markdown(
        '<div class="mast"><span>Weekly market and credit commentary</span>'
        f"<span>{len(sections)} sections</span></div>",
        unsafe_allow_html=True,
    )

    for i, (heading, body) in enumerate(sections):
        st.markdown(f'<div class="sec-head">{heading}</div>', unsafe_allow_html=True)
        maker = pick_chart(heading)
        text_col, chart_col = st.columns([1.35, 1], gap="large")
        with text_col:
            with st.container(key=f"body_{i}"):
                st.markdown(body)
        if maker is not None:
            with chart_col:
                try:
                    label, fig, note = maker(end)
                    st.markdown(f'<div class="chart-label">{label}</div>', unsafe_allow_html=True)
                    st.plotly_chart(fig, config=CHART_CONFIG, width="stretch", key=f"chart_{i}")
                    st.markdown(f'<div class="chart-note">{note}</div>', unsafe_allow_html=True)
                except Exception:
                    pass  # a missing series shouldn't take the write-up down with it

    if disclaimer:
        st.markdown(f'<div class="disclaimer">{disclaimer}</div>', unsafe_allow_html=True)

else:
    st.title("Commentary")
    st.markdown(
        '<div class="mast"><span>Weekly market and credit commentary</span>'
        f"<span>{len(files)} {'week' if len(files) == 1 else 'weeks'}</span></div>",
        unsafe_allow_html=True,
    )
    if not files:
        st.info("Coming soon: my weekly write-up on markets and credit.")
        st.stop()

    rows = []
    for f in files:
        d = date.fromisoformat(f.stem)
        sections, _ = split_sections(f.read_text(encoding="utf-8"))
        dek = first_sentence(sections[0][1]) if sections else ""
        # Strip Markdown links from the teaser: [text](url) -> text
        dek = re.sub(r"\s*\(\[[^\]]*\]\([^)]*\)\)", "", dek)
        dek = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", dek)
        topics = " · ".join(h for h, _ in sections)
        rows.append(
            f'<div class="archive-row"><div class="archive-date">{topics}</div>'
            f'<div class="archive-title"><a href="/Commentary?week={f.stem}" target="_self">'
            f"Week ending {week_label(d)}</a></div>"
            f'<div class="archive-dek">{dek}</div>'
            f'<div class="archive"><a href="/Commentary?week={f.stem}" target="_self">Read the full commentary</a></div>'
            "</div>"
        )
    st.markdown("".join(rows), unsafe_allow_html=True)
