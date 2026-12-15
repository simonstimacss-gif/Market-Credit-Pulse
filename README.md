# Market & Credit Pulse

A weekly recap of stocks, interest rates, and credit markets, with my own commentary.
Built with Python and Streamlit.

## Pages

- **Home**: overview and this week's headline numbers
- **Equities**: major stock index performance (Yahoo Finance via `yfinance`)
- **Rates & Credit**: Treasury yields and credit spreads (FRED via `fredapi`)
- **Commentary**: my weekly write-up
- **How This Is Made**: data sources and methods

## Setup (Windows, PowerShell)

1. Open PowerShell in this folder.
2. Create and activate the virtual environment (skip the first line if `.venv` already exists):

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks the activate script, run this once, then try again:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

3. Install the packages:

   ```powershell
   pip install -r requirements.txt
   ```

4. Add your FRED API key (free at https://fred.stlouisfed.org/docs/api/api_key.html).
   Open `.streamlit/secrets.toml` and replace the placeholder:

   ```toml
   FRED_API_KEY = "your-real-key"
   ```

   This file is listed in `.gitignore`, so it is never pushed to GitHub.
   `.streamlit/secrets.toml.example` is the safe, key-free template that *is* shared.

5. Download the latest data (saves `data/prices.csv` and `data/fred.csv`, which are not committed):

   ```powershell
   python data.py
   ```

6. Run the app:

   ```powershell
   streamlit run Home.py
   ```

   It opens at http://localhost:8501. Press `Ctrl+C` in PowerShell to stop it.

## Project layout

```
market-credit-pulse/
├── Home.py                      # Entry point: logo, top navigation bar, footer
├── views/                       # The site's pages (listed in the top bar by Home.py)
│   ├── 0_Home.py                # Front page
│   ├── 1_Equities.py
│   ├── 2_Rates_&_Credit.py
│   ├── 3_Commentary.py
│   └── 4_How_This_Is_Made.py
├── assets/                      # Logo
├── data.py                      # Downloads market data
├── style.py                     # Shared colors and styles
├── .streamlit/
│   ├── config.toml              # Theme and server settings
│   ├── secrets.toml             # Your FRED key (private, git-ignored)
│   └── secrets.toml.example     # Template without a real key
├── requirements.txt
├── .gitignore
└── README.md
```

*Not investment advice. This is a student project.*
