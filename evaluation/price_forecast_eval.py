# evaluation/price_forecast_eval.py
import pandas as pd
import numpy as np
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = PROJECT_ROOT / "evaluation"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

HORIZON = "20d"
HORIZON_DAYS = 20
ROUND_TRIP_COST_BPS = 10


def compute_metrics(net: pd.Series, label: str) -> dict:
    trades_per_year = 252 / HORIZON_DAYS
    ann_return = (1 + net.mean()) ** trades_per_year - 1
    ann_vol = net.std() * np.sqrt(trades_per_year)
    sharpe = ann_return / ann_vol if ann_vol > 0 else np.nan
    equity_curve = (1 + net).cumprod()
    max_dd = ((equity_curve - equity_curve.cummax()) / equity_curve.cummax()).min()
    return {
        "strategy": label, "n_trades": len(net), "win_rate": (net > 0).mean(),
        "cumulative_return": (1 + net).prod() - 1, "annualized_return": ann_return,
        "sharpe_ratio": sharpe, "max_drawdown": max_dd,
    }


def run():
    oos = pd.read_csv(EVAL_DIR / "oos_predictions.csv", parse_dates=["date"])
    baselines = pd.read_csv(PROCESSED_DIR / "xauusd_detrend_baselines.csv", parse_dates=["date"])
    df = oos.merge(baselines, on="date", how="left")

    trailing_col = f"xauusd_trailing_mean_ret_{HORIZON}"

    # --- Price-level forecast accuracy (direct answer to the stated goal) ---
    df["lgbm_predicted_raw_ret"] = df["lgbm_pred"] + df[trailing_col]
    price_col = f"xauusd_price_{HORIZON}"
    df["lgbm_predicted_price"] = df[price_col] * (1 + df["lgbm_predicted_raw_ret"])
    df["actual_future_price"] = df[price_col] * (1 + df["actual_fwd_return"])
    df["persistence_predicted_price"] = df[price_col]
    df["drift_predicted_price"] = df[price_col] * (1 + df[trailing_col])

    def price_errors(pred_col, label):
        err = df["actual_future_price"] - df[pred_col]
        return {"method": label, "MAE_usd": err.abs().mean(),
                "RMSE_usd": np.sqrt((err ** 2).mean()),
                "MAPE_pct": (err / df["actual_future_price"]).abs().mean() * 100}

    price_results = pd.DataFrame([
        price_errors("lgbm_predicted_price", "LightGBM"),
        price_errors("persistence_predicted_price", "Persistence"),
        price_errors("drift_predicted_price", "Drift (trend-follow)"),
    ])
    print("PRICE-LEVEL FORECAST ACCURACY")
    print(price_results.to_string(index=False))

    # --- Corrected strategy: bet on TOTAL predicted return (excess + drift),
    #     not excess alone — this is the fix for the doc's real finding ---
    trade_dates = oos["date"].iloc[::HORIZON_DAYS]
    trades = df[df["date"].isin(trade_dates)].copy()

    trades["position_excess_only"] = np.sign(trades["lgbm_pred"])          # old (flawed) approach
    trades["position_total_return"] = np.sign(trades["lgbm_predicted_raw_ret"])  # corrected approach

    cost = ROUND_TRIP_COST_BPS / 10000.0
    trades["net_excess_only"] = trades["position_excess_only"] * trades["actual_fwd_return"] - cost
    trades["net_total_return"] = trades["position_total_return"] * trades["actual_fwd_return"] - cost
    trades["net_buy_hold"] = trades["actual_fwd_return"]

    results = pd.DataFrame([
        compute_metrics(trades["net_excess_only"], "LightGBM (excess-sign only — old)"),
        compute_metrics(trades["net_total_return"], "LightGBM (total return — corrected)"),
        compute_metrics(trades["net_buy_hold"], "Buy & Hold"),
    ])
    print("\nSTRATEGY COMPARISON (drift-aware vs naive)")
    print(results.to_string(index=False))

    return price_results, results


if __name__ == "__main__":
    run()