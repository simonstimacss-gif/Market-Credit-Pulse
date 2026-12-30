"""
The site's front door. Run the site with:  streamlit run Home.py

This file sets up what every page shares: the logo, the navigation bar
across the top, and the footer. The pages themselves live in views/.
"""

import importlib
import os
import sys
from datetime import date

import streamlit as st

# When new code is pushed, Streamlit Cloud reruns the pages but can keep the
# old copy of the site's own helper modules in memory, so a page asking for a
# new name gets an ImportError. Reload any helper whose file has changed since
# it was loaded (the entry file runs before every page, so this always runs first).
for _name in ("style", "data", "summaries", "keypoints", "news"):
    _module = sys.modules.get(_name)
    if _module is None:
        continue
    _mtime = os.path.getmtime(_module.__file__)
    if getattr(_module, "_loaded_mtime", None) != _mtime:
        _module = importlib.reload(_module)
        _module._loaded_mtime = _mtime

st.set_page_config(
    page_title="Market & Credit Pulse",
    page_icon="assets/icon.svg",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.logo("assets/logo.svg", size="large")

# Site-wide look: top bar with a navy line under it, and the footer.
st.markdown(
    """
    <style>
    header[data-testid="stHeader"] {
        border-bottom: 1px solid #16191d;
        background: #ffffff;
    }
    /* Navigation links in the top bar */
    header[data-testid="stHeader"] a[data-testid="stTopNavLink"] span,
    header[data-testid="stHeader"] [data-testid="stTopNavLink"] span {
        font-weight: 600;
        letter-spacing: 0.01em;
    }
    [data-testid="stHeaderLogo"] { height: 2.3rem !important; width: auto !important; max-width: none !important; }
    [data-testid="stHeaderLogoContainer"], [data-testid="stHeaderLogoContainer"] > div {
        width: auto !important; max-width: none !important; overflow: visible !important;
    }
    [data-testid="stHeaderLogoContainer"] { margin-right: 1.6rem !important; flex-shrink: 0 !important; }
    .block-container { padding-top: 5rem; }
    h1 { font-family: Georgia, "Times New Roman", serif !important; font-weight: 700 !important; letter-spacing: -0.01em; font-variant-numeric: lining-nums; }

    .site-footer {
        margin-top: 56px;
        padding: 22px 0 6px 0;
        border-top: 1px solid #e6e9ef;
        font-size: 0.8rem;
        color: #7a8494;
        line-height: 1.6;
    }
    .site-footer b { color: #2b2f36; }
    .site-footer a { color: #1f4e79; text-decoration: none; }
    .site-footer a:hover { text-decoration: underline; }
    .site-footer .cols { display: flex; flex-wrap: wrap; gap: 8px 36px; justify-content: space-between; }
    @media (max-width: 640px) {
        .block-container { padding-top: 4.2rem !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

pages = [
    st.Page("views/0_Home.py", title="Home", url_path="front", default=True),
    st.Page("views/1_Equities.py", title="Equities", url_path="Equities"),
    st.Page("views/2_Rates_&_Credit.py", title="Rates & Credit", url_path="Rates_&_Credit"),
    st.Page("views/3_Commentary.py", title="Commentary", url_path="Commentary"),
    st.Page("views/4_How_This_Is_Made.py", title="How This Is Made", url_path="How_This_Is_Made"),
]

page = st.navigation(pages, position="top")
page.run()

st.markdown(
    f"""
    <div class="site-footer">
      <div class="cols">
        <div><b>Market &amp; Credit Pulse</b><br>A weekly recap of stocks, rates and credit, written by a finance student.<br>
        By <b>Simon Stimac</b> &middot; <a href="https://www.linkedin.com/in/simon-stimac-7b885533a" target="_blank" rel="noopener">LinkedIn</a></div>
        <div>Data: Yahoo Finance, the Federal Reserve Bank of St. Louis (FRED), the Federal Reserve, the New York Fed, the U.S. Treasury and CME FedWatch (via Reuters).<br>This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.
        By using this site, you agree to be bound by the <a href="https://fred.stlouisfed.org/docs/api/terms_of_use.html" target="_blank" rel="noopener">FRED® API Terms of Use</a>.<br>
        Not investment advice. &copy; {date.today().year} Market &amp; Credit Pulse.</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)
