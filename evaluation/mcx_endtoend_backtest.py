import pandas as pd
import numpy as np
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from models.xauusd_model import XauusdModel, FeatureSchema, drop_missing_target
from models.usdinr_model import UsdinrModel
from models.mcx_formula import MCXFormulaEngine, get_import_duty

FEATURES_DIR = PROJECT_ROOT / "data" / "features"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ARTIFACTS_DIR = PROJECT_ROOT / "models" / "artifacts"

HORIZON = "30d"
HORIZON_DAYS = 30


def build_target_date_lookup(features_df: pd.DataFrame) -> dict:
    """
    Maps each date to the date HORIZON_DAYS trading ROWS ahead in
    master_features.csv's own calendar — the exact same offset used
    to build target_xauusd_excess_ret_30d / target_usdinr_excess_ret_30d
    via .shift(-30). Using pd.tseries.offsets.BDay(30) instead would
    count calendar business days, which drifts from "30 trading rows"
    whenever a market holiday falls in between — misaligning the
    evaluation's notion of "the future" from what the model actually
    learned to predict.
    """
    dates_sorted = features_df["date"].sort_values().reset_index(drop=True)
    lookup = {}
    for i, d in enumerate(dates_sorted):
        target_pos = i + HORIZON_DAYS
        lookup[d] = dates_sorted.iloc[target_pos] if target_pos < len(dates_sorted) else pd.NaT
    return lookup


def run():
    print("Loading trained models and calibration data...")
    features_df = pd.read_csv(FEATURES_DIR / "master_features_with_regime.csv", parse_dates=["date"])

    xauusd_model = XauusdModel.load(ARTIFACTS_DIR / f"xauusd_model_{HORIZON}.joblib")
    usdinr_model = UsdinrModel.load(ARTIFACTS_DIR / f"usdinr_model_{HORIZON}.joblib")
    mcx_engine = MCXFormulaEngine.load(ARTIFACTS_DIR / "mcx_formula_engine.joblib")

    xauusd_baselines = pd.read_csv(PROCESSED_DIR / "xauusd_detrend_baselines.csv", parse_dates=["date"])
    usdinr_baselines = pd.read_csv(PROCESSED_DIR / "usdinr_detrend_baselines.csv", parse_dates=["date"])
    mcx_actual = pd.read_csv(PROCESSED_DIR / "mcx_gold_clean.csv", parse_dates=["date"])[["date", "mcx_gold_10g"]]

    # Build the row-position target-date lookup from the FULL features
    # calendar before any filtering, so it exactly mirrors how the
    # training targets were constructed
    target_date_lookup = build_target_date_lookup(features_df)

    df = features_df.merge(xauusd_baselines, on="date", how="left")
    df = df.merge(usdinr_baselines, on="date", how="left")

    # --- Restrict to dates where MCX calibration actually exists ---
    mcx_calibration_start = mcx_engine.basis_series["date"].min()
    before_filter = len(df)
    df = df[df["date"] >= mcx_calibration_start].reset_index(drop=True)
    print(f"Restricting to dates on/after MCX calibration start ({mcx_calibration_start.date()}): "
          f"{before_filter} -> {len(df)} rows")

    print("Generating predictions for every date with a verifiable future MCX actual...")
    xauusd_trailing_col = f"xauusd_trailing_mean_ret_{HORIZON}"
    usdinr_trailing_col = f"usdinr_trailing_mean_ret_{HORIZON}"
    xauusd_price_col = f"xauusd_price_{HORIZON}"
    usdinr_price_col = f"usdinr_price_{HORIZON}"

    df = df.dropna(subset=[xauusd_trailing_col, usdinr_trailing_col, xauusd_price_col, usdinr_price_col])

    if df.empty:
        raise ValueError(
            "No rows remain after filtering to the MCX-calibrated date range. "
            "Check that master_features_with_regime.csv actually extends into "
            "the MCX calibration window."
        )

    # --- Row-position-based target_date, matching the training target's
    #     own shift(-HORIZON_DAYS) definition exactly ---
    df["target_date"] = df["date"].map(target_date_lookup)
    before_target_filter = len(df)
    df = df.dropna(subset=["target_date"]).reset_index(drop=True)
    if before_target_filter != len(df):
        print(f"  Dropped {before_target_filter - len(df)} rows with no target date "
              f"{HORIZON_DAYS} trading rows ahead (near the end of the feature calendar)")

    xauusd_excess_preds = xauusd_model.predict(df)
    usdinr_excess_preds = usdinr_model.predict(df)

    df["xauusd_pred_raw_ret"] = xauusd_excess_preds + df[xauusd_trailing_col]
    df["usdinr_pred_raw_ret"] = usdinr_excess_preds + df[usdinr_trailing_col]
    df["xauusd_pred_price"] = df[xauusd_price_col] * (1 + df["xauusd_pred_raw_ret"])
    df["usdinr_pred_price"] = df[usdinr_price_col] * (1 + df["usdinr_pred_raw_ret"])

    results = []
    skipped = 0
    for _, row in df.iterrows():
        try:
            # NOTE: mcx_engine.predict() must use the as_of_date-based duty
            # fix (forecast_date = as_of_date, not target_date) — see
            # models/mcx_formula.py. This backtest passes as_of_date=row["date"]
            # correctly; the leakage-safety depends on predict() itself
            # honoring it for the duty lookup.
            mcx_pred = mcx_engine.predict(
                xauusd_pred=row["xauusd_pred_price"],
                usdinr_pred=row["usdinr_pred_price"],
                target_date=row["target_date"],
                as_of_date=row["date"],
            )
        except ValueError:
            skipped += 1
            continue
        results.append({
            "date": row["date"], "target_date": row["target_date"],
            "xauusd_pred_price": row["xauusd_pred_price"], "usdinr_pred_price": row["usdinr_pred_price"],
            "mcx_predicted_price": mcx_pred["predicted_mcx_price"],
            "duty_applied": mcx_pred["duty_applied"],
        })

    if skipped:
        print(f"  Skipped {skipped} rows still lacking calibration (unexpected — check boundary logic)")

    pred_df = pd.DataFrame(results)

    mcx_actual_sorted = mcx_actual.sort_values("date")
    pred_df = pred_df.sort_values("target_date")
    matched = pd.merge_asof(
        pred_df, mcx_actual_sorted.rename(columns={"date": "mcx_actual_date", "mcx_gold_10g": "mcx_actual_price"}),
        left_on="target_date", right_on="mcx_actual_date", direction="forward", tolerance=pd.Timedelta(days=5),
    )
    matched = matched.dropna(subset=["mcx_actual_price"]).reset_index(drop=True)

    print(f"\nMatched {len(matched)} predictions to real future MCX prices "
          f"({matched['date'].min().date()} -> {matched['date'].max().date()})")

    if matched.empty:
        raise ValueError(
            "No predictions matched to a real future MCX price. Since MCX data "
            f"only runs to {mcx_actual['date'].max().date()}, the last valid "
            f"prediction date is ~{HORIZON_DAYS} trading rows before that."
        )

    matched["error"] = matched["mcx_actual_price"] - matched["mcx_predicted_price"]

    mcx_today = mcx_actual.rename(columns={"date": "date", "mcx_gold_10g": "mcx_today_price"})
    matched = matched.merge(mcx_today, on="date", how="left")
    matched["persistence_error"] = matched["mcx_actual_price"] - matched["mcx_today_price"]

    def summarize(err_col, label):
        err = matched[err_col].dropna()
        return {
            "method": label, "n": len(err),
            "MAE_inr": err.abs().mean(), "RMSE_inr": np.sqrt((err ** 2).mean()),
            "MAPE_pct": (err.abs() / matched.loc[err.index, "mcx_actual_price"]).mean() * 100,
        }

    summary = pd.DataFrame([
        summarize("error", "Full pipeline (XAUUSD+USDINR ML -> MCX formula)"),
        summarize("persistence_error", "Persistence (MCX unchanged)"),
    ])

    print("\n" + "=" * 75)
    print(f"END-TO-END MCX FORECAST ACCURACY — {HORIZON} horizon (leakage-corrected)")
    print("=" * 75)
    print(summary.to_string(index=False))

    # Diagnostic: how many predictions straddle the May 13, 2026 duty change,
    # where the leakage fix actually matters
    duty_change = pd.Timestamp("2026-05-13")
    straddling = matched[(matched["date"] < duty_change) & (matched["target_date"] >= duty_change)]
    print(f"\nPredictions straddling the duty change (date < {duty_change.date()} <= target_date): "
          f"{len(straddling)} of {len(matched)}")

    print("\nThis is the real answer to the project's original question:")
    print("how accurately can we predict the future MCX gold price in INR?")

    out_path = PROJECT_ROOT / "evaluation" / "mcx_endtoend_results.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    matched.to_csv(out_path, index=False)
    print(f"\nSaved -> {out_path}")

    return matched, summary


if __name__ == "__main__":
    run()