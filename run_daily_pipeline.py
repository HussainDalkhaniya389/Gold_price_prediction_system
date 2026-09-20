import subprocess
import sys
import os
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent

PIPELINE_STEPS = [
    ("Fetch market data (XAUUSD, DXY, USDINR, oil, MCX)", "ingestion/fetch_market_data.py"),
    ("Fetch macro data (yields, Fed funds)", "ingestion/fetch_macro_data.py"),
    ("Fetch fundamental data (COT)", "ingestion/fetch_fundamental_data.py"),
    ("Build features", "features/build_features.py"),
    ("Compute regime", "features/regime_detector.py"),
    ("Generate forecast", "api/predict.py"),
]


def run_step(label: str, script_path: str) -> bool:
    full_path = PROJECT_ROOT / script_path
    print(f"\n{'=' * 70}")
    print(f"STEP: {label}")
    print(f"  ({script_path})")
    print("=" * 70)

    # FIX: force UTF-8 for the child process's stdout/stderr. Windows
    # subprocesses default to the system codepage (cp1252), which can't
    # encode ₹ or other non-ASCII characters — causing a crash the moment
    # any script tries to print one, even though running the same script
    # directly in a UTF-8 terminal works fine.
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    result = subprocess.run(
        [sys.executable, str(full_path)],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )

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
    for label, script_path in PIPELINE_STEPS:
        success = run_step(label, script_path)
        results.append((label, success))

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

    if failed_count > 0:
        print(f"\n{failed_count} step(s) failed — check output above for details.")
        sys.exit(1)
    else:
        print("\nAll steps completed successfully.")


if __name__ == "__main__":
    run()