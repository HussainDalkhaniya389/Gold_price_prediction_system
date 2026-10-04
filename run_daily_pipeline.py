# import subprocess
# import sys
# import os
# from pathlib import Path
# from datetime import datetime

# PROJECT_ROOT = Path(__file__).resolve().parent

# PIPELINE_STEPS = [
#     ("Sync from Supabase", "db/supabase_sync.py download"),   # NEW — first step
#     ("Fetch market data (XAUUSD, DXY, USDINR, oil, MCX)", "ingestion/fetch_market_data.py"),
#     ("Fetch macro data (yields, Fed funds)", "ingestion/fetch_macro_data.py"),
#     ("Fetch fundamental data (COT)", "ingestion/fetch_fundamental_data.py"),
#     ("Build features", "features/build_features.py"),
#     ("Compute regime", "features/regime_detector.py"),
#     ("Generate forecast", "api/predict.py"),
#     ("Sync to Supabase", "db/supabase_sync.py upload"),        # NEW — last step
# ]


# def run_step(label: str, script_path: str) -> bool:
#     full_path = PROJECT_ROOT / script_path
#     print(f"\n{'=' * 70}")
#     print(f"STEP: {label}")
#     print(f"  ({script_path})")
#     print("=" * 70)

#     # FIX: force UTF-8 for the child process's stdout/stderr. Windows
#     # subprocesses default to the system codepage (cp1252), which can't
#     # encode ₹ or other non-ASCII characters — causing a crash the moment
#     # any script tries to print one, even though running the same script
#     # directly in a UTF-8 terminal works fine.
#     env = os.environ.copy()
#     env["PYTHONIOENCODING"] = "utf-8"

#     result = subprocess.run(
#         [sys.executable, str(full_path)],
#         cwd=str(PROJECT_ROOT),
#         capture_output=True,
#         text=True,
#         encoding="utf-8",
#         env=env,
#     )

#     print(result.stdout)
#     if result.stderr:
#         print(result.stderr, file=sys.stderr)

#     if result.returncode != 0:
#         print(f"\n*** STEP FAILED: {label} (exit code {result.returncode}) ***")
#         return False

#     print(f"\n--- {label}: OK ---")
#     return True


# def run():
#     started_at = datetime.now()
#     print(f"Daily pipeline run started: {started_at.isoformat()}")

#     results = []
#     for label, script_path in PIPELINE_STEPS:
#         success = run_step(label, script_path)
#         results.append((label, success))

#     finished_at = datetime.now()

#     print(f"\n\n{'=' * 70}")
#     print("PIPELINE SUMMARY")
#     print("=" * 70)
#     for label, success in results:
#         status = "OK" if success else "FAILED"
#         print(f"  [{status}] {label}")

#     failed_count = sum(1 for _, success in results if not success)
#     print(f"\nStarted:  {started_at.isoformat()}")
#     print(f"Finished: {finished_at.isoformat()}")
#     print(f"Duration: {(finished_at - started_at).total_seconds():.1f}s")

#     if failed_count > 0:
#         print(f"\n{failed_count} step(s) failed — check output above for details.")
#         sys.exit(1)
#     else:
#         print("\nAll steps completed successfully.")


# if __name__ == "__main__":
#     run()


import os
import subprocess
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Optional


PROJECT_ROOT = Path(__file__).resolve().parent

# ------------------------------------------------------------
# Main chain: download -> ingestion -> features -> regime -> predict.
# Stops on first failure — never generate a forecast from stale or
# partially-updated data.
#
# Supabase upload is handled SEPARATELY below (not in this list) so
# it always runs at the end regardless of where the main chain
# stopped — this persists whatever local progress WAS made (e.g. a
# successful MCX backfill) even if a later step failed, instead of
# discarding it and forcing next run to redo the same work.
# ------------------------------------------------------------
PIPELINE_STEPS = [
    ("Sync historical data from Supabase", "db/supabase_sync.py", ["download"]),
    ("Fetch market data (XAUUSD, DXY, USDINR, oil, MCX)", "ingestion/fetch_market_data.py", []),
    ("Fetch macro data (yields, Fed funds)", "ingestion/fetch_macro_data.py", []),
    ("Fetch fundamental data (COT)", "ingestion/fetch_fundamental_data.py", []),
    ("Build features", "features/build_features.py", []),
    ("Compute regime", "features/regime_detector.py", []),
    ("Generate forecast", "api/predict.py", []),
]

UPLOAD_STEP = ("Sync updated data and forecast to Supabase", "db/supabase_sync.py", ["upload"])


def run_step(label: str, script_path: str, args: Optional[List[str]] = None) -> bool:
    """
    Execute one pipeline step as a child Python process.
    args allows commands such as:
        python db/supabase_sync.py download
        python db/supabase_sync.py upload
    while keeping normal scripts argument-free.
    """
    args = args or []
    full_path = PROJECT_ROOT / script_path

    print(f"\n{'=' * 70}")
    print(f"STEP: {label}")
    print(f"  ({script_path} {' '.join(args)})")
    print("=" * 70)

    if not full_path.exists():
        print(f"*** SCRIPT NOT FOUND: {full_path} ***")
        return False

    # Force UTF-8 for both Windows and GitHub Actions — prevents crashes
    # when scripts print ₹ or other non-ASCII characters.
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"

    command = [sys.executable, str(full_path), *args]

    result = subprocess.run(
        command,
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )

    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)

    if result.returncode != 0:
        print(f"\n*** STEP FAILED: {label} (exit code {result.returncode}) ***")
        return False

    print(f"\n--- {label}: OK ---")
    return True


def run():
    started_at = datetime.now()
    print(f"Daily pipeline run started: {started_at.isoformat()}")

    results = []
    main_chain_failed = False

    for label, script_path, args in PIPELINE_STEPS:
        success = run_step(label, script_path, args)
        results.append((label, success))

        if not success:
            print(f"\nMain pipeline stopped because '{label}' failed.")
            main_chain_failed = True
            break

    # ALWAYS attempt the Supabase upload, even if the main chain stopped
    # early — persists whatever local progress exists (e.g. a completed
    # MCX backfill) rather than losing it if a later step failed.
    print("\n" + "=" * 70)
    print("Running final Supabase upload regardless of main-chain outcome...")
    print("=" * 70)
    upload_label, upload_script, upload_args = UPLOAD_STEP
    upload_success = run_step(upload_label, upload_script, upload_args)
    results.append((upload_label, upload_success))

    finished_at = datetime.now()

    print(f"\n\n{'=' * 70}")
    print("PIPELINE SUMMARY")
    print("=" * 70)
    for label, success in results:
        status = "OK" if success else "FAILED"
        print(f"  [{status}] {label}")

    failed_count = sum(1 for _, success in results if not success)

    print(f"\nStarted:  {started_at.isoformat()}")
    print(f"Finished: {finished_at.isoformat()}")
    print(f"Duration: {(finished_at - started_at).total_seconds():.1f}s")

    if main_chain_failed:
        print(f"\nMain forecasting chain did not complete — no new forecast was generated this run.")
    if failed_count > 0:
        print(f"{failed_count} step(s) failed overall — check output above for details.")
        sys.exit(1)

    print("\nAll steps completed successfully.")


if __name__ == "__main__":
    run()