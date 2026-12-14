import streamlit as st

st.set_page_config(page_title="Rates & Credit | Market & Credit Pulse", page_icon="🏦", layout="wide")

st.title("Rates & Credit")


def get_fred_key():
    """Read the FRED API key from .streamlit/secrets.toml (never hard-code it)."""
    key = st.secrets.get("FRED_API_KEY", "")
    if not key or key == "paste-your-key-here":
        return None
    return key


if get_fred_key():
    st.success("FRED API key found.")
else:
    st.warning("No FRED API key yet. Add it to .streamlit/secrets.toml (see the README).")

st.info("Coming soon: Treasury yields and credit spreads (via FRED).")
