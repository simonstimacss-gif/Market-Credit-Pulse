import streamlit as st

st.set_page_config(page_title="How This Is Made | Market & Credit Pulse", page_icon="🛠️", layout="wide")

st.title("How This Is Made")
st.markdown(
    """
    - **Built with:** Python and Streamlit
    - **Stock data:** Yahoo Finance, via the `yfinance` library
    - **Rates and credit data:** Federal Reserve Bank of St. Louis (FRED), via `fredapi`
    - **Charts:** Plotly

    *Not investment advice. This is a student project.*
    """
)
