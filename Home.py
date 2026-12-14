import streamlit as st

st.set_page_config(page_title="Market & Credit Pulse", page_icon="📈", layout="wide")

st.title("Market & Credit Pulse")
st.caption("A weekly recap of stocks, interest rates, and credit markets, with my own commentary.")

st.subheader("This week at a glance")
st.info("Coming soon: headline numbers for stocks, rates, and credit spreads.")

st.markdown(
    """
    Use the menu on the left to explore:

    - **Equities**: how the major stock indexes moved this week
    - **Rates & Credit**: Treasury yields and corporate credit spreads
    - **Commentary**: my take on what happened and why it matters
    - **How This Is Made**: data sources and methods
    """
)
