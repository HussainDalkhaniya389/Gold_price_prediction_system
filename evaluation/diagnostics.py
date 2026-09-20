# evaluation/diagnostics.py
import pandas as pd
import numpy as np
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = PROJECT_ROOT / "evaluation"


def run():
    oos = pd.read_csv(EVAL_DIR / "oos_predictions.csv", parse_dates=["date"])

    unique_vals = oos["lgbm_pred"].nunique()
    total_rows = len(oos)
    print(f"LightGBM: {unique_vals} unique prediction values across {total_rows} rows "
          f"({unique_vals / total_rows:.1%} distinct)")

    # Run-length of identical consecutive predictions
    run_id = (oos["lgbm_pred"] != oos["lgbm_pred"].shift()).cumsum()
    run_lengths = oos.groupby(run_id).size()
    print(f"\nConsecutive identical-prediction runs:")
    print(f"  Mean run length: {run_lengths.mean():.1f} trading days")
    print(f"  Max run length: {run_lengths.max()} trading days")
    print(f"  Runs longer than 10 days: {(run_lengths > 10).sum()} out of {len(run_lengths)}")

    print(f"\nRandom Forest comparison: {oos['rf_pred'].nunique()} unique values "
          f"({oos['rf_pred'].nunique() / total_rows:.1%} distinct)")

    # Add to evaluation/diagnostics.py
    run_id = (oos["lgbm_pred"] != oos["lgbm_pred"].shift()).cumsum()
    oos["run_id"] = run_id
    longest_run = oos.groupby("run_id").size().idxmax()
    run_dates = oos[oos["run_id"] == longest_run]["date"]
    print(f"\nLongest run: {len(run_dates)} days, {run_dates.min().date()} -> {run_dates.max().date()}")


if __name__ == "__main__":
    run()