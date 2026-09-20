# # # import yfinance as yf
# # # import pandas as pd
# # # from pathlib import Path
# # # from datetime import datetime

# # # RAW_DIR = Path("data/raw")
# # # TICKERS = {
# # #     "xauusd": "GC=F",
# # #     "dxy": "DX-Y.NYB",
# # #     "usdinr": "USDINR=X",
# # #     "oil_wti": "CL=F",
# # # }

# # # def fetch_yfinance_series(name: str, ticker: str, period: str = "10y"):
# # #     df = yf.download(ticker, period=period, interval="1d", progress=False)
# # #     df = df.reset_index()[["Date", "Close"]].rename(columns={"Date": "date", "Close": "value"})
# # #     df["source"] = ticker
# # #     out_dir = RAW_DIR / "market" / name
# # #     out_dir.mkdir(parents=True, exist_ok=True)
# # #     df.to_csv(out_dir / f"{name}_{datetime.now().date()}.csv", index=False)
# # #     return df

# # # def fetch_mcx_bhavcopy(date_str: str):
# # #     # date_str format: DDMMYYYY, per MCX's bhavcopy URL convention
# # #     url = f"https://www.mcxindia.com/backpage.aspx/GetBhavcopy?date={date_str}"
# # #     df = pd.read_csv(url)  # verify exact param/format against the live bhavcopy page before relying on this
# # #     out_dir = RAW_DIR / "market" / "mcx"
# # #     out_dir.mkdir(parents=True, exist_ok=True)
# # #     df.to_csv(out_dir / f"mcx_bhavcopy_{date_str}.csv", index=False)
# # #     return df

# # # def run():
# # #     for name, ticker in TICKERS.items():
# # #         fetch_yfinance_series(name, ticker)

# # # if __name__ == "__main__":
# # #     run()


# # import yfinance as yf
# # import pandas as pd
# # from pathlib import Path
# # from datetime import datetime

# # PROJECT_ROOT = Path(__file__).resolve().parent.parent
# # RAW_DIR = PROJECT_ROOT / "data" / "raw"

# # TICKERS = {
# #     "xauusd": "GC=F",
# #     "dxy": "DX-Y.NYB",
# #     "usdinr": "USDINR=X",
# #     "oil_wti": "CL=F",
# # }

# # def fetch_yfinance_series(name: str, ticker: str, period: str = "10y"):
# #     df = yf.download(ticker, period=period, interval="1d", progress=False)
# #     df = df.reset_index()[["Date", "Close"]].rename(columns={"Date": "date", "Close": "value"})
# #     df["source"] = ticker
# #     out_dir = RAW_DIR / "market" / name
# #     out_dir.mkdir(parents=True, exist_ok=True)
# #     df.to_csv(out_dir / f"{name}_{datetime.now().date()}.csv", index=False)
# #     print(f"[{name}] saved {len(df)} rows")
# #     return df

# # def fetch_mcx_bhavcopy(date_str: str):
# #     # NOT YET VERIFIED — placeholder from Phase 1 planning, still needs testing
# #     # against the live mcxindia.com bhavcopy request before relying on this.
# #     url = f"https://www.mcxindia.com/backpage.aspx/GetBhavcopy?date={date_str}"
# #     df = pd.read_csv(url)
# #     out_dir = RAW_DIR / "market" / "mcx"
# #     out_dir.mkdir(parents=True, exist_ok=True)
# #     df.to_csv(out_dir / f"mcx_bhavcopy_{date_str}.csv", index=False)
# #     print(f"[mcx] saved {len(df)} rows")
# #     return df

# # def run():
# #     for name, ticker in TICKERS.items():
# #         fetch_yfinance_series(name, ticker)
# #     # fetch_mcx_bhavcopy() intentionally not called yet — needs verification first

# # if __name__ == "__main__":
# #     run()


# import requests
# import yfinance as yf
# import pandas as pd
# import json

# from pathlib import Path
# from datetime import datetime, date


# # ============================================================
# # PROJECT PATHS
# # ============================================================

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# RAW_DIR = PROJECT_ROOT / "data" / "raw"


# # ============================================================
# # YAHOO FINANCE MARKET DATA
# # ============================================================

# TICKERS = {
#     "xauusd": "GC=F",        # Gold Futures
#     "dxy": "DX-Y.NYB",       # US Dollar Index
#     "usdinr": "USDINR=X",    # USD/INR
#     "oil_wti": "CL=F",       # WTI Crude Oil Futures
# }


# # ============================================================
# # MCX CONFIGURATION
# # ============================================================

# MCX_RAW_DIR = RAW_DIR / "market" / "mcx"

# MCX_PAGE_URL = (
#     "https://www.mcxindia.com/market-data/bhavcopy"
# )

# MCX_API_URL = (
#     "https://www.mcxindia.com/"
#     "market-data/bhavcopy/GetDateWiseBhavCopy"
# )

# MCX_HEADERS = {
#     "User-Agent": (
#         "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
#         "AppleWebKit/537.36 (KHTML, like Gecko) "
#         "Chrome/120.0.0.0 Safari/537.36"
#     ),
#     "Accept": "application/json, text/plain, */*",
#     "Accept-Language": "en-US,en;q=0.9",
#     "Referer": MCX_PAGE_URL,
#     "Origin": "https://www.mcxindia.com",
#     "X-Requested-With": "XMLHttpRequest",
#     "Connection": "keep-alive",
# }

# MCX_TIMEOUT = 30


# # ============================================================
# # YAHOO FINANCE FETCHER
# # ============================================================

# def fetch_yfinance_series(
#     name: str,
#     ticker: str,
#     period: str = "10y"
# ):
#     """
#     Fetch daily historical data from Yahoo Finance
#     and save it as a CSV file.
#     """

#     try:
#         print(f"[{name}] fetching {ticker}...")

#         df = yf.download(
#             ticker,
#             period=period,
#             interval="1d",
#             progress=False,
#             auto_adjust=False,
#         )

#         # ----------------------------------------------------
#         # Check for empty response
#         # ----------------------------------------------------

#         if df.empty:
#             print(f"[{name}] no data returned")
#             return None

#         # ----------------------------------------------------
#         # Reset index
#         # ----------------------------------------------------

#         df = df.reset_index()

#         # ----------------------------------------------------
#         # Handle yfinance MultiIndex
#         # ----------------------------------------------------

#         if isinstance(df.columns, pd.MultiIndex):
#             df.columns = [
#                 column[0]
#                 if isinstance(column, tuple)
#                 else column
#                 for column in df.columns
#             ]

#         # ----------------------------------------------------
#         # Keep Date + Close
#         # ----------------------------------------------------

#         df = df[["Date", "Close"]].copy()

#         df.rename(
#             columns={
#                 "Date": "date",
#                 "Close": "value",
#             },
#             inplace=True,
#         )

#         # ----------------------------------------------------
#         # Add source
#         # ----------------------------------------------------

#         df["source"] = ticker

#         # ----------------------------------------------------
#         # Output directory
#         # ----------------------------------------------------

#         out_dir = RAW_DIR / "market" / name

#         out_dir.mkdir(
#             parents=True,
#             exist_ok=True,
#         )

#         # ----------------------------------------------------
#         # Output file
#         # ----------------------------------------------------

#         output_file = (
#             out_dir
#             / f"{name}_{datetime.now().date()}.csv"
#         )

#         # ----------------------------------------------------
#         # Save CSV
#         # ----------------------------------------------------

#         df.to_csv(
#             output_file,
#             index=False,
#         )

#         print(
#             f"[{name}] saved {len(df)} rows"
#         )

#         print(
#             f"[{name}] file -> {output_file}"
#         )

#         return df

#     except Exception as e:

#         print(
#             f"[{name}] FAILED: {e}"
#         )

#         return None


# # ============================================================
# # MCX BHAVCOPY FETCHER
# # ============================================================

# def fetch_mcx_bhavcopy(for_date: date = None):
#     """
#     Fetch MCX date-wise Bhavcopy.

#     MCX response structure:
#     {
#         "IsSuccess": true/false,
#         "Message": "...",
#         "Data": [...],
#         "Metadata": ...
#     }
#     """

#     if for_date is None:
#         for_date = datetime.now().date()

#     date_str = for_date.strftime("%d/%m/%Y")

#     print(
#         f"\n[mcx] fetching Bhavcopy for {date_str}..."
#     )

#     # --------------------------------------------------------
#     # MCX URLs
#     # --------------------------------------------------------

#     page_url = (
#         "https://www.mcxindia.com/market-data/bhavcopy"
#     )

#     api_url = (
#         "https://www.mcxindia.com/"
#         "market-data/bhavcopy/GetDateWiseBhavCopy"
#     )

#     # --------------------------------------------------------
#     # Headers
#     # --------------------------------------------------------

#     headers = {
#         "User-Agent": (
#             "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
#             "AppleWebKit/537.36 (KHTML, like Gecko) "
#             "Chrome/120.0.0.0 Safari/537.36"
#         ),
#         "Accept": (
#             "application/json, text/plain, */*"
#         ),
#         "Accept-Language": "en-US,en;q=0.9",
#         "Referer": page_url,
#         "Origin": "https://www.mcxindia.com",
#         "X-Requested-With": "XMLHttpRequest",
#         "Connection": "keep-alive",
#     }

#     # --------------------------------------------------------
#     # Output directory
#     # --------------------------------------------------------

#     out_dir = RAW_DIR / "market" / "mcx"

#     out_dir.mkdir(
#         parents=True,
#         exist_ok=True
#     )

#     try:

#         # ====================================================
#         # CREATE SESSION
#         # ====================================================

#         session = requests.Session()

#         session.headers.update(headers)

#         # ====================================================
#         # STEP 1 — OPEN MCX PAGE
#         # ====================================================

#         page_response = session.get(
#             page_url,
#             timeout=MCX_TIMEOUT
#         )

#         print(
#             f"[mcx] page status: "
#             f"{page_response.status_code}"
#         )

#         # ====================================================
#         # STEP 2 — REQUEST BHAVCOPY
#         # ====================================================

#         params = {
#             "InstrumentName": "ALL",
#             "fromDate": date_str
#         }

#         response = session.get(
#             api_url,
#             params=params,
#             timeout=MCX_TIMEOUT
#         )

#         print(
#             f"[mcx] API status: "
#             f"{response.status_code}"
#         )

#         # ====================================================
#         # HANDLE HTTP ERRORS
#         # ====================================================

#         if response.status_code == 403:

#             debug_path = (
#                 out_dir /
#                 f"mcx_403_DEBUG_{for_date}.txt"
#             )

#             debug_path.write_text(
#                 response.text[:10000],
#                 encoding="utf-8"
#             )

#             print(
#                 "[mcx] 403 Forbidden returned by MCX"
#             )

#             print(
#                 f"[mcx] debug file -> {debug_path}"
#             )

#             return None

#         response.raise_for_status()

#         # ====================================================
#         # STEP 3 — PARSE JSON
#         # ====================================================

#         try:

#             response_json = response.json()

#         except ValueError:

#             debug_path = (
#                 out_dir /
#                 f"mcx_RAW_DEBUG_{for_date}.txt"
#             )

#             debug_path.write_text(
#                 response.text[:10000],
#                 encoding="utf-8"
#             )

#             print(
#                 "[mcx] response was not valid JSON"
#             )

#             print(
#                 f"[mcx] raw response -> {debug_path}"
#             )

#             return None

#         # ====================================================
#         # STEP 4 — CHECK MCX API STATUS
#         # ====================================================

#         is_success = response_json.get(
#             "IsSuccess",
#             False
#         )

#         message = response_json.get(
#             "Message",
#             ""
#         )

#         print(
#             f"[mcx] IsSuccess: {is_success}"
#         )

#         print(
#             f"[mcx] Message: {message}"
#         )

#         # ----------------------------------------------------
#         # MCX says no data
#         # ----------------------------------------------------

#         if not is_success:

#             print(
#                 f"[mcx] no data returned for {date_str}"
#             )

#             if message:
#                 print(
#                     f"[mcx] MCX message: {message}"
#                 )

#             return None

#         # ====================================================
#         # STEP 5 — GET ACTUAL MARKET DATA
#         # ====================================================

#         data = response_json.get(
#             "Data"
#         )

#         if not data:

#             print(
#                 "[mcx] API reported success but "
#                 "Data is empty."
#             )

#             return None

#         # ====================================================
#         # STEP 6 — CONVERT DATA TO DATAFRAME
#         # ====================================================

#         if isinstance(data, list):

#             df = pd.DataFrame(data)

#         elif isinstance(data, dict):

#             df = pd.DataFrame(
#                 [data]
#             )

#         else:

#             print(
#                 "[mcx] unsupported Data format:"
#             )

#             print(
#                 type(data).__name__
#             )

#             return None

#         # ====================================================
#         # STEP 7 — VALIDATE DATAFRAME
#         # ====================================================

#         if df.empty:

#             print(
#                 "[mcx] Data returned but DataFrame "
#                 "is empty."
#             )

#             return None

#         # ====================================================
#         # STEP 8 — SAVE COMPLETE MCX DATA
#         # ====================================================

#         all_path = (
#             out_dir /
#             f"mcx_bhavcopy_all_{for_date}.csv"
#         )

#         df.to_csv(
#             all_path,
#             index=False
#         )

#         print(
#             f"[mcx] total rows: {len(df)}"
#         )

#         print(
#             f"[mcx] all data -> {all_path}"
#         )

#         # ====================================================
#         # STEP 9 — PRINT COLUMNS
#         # ====================================================

#         print(
#             f"[mcx] columns: {list(df.columns)}"
#         )

#         # ====================================================
#         # STEP 10 — FILTER TO GOLD FUTURES ONLY
#         # ====================================================
#         # Raw data includes the full options chain (every strike/expiry)
#         # under Symbol == "GOLD" — only InstrumentName == "FUTCOM" rows
#         # are actual futures contracts, which is what the MCX formula
#         # engine needs to validate against.

#         required_cols = {"Symbol", "InstrumentName"}

#         if not required_cols.issubset(df.columns):
#             print(
#                 f"[mcx] WARNING: expected columns {required_cols} not found."
#             )
#             print(f"[mcx] available columns: {list(df.columns)}")
#             return df

#         df["Symbol"] = df["Symbol"].astype(str).str.strip()

#         gold_df = df[
#             (df["Symbol"] == "GOLD") & (df["InstrumentName"] == "FUTCOM")
#         ].copy()

#         # Drop columns that are only meaningful for options contracts
#         drop_cols = [c for c in ("StrikePrice", "OptionType", "sLTT") if c in gold_df.columns]
#         gold_df = gold_df.drop(columns=drop_cols)

#         gold_path = out_dir / f"mcx_gold_{for_date}.csv"
#         gold_df.to_csv(gold_path, index=False)

#         print(f"[mcx] gold futures rows: {len(gold_df)}")
#         print(f"[mcx] gold data -> {gold_path}")

#         return df

#     # ========================================================
#     # REQUEST ERROR
#     # ========================================================

#     except requests.exceptions.RequestException as e:

#         print(
#             f"[mcx] REQUEST FAILED: {e}"
#         )

#         return None

#     # ========================================================
#     # OTHER ERROR
#     # ========================================================

#     except Exception as e:

#         print(
#             f"[mcx] UNEXPECTED ERROR: {e}"
#         )

#         return None


# # ============================================================
# # MAIN PIPELINE
# # ============================================================

# def run():
#     """
#     Run all Phase 1 market-data ingestion.
#     """

#     print()
#     print("=" * 65)
#     print("GOLD PRICE PREDICTION")
#     print("PHASE 1 — MARKET DATA INGESTION")
#     print("=" * 65)
#     print()

#     # --------------------------------------------------------
#     # Yahoo Finance datasets
#     # --------------------------------------------------------

#     for name, ticker in TICKERS.items():

#         fetch_yfinance_series(
#             name=name,
#             ticker=ticker,
#             period="10y",
#         )

#     # --------------------------------------------------------
#     # MCX Bhavcopy
#     # --------------------------------------------------------

#     fetch_mcx_bhavcopy()

#     print()
#     print("=" * 65)
#     print("MARKET DATA INGESTION COMPLETE")
#     print("=" * 65)
#     print()


# # ============================================================
# # SCRIPT ENTRY POINT
# # ============================================================

# if __name__ == "__main__":
#     run()





# version 4 — adds self-healing MCX gap detection/backfill
import sys
import requests
import yfinance as yf
import pandas as pd

from pathlib import Path
from datetime import datetime, date, timedelta


# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.utils import append_or_update_csv

RAW_DIR = PROJECT_ROOT / "data" / "raw"


# ============================================================
# YAHOO FINANCE MARKET DATA (full-history — overwrite pattern)
# ============================================================

TICKERS = {
    "xauusd": "GC=F",
    "dxy": "DX-Y.NYB",
    "usdinr": "USDINR=X",
    "oil_wti": "CL=F",
}


def fetch_yfinance_series(name: str, ticker: str, period: str = "10y"):
    """
    Fetch daily historical data from Yahoo Finance.
    This is a FULL-HISTORY source — every call returns the entire
    period fresh, so we simply overwrite one canonical `_latest.csv`
    file each run. No append/dedup needed.
    """
    try:
        print(f"[{name}] fetching {ticker}...")

        df = yf.download(ticker, period=period, interval="1d", progress=False, auto_adjust=False)

        if df.empty:
            print(f"[{name}] no data returned")
            return None

        df = df.reset_index()

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]

        df = df[["Date", "Close"]].copy()
        df.rename(columns={"Date": "date", "Close": "value"}, inplace=True)
        df["source"] = ticker

        out_dir = RAW_DIR / "market" / name
        out_dir.mkdir(parents=True, exist_ok=True)

        output_file = out_dir / f"{name}_latest.csv"
        df.to_csv(output_file, index=False)

        print(f"[{name}] saved {len(df)} rows -> {output_file}")
        return df

    except Exception as e:
        print(f"[{name}] FAILED: {e}")
        return None


# ============================================================
# MCX BHAVCOPY (point-in-time snapshot — append/dedup pattern)
# ============================================================

MCX_PAGE_URL = "https://www.mcxindia.com/market-data/bhavcopy"
MCX_API_URL = "https://www.mcxindia.com/market-data/bhavcopy/GetDateWiseBhavCopy"

MCX_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": MCX_PAGE_URL,
    "Origin": "https://www.mcxindia.com",
    "X-Requested-With": "XMLHttpRequest",
    "Connection": "keep-alive",
}
MCX_TIMEOUT = 30

# Self-healing backfill: if MCX_HISTORY_PATH's latest date is more than
# this many days behind today, treat it as a gap worth recovering rather
# than just fetching today's single date. Caps how far back a fresh
# checkout / first-ever run will try to backfill.
MCX_MAX_BACKFILL_DAYS = 10


def fetch_mcx_bhavcopy(for_date: date = None):
    """
    Fetch MCX date-wise Bhavcopy for a single day.
    This is a POINT-IN-TIME SNAPSHOT source — each call only covers
    one day, so results are appended into a growing history file,
    deduplicated by (Date, Symbol, ExpiryDate[, InstrumentName]).
    """
    if for_date is None:
        for_date = datetime.now().date()

    date_str = for_date.strftime("%d/%m/%Y")
    print(f"\n[mcx] fetching Bhavcopy for {date_str}...")

    out_dir = RAW_DIR / "market" / "mcx"
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        session = requests.Session()
        session.headers.update(MCX_HEADERS)

        page_response = session.get(MCX_PAGE_URL, timeout=MCX_TIMEOUT)
        print(f"[mcx] page status: {page_response.status_code}")

        params = {"InstrumentName": "ALL", "fromDate": date_str}
        response = session.get(MCX_API_URL, params=params, timeout=MCX_TIMEOUT)
        print(f"[mcx] API status: {response.status_code}")

        if response.status_code == 403:
            debug_path = out_dir / f"mcx_403_DEBUG_{for_date}.txt"
            debug_path.write_text(response.text[:10000], encoding="utf-8")
            print(f"[mcx] 403 Forbidden — debug file -> {debug_path}")
            return None

        response.raise_for_status()

        try:
            response_json = response.json()
        except ValueError:
            debug_path = out_dir / f"mcx_RAW_DEBUG_{for_date}.txt"
            debug_path.write_text(response.text[:10000], encoding="utf-8")
            print(f"[mcx] response was not valid JSON -> {debug_path}")
            return None

        is_success = response_json.get("IsSuccess", False)
        message = response_json.get("Message", "")
        print(f"[mcx] IsSuccess: {is_success} | Message: {message}")

        if not is_success:
            print(f"[mcx] no data returned for {date_str}")
            return None

        data = response_json.get("Data")
        if not data:
            print("[mcx] API reported success but Data is empty.")
            return None

        df = pd.DataFrame(data) if isinstance(data, list) else pd.DataFrame([data])
        if df.empty:
            print("[mcx] Data returned but DataFrame is empty.")
            return None

        # --- Full day, all commodities: append into running history ---
        all_path = out_dir / "mcx_bhavcopy_all_history.csv"
        combined_all = append_or_update_csv(
            all_path, df, dedup_keys=["Date", "Symbol", "ExpiryDate", "InstrumentName"]
        )
        print(f"[mcx] all-commodities history total rows: {len(combined_all)} -> {all_path}")

        # --- Filter to gold futures only ---
        required_cols = {"Symbol", "InstrumentName"}
        if not required_cols.issubset(df.columns):
            print(f"[mcx] WARNING: expected columns {required_cols} not found.")
            return df

        df["Symbol"] = df["Symbol"].astype(str).str.strip()
        gold_df = df[(df["Symbol"] == "GOLD") & (df["InstrumentName"] == "FUTCOM")].copy()

        drop_cols = [c for c in ("StrikePrice", "OptionType", "sLTT") if c in gold_df.columns]
        gold_df = gold_df.drop(columns=drop_cols)

        gold_path = out_dir / "mcx_gold_history.csv"
        combined_gold = append_or_update_csv(
            gold_path, gold_df, dedup_keys=["Date", "Symbol", "ExpiryDate"]
        )
        print(f"[mcx] gold futures history total rows: {len(combined_gold)} -> {gold_path}")

        return df

    except requests.exceptions.RequestException as e:
        print(f"[mcx] REQUEST FAILED: {e}")
        return None
    except Exception as e:
        print(f"[mcx] UNEXPECTED ERROR: {e}")
        return None


def backfill_mcx_gaps(max_lookback_days: int = MCX_MAX_BACKFILL_DAYS):
    """
    Self-healing check: compares the most recent date in mcx_gold_history.csv
    against today, and backfills any missing trading days in between.
    Prevents a single missed cron run (or a temporary MCX outage) from
    silently compounding into a multi-day gap that only gets noticed when
    someone happens to check the staleness warning in predict.py — instead
    every pipeline run self-corrects any gap up to max_lookback_days wide.
    """
    history_path = RAW_DIR / "market" / "mcx" / "mcx_gold_history.csv"
    today = datetime.now().date()

    if not history_path.exists():
        last_known_date = today - timedelta(days=max_lookback_days)
        print(f"[mcx] no history file found yet — backfilling last {max_lookback_days} days")
    else:
        existing = pd.read_csv(history_path)
        existing["Date"] = pd.to_datetime(existing["Date"], errors="coerce")
        if existing["Date"].notna().any():
            last_known_date = existing["Date"].max().date()
        else:
            last_known_date = today - timedelta(days=max_lookback_days)

    gap_days = (today - last_known_date).days

    if gap_days <= 1:
        print(f"[mcx] up to date (last known trading day: {last_known_date})")
        fetch_mcx_bhavcopy(today)  # still attempt today's — may be too early, that's fine
        return

    # Cap the lookback so a very old/corrupted file doesn't trigger years
    # of redundant requests
    lookback_start = max(last_known_date, today - timedelta(days=max_lookback_days))
    print(f"[mcx] gap detected: last known date is {last_known_date} "
          f"({gap_days} calendar days behind) — backfilling from {lookback_start + timedelta(days=1)}...")

    current = lookback_start + timedelta(days=1)
    backfilled = 0
    while current <= today:
        if current.weekday() < 5:  # skip weekends — MCX doesn't trade
            result = fetch_mcx_bhavcopy(current)
            if result is not None:
                backfilled += 1
        current += timedelta(days=1)

    print(f"[mcx] backfill complete: {backfilled} new trading day(s) recovered")


# ============================================================
# MAIN PIPELINE
# ============================================================

def run():
    print("\n" + "=" * 65)
    print("PHASE 1 — MARKET DATA INGESTION")
    print("=" * 65 + "\n")

    for name, ticker in TICKERS.items():
        fetch_yfinance_series(name=name, ticker=ticker, period="10y")

    backfill_mcx_gaps()

    print("\n" + "=" * 65)
    print("MARKET DATA INGESTION COMPLETE")
    print("=" * 65 + "\n")


if __name__ == "__main__":
    run()