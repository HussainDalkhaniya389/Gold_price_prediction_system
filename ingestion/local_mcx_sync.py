"""
Lean, LOCAL-ONLY script for the MCX data feed.

Why this exists separately from run_daily_pipeline.py:
GitHub Actions' shared runner IPs are blocked by MCX's bot protection
(confirmed via repeated 403s). Everything else — XAUUSD, DXY, USDINR,
macro, COT, feature engineering, model inference, and the final
forecast — runs fine on GitHub Actions and must NOT be duplicated here.
Running the full pipeline twice a day wastes time and risks two
processes overwriting each other's forecast in Supabase.

This script does exactly ONE thing: fetch any missing MCX trading days
(same self-healing logic as the main pipeline) and push the result to
Supabase. GitHub Actions' next run downloads this fresh MCX data
automatically — no further coordination required.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.fetch_market_data import backfill_mcx_gaps
from db.supabase_sync import get_client, upload_mcx_history


def run():
    print("=" * 70)
    print("LOCAL MCX SYNC — fetch missing days, push to Supabase")
    print("=" * 70)

    backfill_mcx_gaps()

    client = get_client()
    upload_mcx_history(client)

    print("\nLocal MCX sync complete.")


if __name__ == "__main__":
    run()