# import pandas as pd
# from pathlib import Path
# import os
# from supabase import create_client

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# RAW_DIR = PROJECT_ROOT / "data" / "raw"
# PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
# EVAL_DIR = PROJECT_ROOT / "evaluation"

# SUPABASE_URL = os.environ["SUPABASE_URL"]
# SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]


# def get_client():
#     return create_client(SUPABASE_URL, SUPABASE_KEY)


# def download_start_of_run(client):
#     """
#     Pulls Supabase's persisted history down into the exact local CSV
#     paths the existing pipeline already expects — this is what lets
#     every other script stay completely unchanged. Run BEFORE ingestion.
#     """
#     mcx_path = RAW_DIR / "market" / "mcx" / "mcx_gold_history.csv"
#     mcx_path.parent.mkdir(parents=True, exist_ok=True)
#     mcx_rows = client.table("mcx_gold_futures").select("*").execute().data
#     if mcx_rows:
#         df = pd.DataFrame(mcx_rows).rename(columns={
#             "date": "Date", "symbol": "Symbol", "expiry_date": "ExpiryDate",
#             "open": "Open", "high": "High", "low": "Low", "close": "Close",
#             "previous_close": "PreviousClose", "volume": "Volume",
#             "volume_in_thousands": "VolumeInThousands", "value": "Value",
#             "open_interest": "OpenInterest", "date_display": "DateDisplay",
#             "instrument_name": "InstrumentName",
#         })
#         df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%m/%d/%Y")
#         df.drop(columns=["id"], errors="ignore").to_csv(mcx_path, index=False)
#         print(f"[sync] downloaded {len(df)} MCX rows -> {mcx_path}")

#     cot_path = RAW_DIR / "fundamental" / "cot" / "cot_gold_history.csv"
#     cot_path.parent.mkdir(parents=True, exist_ok=True)
#     cot_rows = client.table("cot_gold_positioning").select("*").execute().data
#     if cot_rows:
#         df = pd.DataFrame(cot_rows).rename(columns={"report_date": "report_date_as_yyyy_mm_dd"})
#         df.drop(columns=["id"], errors="ignore").to_csv(cot_path, index=False)
#         print(f"[sync] downloaded {len(df)} COT rows -> {cot_path}")


# def upload_end_of_run(client):
#     """
#     Pushes the pipeline's freshly updated local CSVs (and today's
#     forecast) up to Supabase. Run AFTER the full pipeline completes.
#     """
#     mcx_path = RAW_DIR / "market" / "mcx" / "mcx_gold_history.csv"
#     if mcx_path.exists():
#         df = pd.read_csv(mcx_path)
#         df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
#         rows = df.rename(columns={
#             "Date": "date", "Symbol": "symbol", "ExpiryDate": "expiry_date",
#             "Open": "open", "High": "high", "Low": "low", "Close": "close",
#             "PreviousClose": "previous_close", "Volume": "volume",
#             "VolumeInThousands": "volume_in_thousands", "Value": "value",
#             "OpenInterest": "open_interest", "DateDisplay": "date_display",
#             "InstrumentName": "instrument_name",
#         }).to_dict("records")
#         client.table("mcx_gold_futures").upsert(rows, on_conflict="date,symbol,expiry_date").execute()
#         print(f"[sync] uploaded {len(rows)} MCX rows")

#     cot_path = RAW_DIR / "fundamental" / "cot" / "cot_gold_history.csv"
#     if cot_path.exists():
#         df = pd.read_csv(cot_path).rename(columns={"report_date_as_yyyy_mm_dd": "report_date"})
#         rows = df.to_dict("records")
#         client.table("cot_gold_positioning").upsert(rows, on_conflict="report_date").execute()
#         print(f"[sync] uploaded {len(rows)} COT rows")

#     history_path = EVAL_DIR / "forecast_history.csv"
#     if history_path.exists():
#         latest = pd.read_csv(history_path).sort_values("as_of_date").iloc[-1].to_dict()
#         client.table("forecasts").upsert(latest, on_conflict="as_of_date").execute()
#         print(f"[sync] uploaded forecast for {latest['as_of_date']}")

#     mcx_clean = PROCESSED_DIR / "mcx_gold_clean.csv"
#     xauusd_path = RAW_DIR / "market" / "xauusd" / "xauusd_latest.csv"
#     usdinr_path = RAW_DIR / "market" / "usdinr" / "usdinr_latest.csv"
#     if mcx_clean.exists() and xauusd_path.exists():
#         mcx = pd.read_csv(mcx_clean, parse_dates=["date"])
#         xau = pd.read_csv(xauusd_path, parse_dates=["date"]).rename(columns={"value": "xauusd"})
#         usd = pd.read_csv(usdinr_path, parse_dates=["date"]).rename(columns={"value": "usdinr"})
#         merged = xau[["date", "xauusd"]].merge(usd[["date", "usdinr"]], on="date", how="outer")
#         merged = merged.merge(mcx[["date", "mcx_gold_10g"]], on="date", how="left")
#         merged = merged.sort_values("date").tail(120)
#         merged["date"] = merged["date"].dt.strftime("%Y-%m-%d")
#         rows = merged.where(pd.notna(merged), None).to_dict("records")
#         client.table("price_snapshots").upsert(rows, on_conflict="date").execute()
#         print(f"[sync] uploaded {len(rows)} price snapshot rows")


# def run_download():
#     download_start_of_run(get_client())


# def run_upload():
#     upload_end_of_run(get_client())


# if __name__ == "__main__":
#     import sys
#     if len(sys.argv) > 1 and sys.argv[1] == "download":
#         run_download()
#     else:
#         run_upload()




import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from supabase import create_client

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EVAL_DIR = PROJECT_ROOT / "evaluation"

MCX_LOCAL_PATH = RAW_DIR / "market" / "mcx" / "mcx_gold_history.csv"
COT_LOCAL_PATH = RAW_DIR / "fundamental" / "cot" / "cot_gold_history.csv"
FORECAST_HISTORY_PATH = EVAL_DIR / "forecast_history.csv"
FORECAST_LATEST_PATH = EVAL_DIR / "forecast_latest.json"

MCX_TABLE = "mcx_gold_futures"
COT_TABLE = "cot_gold_positioning"
FORECAST_TABLE = "forecasts"
SNAPSHOT_TABLE = "price_snapshots"
PIPELINE_RUNS_TABLE = "pipeline_runs"

UPLOAD_BATCH_SIZE = 500
DOWNLOAD_PAGE_SIZE = 1000

FORECAST_HORIZON_DAYS = int(os.getenv("FORECAST_HORIZON_DAYS", "30"))


def get_client():
    """
    Create Supabase client using environment variables.
    Required: SUPABASE_URL, SUPABASE_SERVICE_KEY
    """
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_KEY")

    if not supabase_url:
        raise RuntimeError("SUPABASE_URL environment variable is missing.")
    if not supabase_key:
        raise RuntimeError("SUPABASE_SERVICE_KEY environment variable is missing.")

    return create_client(supabase_url, supabase_key)


# ============================================================
# Generic helpers
# ============================================================

def fetch_all_rows(client, table_name: str) -> list[dict]:
    """Download an entire Supabase table in pages."""
    rows = []
    offset = 0
    while True:
        response = (
            client.table(table_name)
            .select("*")
            .range(offset, offset + DOWNLOAD_PAGE_SIZE - 1)
            .execute()
        )
        batch = response.data or []
        rows.extend(batch)
        if len(batch) < DOWNLOAD_PAGE_SIZE:
            break
        offset += DOWNLOAD_PAGE_SIZE
    return rows


def clean_records(df: pd.DataFrame) -> list[dict]:
    """Convert pandas NaN/NaT values to JSON-compatible None."""
    if df.empty:
        return []
    cleaned = df.astype(object).where(pd.notna(df), None)
    return cleaned.to_dict("records")


def upsert_in_batches(client, table_name: str, rows: list[dict], on_conflict: str, batch_size: int = UPLOAD_BATCH_SIZE):
    """Upload rows in batches instead of sending a huge request."""
    if not rows:
        return
    for start in range(0, len(rows), batch_size):
        batch = rows[start:start + batch_size]
        client.table(table_name).upsert(batch, on_conflict=on_conflict).execute()


# ============================================================
# DOWNLOAD FROM SUPABASE
# ============================================================

def download_mcx_history(client):
    """Rebuild the local MCX historical CSV from Supabase."""
    print("[sync] downloading MCX history...")
    rows = fetch_all_rows(client, MCX_TABLE)
    if not rows:
        print("[sync] no MCX rows found in Supabase")
        return

    df = pd.DataFrame(rows).rename(columns={
        "date": "Date", "symbol": "Symbol", "expiry_date": "ExpiryDate",
        "open": "Open", "high": "High", "low": "Low", "close": "Close",
        "previous_close": "PreviousClose", "volume": "Volume",
        "volume_in_thousands": "VolumeInThousands", "value": "Value",
        "open_interest": "OpenInterest", "date_display": "DateDisplay",
        "instrument_name": "InstrumentName",
    })
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.strftime("%m/%d/%Y")
    df = df.drop(columns=["id"], errors="ignore")

    MCX_LOCAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(MCX_LOCAL_PATH, index=False)
    print(f"[sync] downloaded {len(df)} MCX rows -> {MCX_LOCAL_PATH}")


def download_cot_history(client):
    """Rebuild the local COT historical CSV from Supabase."""
    print("[sync] downloading COT history...")
    rows = fetch_all_rows(client, COT_TABLE)
    if not rows:
        print("[sync] no COT rows found in Supabase")
        return

    df = pd.DataFrame(rows).rename(columns={"report_date": "report_date_as_yyyy_mm_dd"})
    df = df.drop(columns=["id"], errors="ignore")

    COT_LOCAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(COT_LOCAL_PATH, index=False)
    print(f"[sync] downloaded {len(df)} COT rows -> {COT_LOCAL_PATH}")


def download_forecast_history(client):
    """
    Rebuild local forecast_history.csv from Supabase's `forecasts`
    table — mirrors the MCX/COT restore pattern. Without this, local
    history only reflects whatever happened to be committed to git
    before the commit step was removed, and silently diverges from
    what Supabase actually holds (the real finding that triggered
    this fix: git had 12 rows, Supabase had 1, and they disagreed on
    the one date both contained).
    """
    print("[sync] downloading forecast history...")
    rows = fetch_all_rows(client, FORECAST_TABLE)
    if not rows:
        print("[sync] no forecast rows found in Supabase")
        return

    df = pd.DataFrame(rows).drop(columns=["id", "inserted_at"], errors="ignore")
    df = df.sort_values("as_of_date")

    FORECAST_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(FORECAST_HISTORY_PATH, index=False)
    print(f"[sync] downloaded {len(df)} forecast rows -> {FORECAST_HISTORY_PATH}")


def download_start_of_run(client):
    """Restore persistent historical data from Supabase before normal ingestion begins."""
    print("\n" + "=" * 70)
    print("SUPABASE DOWNLOAD — RESTORING PERSISTENT HISTORY")
    print("=" * 70)

    download_mcx_history(client)
    download_cot_history(client)
    download_forecast_history(client)

    print("\n[sync] Supabase download complete.")


# ============================================================
# UPLOAD MCX
# ============================================================

def upload_mcx_history(client):
    """Upload the complete local MCX history to Supabase."""
    if not MCX_LOCAL_PATH.exists():
        print(f"[sync] MCX file not found: {MCX_LOCAL_PATH}")
        return

    print("[sync] uploading MCX history...")
    df = pd.read_csv(MCX_LOCAL_PATH)
    if df.empty:
        print("[sync] MCX CSV is empty")
        return

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.strftime("%Y-%m-%d")
    rows_df = df.rename(columns={
        "Date": "date", "Symbol": "symbol", "ExpiryDate": "expiry_date",
        "Open": "open", "High": "high", "Low": "low", "Close": "close",
        "PreviousClose": "previous_close", "Volume": "volume",
        "VolumeInThousands": "volume_in_thousands", "Value": "value",
        "OpenInterest": "open_interest", "DateDisplay": "date_display",
        "InstrumentName": "instrument_name",
    })
    rows_df = rows_df.drop(columns=["StrikePrice", "OptionType"], errors="ignore")
    rows_df = rows_df.dropna(subset=["date", "symbol", "expiry_date", "instrument_name"])

    rows = clean_records(rows_df)
    upsert_in_batches(client, MCX_TABLE, rows, on_conflict="date,symbol,expiry_date")
    print(f"[sync] uploaded {len(rows)} MCX rows")


# ============================================================
# UPLOAD COT
# ============================================================

def upload_cot_history(client):
    """Upload complete local COT history to Supabase."""
    if not COT_LOCAL_PATH.exists():
        print(f"[sync] COT file not found: {COT_LOCAL_PATH}")
        return

    print("[sync] uploading COT history...")
    df = pd.read_csv(COT_LOCAL_PATH)
    if df.empty:
        print("[sync] COT CSV is empty")
        return

    df = df.rename(columns={"report_date_as_yyyy_mm_dd": "report_date"})
    if "report_date" in df.columns:
        df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.drop(columns=["id"], errors="ignore")
    df = df.dropna(subset=["report_date"])

    rows = clean_records(df)
    upsert_in_batches(client, COT_TABLE, rows, on_conflict="report_date")
    print(f"[sync] uploaded {len(rows)} COT rows")


# ============================================================
# UPLOAD FORECAST
# ============================================================

def upload_latest_forecast(client):
    """
    Upload the latest forecast row. forecast_history.csv is used as
    the source since it already contains the structured fields
    required by the forecasts table.
    """
    if not FORECAST_HISTORY_PATH.exists():
        print("[sync] forecast_history.csv not found; skipping forecast upload.")
        return

    df = pd.read_csv(FORECAST_HISTORY_PATH)
    if df.empty:
        print("[sync] forecast_history.csv is empty")
        return

    df = df.sort_values("as_of_date")
    latest = df.iloc[-1].to_dict()

    for column in ["as_of_date", "target_date", "current_mcx_date"]:
        if column in latest and pd.notna(latest[column]):
            latest[column] = pd.Timestamp(latest[column]).strftime("%Y-%m-%d")

    if "generated_at" not in latest or pd.isna(latest["generated_at"]):
        latest["generated_at"] = pd.Timestamp.utcnow().isoformat()
    else:
        latest["generated_at"] = str(latest["generated_at"])

    latest = {k: (None if pd.isna(v) else v) for k, v in latest.items()}

    allowed_columns = {
        "as_of_date", "target_date", "current_mcx_price", "current_mcx_date",
        "mcx_reference_staleness_days", "base_forecast", "bear_forecast",
        "bull_forecast", "expected_change_pct", "regime", "xauusd_current",
        "xauusd_forecast", "usdinr_current", "usdinr_forecast",
        "duty_applied_pct", "basis_applied_pct", "generated_at",
    }
    latest = {k: v for k, v in latest.items() if k in allowed_columns}

    for required in ("as_of_date", "target_date", "base_forecast"):
        if required not in latest:
            raise ValueError(f"Forecast is missing {required}.")

    client.table(FORECAST_TABLE).upsert(latest, on_conflict="as_of_date").execute()
    print(f"[sync] uploaded forecast for {latest['as_of_date']} ({FORECAST_HORIZON_DAYS}d)")


# ============================================================
# PRICE SNAPSHOTS
# ============================================================

def upload_price_snapshots(client):
    """Upload recent market/MCX snapshots for a future dashboard."""
    mcx_clean = PROCESSED_DIR / "mcx_gold_clean.csv"
    xauusd_path = RAW_DIR / "market" / "xauusd" / "xauusd_latest.csv"
    usdinr_path = RAW_DIR / "market" / "usdinr" / "usdinr_latest.csv"
    dxy_path = RAW_DIR / "market" / "dxy" / "dxy_latest.csv"
    oil_path = RAW_DIR / "market" / "oil_wti" / "oil_wti_latest.csv"
    real_yield_path = RAW_DIR / "macro" / "real_yield_10y" / "real_yield_10y_latest.csv"

    required = [mcx_clean, xauusd_path, usdinr_path]
    if not all(p.exists() for p in required):
        print("[sync] required files for price snapshots are missing; skipping.")
        return

    mcx = pd.read_csv(mcx_clean, parse_dates=["date"])
    xau = pd.read_csv(xauusd_path, parse_dates=["date"]).rename(columns={"value": "xauusd"})
    usd = pd.read_csv(usdinr_path, parse_dates=["date"]).rename(columns={"value": "usdinr"})

    merged = xau[["date", "xauusd"]].merge(usd[["date", "usdinr"]], on="date", how="outer")

    if dxy_path.exists():
        dxy = pd.read_csv(dxy_path, parse_dates=["date"]).rename(columns={"value": "dxy"})
        merged = merged.merge(dxy[["date", "dxy"]], on="date", how="left")

    if oil_path.exists():
        oil = pd.read_csv(oil_path, parse_dates=["date"]).rename(columns={"value": "oil_wti"})
        merged = merged.merge(oil[["date", "oil_wti"]], on="date", how="left")

    if real_yield_path.exists():
        ry = pd.read_csv(real_yield_path, parse_dates=["date"]).rename(columns={"value": "real_yield_10y"})
        merged = merged.merge(ry[["date", "real_yield_10y"]], on="date", how="left")

    merged = merged.merge(mcx[["date", "mcx_gold_10g"]], on="date", how="left")
    merged = merged.sort_values("date").tail(120)
    merged["date"] = merged["date"].dt.strftime("%Y-%m-%d")

    rows = clean_records(merged)
    upsert_in_batches(client, SNAPSHOT_TABLE, rows, on_conflict="date")
    print(f"[sync] uploaded {len(rows)} price snapshot rows")


# ============================================================
# PIPELINE RUN LOGGING
# ============================================================

def log_pipeline_run(status: str, started_at, finished_at, steps_succeeded: int, steps_failed: int, mcx_backfilled_days: int = 0):
    """
    Records this run's outcome so a future UI (or you) can see pipeline
    health honestly, not just infer it from whether forecasts look stale.
    """
    client = get_client()
    client.table(PIPELINE_RUNS_TABLE).insert({
        "run_date": started_at.date().isoformat(),
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat() if finished_at else None,
        "status": status,
        "steps_succeeded": steps_succeeded,
        "steps_failed": steps_failed,
        "mcx_backfilled_days": mcx_backfilled_days,
    }).execute()
    print(f"[sync] logged pipeline run: {status}")


# ============================================================
# ENTRY POINTS
# ============================================================

def run_download():
    client = get_client()
    download_start_of_run(client)


def run_upload():
    client = get_client()
    print("\n" + "=" * 70)
    print("SUPABASE UPLOAD — PERSISTING PIPELINE OUTPUT")
    print("=" * 70)

    upload_mcx_history(client)
    upload_cot_history(client)
    upload_latest_forecast(client)
    upload_price_snapshots(client)

    print("\n[sync] Supabase upload complete.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(
            "Usage:\n"
            "  python db/supabase_sync.py download\n"
            "  python db/supabase_sync.py upload"
        )

    command = sys.argv[1].lower()
    if command == "download":
        run_download()
    elif command == "upload":
        run_upload()
    else:
        raise SystemExit(f"Unknown command: {command}\nUse 'download' or 'upload'.")