import pandas as pd
import numpy as np
from pathlib import Path
import sys
import json
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.utils import append_or_update_csv
from models.xauusd_model import XauusdModel
from models.usdinr_model import UsdinrModel
from models.mcx_formula import MCXFormulaEngine, get_import_duty

FEATURES_DIR = PROJECT_ROOT / "data" / "features"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ARTIFACTS_DIR = PROJECT_ROOT / "models" / "artifacts"
EVAL_DIR = PROJECT_ROOT / "evaluation"

HORIZON = "30d"
HORIZON_DAYS = 30

XAUUSD_DRIVER_FEATURES = [
    ("real_yield_trend_60d", "Real yields", "inverse"),
    ("dxy_return_vol_20", "Dollar volatility", "context"),
    ("cot_open_interest_chg_1w", "COT positioning", "context"),
    ("fed_funds_trend_60d", "Fed policy trend", "inverse"),
    ("breakeven_inflation", "Inflation expectations", "direct"),
    ("gold_move_threshold", "Gold volatility regime", "context"),
]
USDINR_DRIVER_FEATURES = [
    ("usdinr_return_vol_20", "USDINR volatility", "context"),
    ("noncomm_net_long", "Gold speculator positioning", "context"),
    ("dxy_return_vol_20", "Dollar volatility", "context"),
]


def load_latest_row():
    df = pd.read_csv(FEATURES_DIR / "master_features_with_regime.csv", parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)
    latest = df.iloc[[-1]].copy()

    xauusd_baselines = pd.read_csv(PROCESSED_DIR / "xauusd_detrend_baselines.csv", parse_dates=["date"])
    usdinr_baselines = pd.read_csv(PROCESSED_DIR / "usdinr_detrend_baselines.csv", parse_dates=["date"])
    latest = latest.merge(xauusd_baselines, on="date", how="left")
    latest = latest.merge(usdinr_baselines, on="date", how="left")

    # FIX: only check FEATURE columns for missing values. target_* columns
    # are SUPPOSED to be NaN on the latest row — there's no future data yet
    # to compute a 10/20/30-day-forward target from. Checking them was a
    # false alarm that fired on every single run, regardless of real data
    # health.
    feature_cols = [c for c in latest.columns if not c.startswith("target_")]
    if latest[feature_cols].isnull().any(axis=1).values[0]:
        missing = latest[feature_cols].columns[latest[feature_cols].isnull().any()].tolist()
        print(f"WARNING: latest row has missing FEATURE values in: {missing}")
        print("This usually means build_features.py needs to be rerun with fresh ingestion data.")

    return df, latest


def get_error_std_from_backtest() -> float:
    path = EVAL_DIR / "mcx_endtoend_results.csv"
    if not path.exists():
        print("WARNING: no backtest results found — using a rough 5% fallback range.")
        return None
    results = pd.read_csv(path)
    pct_errors = (results["error"] / results["mcx_actual_price"]).abs()
    return pct_errors.std()


def summarize_driver(row: pd.Series, col: str, label: str, direction: str) -> str:
    if col not in row.index or pd.isna(row[col]):
        return f"  {label}: (unavailable)"
    val = row[col]
    if "trend" in col or "chg" in col:
        arrow = "↑" if val > 0 else "↓" if val < 0 else "→"
    else:
        arrow = "•"
    return f"  {arrow} {label}: {val:.4f}"


def run():
    df, latest = load_latest_row()
    as_of_date = latest["date"].iloc[0]
    print(f"Generating {HORIZON} forecast as of {as_of_date.date()}...\n")

    xauusd_model = XauusdModel.load(ARTIFACTS_DIR / f"xauusd_model_{HORIZON}.joblib")
    usdinr_model = UsdinrModel.load(ARTIFACTS_DIR / f"usdinr_model_{HORIZON}.joblib")
    mcx_engine = MCXFormulaEngine.load(ARTIFACTS_DIR / "mcx_formula_engine.joblib")

    xauusd_trailing = latest[f"xauusd_trailing_mean_ret_{HORIZON}"].iloc[0]
    usdinr_trailing = latest[f"usdinr_trailing_mean_ret_{HORIZON}"].iloc[0]
    xauusd_today = latest[f"xauusd_price_{HORIZON}"].iloc[0]
    usdinr_today = latest[f"usdinr_price_{HORIZON}"].iloc[0]

    xauusd_excess_pred = xauusd_model.predict(latest)[0]
    usdinr_excess_pred = usdinr_model.predict(latest)[0]

    xauusd_pred_price = xauusd_today * (1 + xauusd_excess_pred + xauusd_trailing)
    usdinr_pred_price = usdinr_today * (1 + usdinr_excess_pred + usdinr_trailing)

    target_date = as_of_date + pd.tseries.offsets.BDay(HORIZON_DAYS)

    mcx_pred = mcx_engine.predict(
        xauusd_pred=xauusd_pred_price, usdinr_pred=usdinr_pred_price,
        target_date=target_date, as_of_date=as_of_date,
    )
    base_price = mcx_pred["predicted_mcx_price"]

    mcx_actual = pd.read_csv(PROCESSED_DIR / "mcx_gold_clean.csv", parse_dates=["date"])
    current_mcx = mcx_actual.sort_values("date")["mcx_gold_10g"].iloc[-1]
    current_mcx_date = mcx_actual.sort_values("date")["date"].iloc[-1]

    # NOTE: current_mcx_date can lag as_of_date if MCX data wasn't
    # refreshed today — that's a data-freshness issue, addressed in the
    # next step (scheduling), not something this file should silently
    # paper over. Flag it plainly so it's visible in the output.
    staleness_days = (as_of_date - current_mcx_date).days
    if staleness_days > 1:
        print(f"WARNING: MCX reference price is {staleness_days} calendar days old "
              f"({current_mcx_date.date()}) relative to the forecast date "
              f"({as_of_date.date()}). Run ingestion/fetch_market_data.py to refresh MCX data.")

    error_std_pct = get_error_std_from_backtest()
    if error_std_pct is not None:
        bear_price = base_price * (1 - error_std_pct)
        bull_price = base_price * (1 + error_std_pct)
        confidence_note = f"Range reflects ±1 std. dev. of historical forecast error ({error_std_pct*100:.1f}%)"
    else:
        bear_price = base_price * 0.95
        bull_price = base_price * 1.05
        confidence_note = "Range is a rough ±5% fallback (no backtest error data found)"

    expected_change_pct = (base_price - current_mcx) / current_mcx * 100

    print("=" * 60)
    print("INDIAN GOLD FORECAST")
    print("=" * 60)
    print(f"\nCurrent MCX Gold (10g), as of {current_mcx_date.date()}")
    print(f"  ₹{current_mcx:,.0f}")
    print(f"\n{HORIZON_DAYS}-Day Forecast (target ~{target_date.date()})")
    print(f"  ₹{base_price:,.0f}")
    print(f"\nExpected Change")
    print(f"  {expected_change_pct:+.1f}%")
    print(f"\nForecast Range")
    print(f"  Bear: ₹{bear_price:,.0f}")
    print(f"  Base: ₹{base_price:,.0f}")
    print(f"  Bull: ₹{bull_price:,.0f}")
    print(f"\n  {confidence_note}")

    print(f"\nRegime: {latest['regime'].iloc[0]}")
    print(f"\nKey Drivers (XAUUSD model)")
    for col, label, direction in XAUUSD_DRIVER_FEATURES:
        print(summarize_driver(latest.iloc[0], col, label, direction))
    print(f"\nKey Drivers (USDINR model)")
    for col, label, direction in USDINR_DRIVER_FEATURES:
        print(summarize_driver(latest.iloc[0], col, label, direction))

    print(f"\nComponent forecasts:")
    print(f"  XAUUSD: ${xauusd_today:,.2f} -> ${xauusd_pred_price:,.2f} ({(xauusd_pred_price/xauusd_today-1)*100:+.2f}%)")
    print(f"  USDINR: ₹{usdinr_today:.2f} -> ₹{usdinr_pred_price:.2f} ({(usdinr_pred_price/usdinr_today-1)*100:+.2f}%)")
    print(f"  Duty applied: {mcx_pred['duty_applied']*100:.0f}%")
    print(f"  Local basis applied: {mcx_pred['basis_pct_applied']:+.2f}%")

    forecast_output = {
        "as_of_date": as_of_date.strftime("%Y-%m-%d"),
        "target_date": target_date.strftime("%Y-%m-%d"),
        "current_mcx_price": round(float(current_mcx), 2),
        "current_mcx_date": current_mcx_date.strftime("%Y-%m-%d"),
        "mcx_reference_staleness_days": staleness_days,
        "base_forecast": round(float(base_price), 2),
        "bear_forecast": round(float(bear_price), 2),
        "bull_forecast": round(float(bull_price), 2),
        "expected_change_pct": round(float(expected_change_pct), 2),
        "regime": latest["regime"].iloc[0],
        "xauusd_current": round(float(xauusd_today), 2),
        "xauusd_forecast": round(float(xauusd_pred_price), 2),
        "usdinr_current": round(float(usdinr_today), 2),
        "usdinr_forecast": round(float(usdinr_pred_price), 2),
        "duty_applied_pct": round(float(mcx_pred["duty_applied"]) * 100, 1),
        "basis_applied_pct": round(float(mcx_pred["basis_pct_applied"]), 2),
        "generated_at": datetime.now().isoformat(),
    }

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVAL_DIR / "forecast_latest.json"
    with open(out_path, "w") as f:
        json.dump(forecast_output, f, indent=2)
    print(f"\nSaved forecast JSON -> {out_path}")

    forecast_history_path = EVAL_DIR / "forecast_history.csv"
    history_row = pd.DataFrame([forecast_output])
    combined_history = append_or_update_csv(
        forecast_history_path, history_row, dedup_keys=["as_of_date"]
    )
    print(f"Forecast history: {len(combined_history)} total entries -> {forecast_history_path}")

    return forecast_output


if __name__ == "__main__":
    run()