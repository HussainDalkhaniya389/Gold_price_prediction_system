# import requests
# import pandas as pd
# from pathlib import Path
# from datetime import datetime

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# RAW_DIR = PROJECT_ROOT / "data" / "raw" / "fundamental"

# HEADERS = {
#     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
#                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
# }
# TIMEOUT = 20


# def fetch_cot_gold(limit: int = 500):
#     url = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
#     params = {
#         "$where": "commodity_name='GOLD'",
#         "$order": "report_date_as_yyyy_mm_dd DESC",
#         "$limit": limit,
#     }
#     try:
#         resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
#         resp.raise_for_status()
#         df = pd.DataFrame(resp.json())

#         out_dir = RAW_DIR / "cot"
#         out_dir.mkdir(parents=True, exist_ok=True)

#         # Save the raw, unfiltered pull for audit purposes
#         df.to_csv(out_dir / f"cot_gold_raw_{datetime.now().date()}.csv", index=False)

#         # --- Clean: isolate the standard 100-oz GOLD contract only ---
#         clean_df = df[df["market_and_exchange_names"].str.strip() == "GOLD - COMMODITY EXCHANGE INC."].copy()

#         keep_cols = [
#             "report_date_as_yyyy_mm_dd",
#             "open_interest_all",
#             "noncomm_positions_long_all",
#             "noncomm_positions_short_all",
#             "comm_positions_long_all",
#             "comm_positions_short_all",
#             "pct_of_oi_noncomm_long_all",
#             "pct_of_oi_noncomm_short_all",
#             "traders_tot_all",
#         ]
#         clean_df = clean_df[keep_cols].copy()

#         # Socrata returns every field as a string — convert numeric columns
#         # before doing any arithmetic on them
#         numeric_cols = [c for c in keep_cols if c != "report_date_as_yyyy_mm_dd"]
#         for col in numeric_cols:
#             clean_df[col] = pd.to_numeric(clean_df[col], errors="coerce")

#         # Derived feature: net speculator positioning — the headline number
#         # from your research (Tier-2 momentum/positioning signal)
#         clean_df["noncomm_net_long"] = (
#             clean_df["noncomm_positions_long_all"] - clean_df["noncomm_positions_short_all"]
#         )

#         clean_df.to_csv(out_dir / f"cot_gold_{datetime.now().date()}.csv", index=False)
#         print(f"[cot] saved {len(df)} raw rows, {len(clean_df)} clean standard-contract rows")
#         return clean_df

#     except requests.exceptions.RequestException as e:
#         print(f"[cot] FAILED: {e}")
#         return None


# def run():
#     fetch_cot_gold()
#     # ETF flows (GLD): SPDR's export endpoint returns bot-protected/binary
#     # content to automated requests rather than the CSV — confirmed after
#     # multiple encoding attempts. Handling this as a manual monthly step:
#     #   1. Visit https://www.spdrgoldshares.com/usa/historical-data/
#     #   2. Download the CSV manually
#     #   3. Save it to data/raw/fundamental/etf_flows/gld_holdings_<date>.csv
#     # Revisit automation in Phase 2 if it becomes worth the extra effort
#     # (e.g. via a headless browser) — not worth blocking Phase 1 on it.
#     #
#     # WGC figures: log manually into data/raw/fundamental/wgc_manual_log.csv
#     # each quarter — don't automate-scrape Goldhub given their redistribution
#     # restriction.


# if __name__ == "__main__":
#     run()


# verion 2
import sys
import requests
import pandas as pd
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.utils import append_or_update_csv

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "fundamental"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
TIMEOUT = 20


def fetch_cot_gold(limit: int = 3000):  # was 500 — CFTC has weekly data back decades
    """
    COT is a POINT-IN-TIME SNAPSHOT source — each call returns the
    latest N weekly reports, which overlap heavily with previous runs.
    Appended into a running history file, deduped by report date.
    """
    url = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
    params = {
        "$where": "commodity_name='GOLD'",
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": limit,
    }
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        df = pd.DataFrame(resp.json())

        out_dir = RAW_DIR / "cot"
        out_dir.mkdir(parents=True, exist_ok=True)

        # Raw audit trail — also appended/deduped rather than dated files
        raw_path = out_dir / "cot_gold_raw_history.csv"
        append_or_update_csv(raw_path, df, dedup_keys=["id"])

        # --- Clean: isolate the standard 100-oz GOLD contract only ---
        clean_df = df[df["market_and_exchange_names"].str.strip() == "GOLD - COMMODITY EXCHANGE INC."].copy()

        keep_cols = [
            "report_date_as_yyyy_mm_dd",
            "open_interest_all",
            "noncomm_positions_long_all",
            "noncomm_positions_short_all",
            "comm_positions_long_all",
            "comm_positions_short_all",
            "pct_of_oi_noncomm_long_all",
            "pct_of_oi_noncomm_short_all",
            "traders_tot_all",
        ]
        clean_df = clean_df[keep_cols].copy()

        numeric_cols = [c for c in keep_cols if c != "report_date_as_yyyy_mm_dd"]
        for col in numeric_cols:
            clean_df[col] = pd.to_numeric(clean_df[col], errors="coerce")

        clean_df["noncomm_net_long"] = (
            clean_df["noncomm_positions_long_all"] - clean_df["noncomm_positions_short_all"]
        )

        clean_path = out_dir / "cot_gold_history.csv"
        combined = append_or_update_csv(
            clean_path, clean_df, dedup_keys=["report_date_as_yyyy_mm_dd"]
        )

        print(f"[cot] {len(clean_df)} rows this run | history total: {len(combined)} -> {clean_path}")
        return combined

    except requests.exceptions.RequestException as e:
        print(f"[cot] FAILED: {e}")
        return None


def run():
    fetch_cot_gold()
    # ETF flows (GLD): SPDR's endpoint returns bot-protected/binary content
    # to automated requests. Manual step, every ~1 month:
    #   1. Visit https://www.spdrgoldshares.com/usa/historical-data/
    #   2. Download the CSV manually
    #   3. Save to data/raw/fundamental/etf_flows/gld_holdings_latest.csv
    #      (overwrite the same filename each time — full history each download)
    #
    # WGC figures: manual, every ~3 months (quarterly release cadence).
    # Log into data/raw/fundamental/wgc_manual_log.csv as new rows —
    # don't scrape Goldhub given their redistribution restriction.


if __name__ == "__main__":
    run()