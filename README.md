# Market & Credit Pulse

A weekly recap of stocks, interest rates, and credit markets, with my own commentary.
Built with Python and Streamlit.

## Pages

- **Home**: overview and this week's headline numbers
- **Equities**: major stock index performance (Yahoo Finance via `yfinance`)
- **Rates & Credit**: Treasury yields and bank lending (FRED via `fredapi`), bond and bank ETFs, and links
  to credit spreads (ICE doesn't allow those numbers to be republished, so never add them to the site).  
  The corporate spread shown is calculated from the U.S. Treasury's public-domain corporate bond curve,
  next to the Federal Reserve Board's broad spread and the New York Fed's bond market stress index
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

## Weekly commentary (every Monday)

1. Add `commentary/YYYY-MM-DD.md`, named for the Friday the week ends, with
   `## Equities`, `## Rates`, `## Credit` and the other sections.
2. At the bottom, update the hidden Fed odds line with this week's number
   from CME FedWatch (or a news report of it). The Rates & Credit page reads
   it from the newest commentary file:

   `<!-- fed-odds: 69% chance of another 25 bp hike | meeting=2027-01-27 | source=CME FedWatch via Reuters | as_of=Dec 11 | url=https://... -->`

   `meeting` is the next Fed decision date; the line is hidden on the site
   once that meeting has passed.
3. Push. The site picks it up within a minute or two.

## Hosting (Streamlit Community Cloud, free)

The site runs free on [Streamlit Community Cloud](https://share.streamlit.io)
at a `.streamlit.app` address, deployed from the `main` branch with
`Home.py` as the main file. The FRED and Anthropic keys are pasted into the
app's **Secrets** setting there (same format as `.streamlit/secrets.toml`),
never into the repo.

- **Data:** the server starts with no data. The first visit downloads it, and
  after that it refreshes in the background whenever the saved data is more
  than 6 hours old (`REFRESH_AFTER_HOURS` in `data.py`).
- **News:** sector headlines and AI summaries refresh once a day, under the
  10-cent daily AI cap in `summaries.py`.
- **Sleep:** Community Cloud puts apps to sleep after a stretch with no
  visitors. The next visitor clicks the wake-up button and waits about a minute.
