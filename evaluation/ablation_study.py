import pandas as pd
import numpy as np
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from models.xauusd_model import XauusdModel
from models.usdinr_model import UsdinrModel
from models.mcx_formula import MCXFormulaEngine, get_import_duty, theoretical_mcx_price

FEATURES_DIR = PROJECT_ROOT / "data" / "features"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ARTIFACTS_DIR = PROJECT_ROOT / "models" / "artifacts"

HORIZON = "30d"
HORIZON_DAYS = 30


def build_target_date_lookup(features_df: pd.DataFrame) -> dict:
    """Same row-position offset used to build the training targets —
    see evaluation/mcx_endtoend_backtest.py for the full rationale."""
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

    target_date_lookup = build_target_date_lookup(features_df)

    df = features_df.merge(xauusd_baselines, on="date", how="left")
    df = df.merge(usdinr_baselines, on="date", how="left")

    mcx_calibration_start = mcx_engine.basis_series["date"].min()
    df = df[df["date"] >= mcx_calibration_start].reset_index(drop=True)

    xauusd_trailing_col = f"xauusd_trailing_mean_ret_{HORIZON}"
    usdinr_trailing_col = f"usdinr_trailing_mean_ret_{HORIZON}"
    xauusd_price_col = f"xauusd_price_{HORIZON}"  # this is TODAY's actual price, per build_detrend_baselines
    usdinr_price_col = f"usdinr_price_{HORIZON}"

    df = df.dropna(subset=[xauusd_trailing_col, usdinr_trailing_col, xauusd_price_col, usdinr_price_col])
    df["target_date"] = df["date"].map(target_date_lookup)
    df = df.dropna(subset=["target_date"]).reset_index(drop=True)

    print(f"Running ablation on {len(df)} prediction dates...")

    # --- Real ML predictions (used by rungs C, D, E below) ---
    xauusd_excess_preds = xauusd_model.predict(df)
    usdinr_excess_preds = usdinr_model.predict(df)
    df["xauusd_pred_raw_ret"] = xauusd_excess_preds + df[xauusd_trailing_col]
    df["usdinr_pred_raw_ret"] = usdinr_excess_preds + df[usdinr_trailing_col]
    df["xauusd_ml_price"] = df[xauusd_price_col] * (1 + df["xauusd_pred_raw_ret"])
    df["usdinr_ml_price"] = df[usdinr_price_col] * (1 + df["usdinr_pred_raw_ret"])

    # --- Today's actual (unchanged) prices — the "no ML" inputs ---
    df["xauusd_today"] = df[xauusd_price_col]
    df["usdinr_today"] = df[usdinr_price_col]

    # --- Build all five ablation rungs, row by row ---
    results = []
    for _, row in df.iterrows():
        duty = get_import_duty(row["date"])  # as_of_date-based, leakage-safe
        basis = mcx_engine.get_latest_basis(row["date"])

        # A. Persistence — pure naive baseline, no formula involved
        pred_persistence = None  # filled in after merge with mcx_today

        # B. Formula only — today's actual XAUUSD & USDINR (assume unchanged),
        #    duty applied, NO basis calibration. Tests: does the raw
        #    conversion math alone add anything over persistence?
        theo_no_ml_no_basis = theoretical_mcx_price(row["xauusd_today"], row["usdinr_today"], duty)

        # B2. Formula + basis, no ML — isolates the basis calibration's
        #     contribution on its own, independent of any ML forecast
        theo_no_ml_with_basis = theo_no_ml_no_basis * (1 + basis)

        # C. XAUUSD ML + USDINR unchanged + formula, no basis — isolates
        #    the XAUUSD model's contribution specifically
        theo_xauusd_ml_only = theoretical_mcx_price(row["xauusd_ml_price"], row["usdinr_today"], duty)

        # D. XAUUSD ML + USDINR ML + formula, no basis — both ML models,
        #    isolates their combined contribution before basis calibration
        theo_both_ml_no_basis = theoretical_mcx_price(row["xauusd_ml_price"], row["usdinr_ml_price"], duty)

        # E. Full system — both ML models + basis calibration
        theo_full = theo_both_ml_no_basis * (1 + basis)

        results.append({
            "date": row["date"], "target_date": row["target_date"],
            "pred_B_formula_only": theo_no_ml_no_basis,
            "pred_B2_formula_plus_basis": theo_no_ml_with_basis,
            "pred_C_xauusd_ml_only": theo_xauusd_ml_only,
            "pred_D_both_ml_no_basis": theo_both_ml_no_basis,
            "pred_E_full_system": theo_full,
        })

    pred_df = pd.DataFrame(results)

    mcx_actual_sorted = mcx_actual.sort_values("date")
    pred_df = pred_df.sort_values("target_date")
    matched = pd.merge_asof(
        pred_df, mcx_actual_sorted.rename(columns={"date": "mcx_actual_date", "mcx_gold_10g": "mcx_actual_price"}),
        left_on="target_date", right_on="mcx_actual_date", direction="forward", tolerance=pd.Timedelta(days=5),
    )
    matched = matched.dropna(subset=["mcx_actual_price"]).reset_index(drop=True)

    # A. Persistence — MCX price on the ORIGIN date (today), unchanged forward
    mcx_today = mcx_actual.rename(columns={"date": "date", "mcx_gold_10g": "mcx_today_price"})
    matched = matched.merge(mcx_today, on="date", how="left")
    matched["pred_A_persistence"] = matched["mcx_today_price"]

    print(f"\nMatched {len(matched)} predictions ({matched['date'].min().date()} -> {matched['date'].max().date()})")

    rungs = [
        ("A. Persistence", "pred_A_persistence"),
        ("B. Formula only (no ML, no basis)", "pred_B_formula_only"),
        ("B2. Formula + basis (no ML)", "pred_B2_formula_plus_basis"),
        ("C. XAUUSD ML + formula (no basis)", "pred_C_xauusd_ml_only"),
        ("D. XAUUSD+USDINR ML + formula (no basis)", "pred_D_both_ml_no_basis"),
        ("E. Full system (both ML + basis)", "pred_E_full_system"),
    ]

    summary_rows = []
    for label, col in rungs:
        err = matched["mcx_actual_price"] - matched[col]
        summary_rows.append({
            "rung": label, "n": len(err),
            "MAE_inr": err.abs().mean(),
            "RMSE_inr": np.sqrt((err ** 2).mean()),
            "MAPE_pct": (err.abs() / matched["mcx_actual_price"]).mean() * 100,
        })

    summary = pd.DataFrame(summary_rows)

    print("\n" + "=" * 80)
    print(f"ABLATION STUDY — {HORIZON} horizon, isolating each component's contribution")
    print("=" * 80)
    print(summary.to_string(index=False))

    print("\nHow to read this:")
    print("  A -> B    : does the deterministic formula beat naive persistence?")
    print("  B -> B2   : does basis calibration alone help, with zero ML?")
    print("  B -> C    : does the XAUUSD model add value over 'assume gold unchanged'?")
    print("  C -> D    : does adding the USDINR model add further value?")
    print("  D -> E    : does basis calibration still help on TOP of both ML models?")
    print("  A -> E    : the full, cumulative improvement of the entire system")

    # The fair, basis-controlled comparison — isolates ML's contribution
    # by holding basis calibration constant across both sides
    b2_mape = summary.loc[summary["rung"] == "B2. Formula + basis (no ML)", "MAPE_pct"].values[0]
    e_mape = summary.loc[summary["rung"] == "E. Full system (both ML + basis)", "MAPE_pct"].values[0]
    relative_improvement = (b2_mape - e_mape) / b2_mape * 100
    print(f"\nML's isolated contribution (B2 -> E, basis held constant): "
          f"{b2_mape:.2f}% -> {e_mape:.2f}% MAPE ({relative_improvement:.1f}% relative reduction)")

    out_path = PROJECT_ROOT / "evaluation" / "ablation_study_results.csv"
    matched.to_csv(out_path, index=False)
    summary.to_csv(PROJECT_ROOT / "evaluation" / "ablation_study_summary.csv", index=False)
    print(f"\nSaved -> {out_path}")


    return matched, summary


if __name__ == "__main__":
    run()