import pandas as pd
import numpy as np
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from models.xauusd_model import XauusdModel, FeatureSchema, drop_missing_target
from sklearn.ensemble import RandomForestRegressor

FEATURES_DIR = PROJECT_ROOT / "data" / "features"
N_FOLDS = 5
MIN_TRAIN_SIZE = 500
HORIZON = "20d"
HORIZON_DAYS = 20

# Illustrative round-trip cost assumption (spread + slippage) for a
# gold futures-style position. Adjust to match your actual broker/
# instrument once this moves toward real deployment.
ROUND_TRIP_COST_BPS = 10


def load_data() -> pd.DataFrame:
    path = FEATURES_DIR / "master_features_with_regime.csv"
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values("date").reset_index(drop=True)


def walk_forward_splits(df, n_folds, min_train_size, purge_gap):
    n = len(df)
    remaining = n - min_train_size
    fold_size = remaining // n_folds
    for fold in range(n_folds):
        train_end = min_train_size + fold * fold_size
        val_start = train_end + purge_gap
        val_end = val_start + fold_size if fold < n_folds - 1 else n
        if val_start >= n:
            continue
        yield df.iloc[:train_end], df.iloc[val_start:val_end]


def get_non_overlapping_signal_dates(dates: pd.Series, horizon_days: int) -> pd.Series:
    """
    Daily rows produce overlapping horizon_days-ahead predictions —
    today's and tomorrow's both reference a ~20-day-forward window that
    shares 19 days in common. Trading on every single row would count
    the same underlying price moves many times over and wildly overstate
    both risk and return. Selecting every Nth row (N = horizon) gives
    genuinely independent, non-overlapping trades — the only way to
    build an honest equity curve here.
    """
    return dates.iloc[::horizon_days]


def collect_out_of_sample_predictions(df: pd.DataFrame) -> pd.DataFrame:
    """
    Runs the same walk-forward folds as training, but this time records
    every out-of-sample prediction (LightGBM and Random Forest) alongside
    the actual realized RAW forward return — not the de-trended target —
    since real trading P&L is driven by actual price moves, not excess-
    over-trend. Concatenating all folds gives one continuous, genuinely
    out-of-sample record to backtest against.
    """
    target_col = f"target_xauusd_excess_ret_{HORIZON}"
    schema = FeatureSchema(df)

    all_rows = []
    for train_df, val_df in walk_forward_splits(df, N_FOLDS, MIN_TRAIN_SIZE, HORIZON_DAYS):
        val_clean = drop_missing_target(val_df, target_col)
        if val_clean.empty:
            continue

        lgb_model = XauusdModel(horizon=HORIZON, schema=schema)
        lgb_model.fit(train_df, val_df)
        lgb_preds = lgb_model.predict(val_clean)

        train_rf_clean = drop_missing_target(train_df, target_col)
        X_train, y_train = schema.transform(train_rf_clean), train_rf_clean[target_col]
        rf_model = RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=10,
                                          random_state=42, n_jobs=-1)
        rf_model.fit(X_train, y_train)
        rf_preds = rf_model.predict(schema.transform(val_clean))

        # Actual RAW forward return — what a real position would earn,
        # computed directly from price, independent of the de-trended target
        raw_actual = val_clean["xauusd"].pct_change(HORIZON_DAYS).shift(-HORIZON_DAYS)
        # Recompute properly from the full df to get the true forward price,
        # since val_clean alone doesn't contain the rows HORIZON_DAYS ahead
        full_price = df.set_index("date")["xauusd"]
        fwd_price = full_price.reindex(val_clean["date"] + pd.tseries.offsets.BDay(HORIZON_DAYS))
        # Simpler and robust: look up forward return via row-position offset in df
        idx_in_df = df.set_index("date").index.get_indexer(val_clean["date"])
        fwd_returns = []
        for pos in idx_in_df:
            if pos == -1 or pos + HORIZON_DAYS >= len(df):
                fwd_returns.append(np.nan)
            else:
                fwd_returns.append(df["xauusd"].iloc[pos + HORIZON_DAYS] / df["xauusd"].iloc[pos] - 1)

        chunk = pd.DataFrame({
            "date": val_clean["date"].values,
            "lgbm_pred": lgb_preds,
            "rf_pred": rf_preds,
            "actual_fwd_return": fwd_returns,
        })
        all_rows.append(chunk)

    result = pd.concat(all_rows, ignore_index=True).dropna(subset=["actual_fwd_return"])
    return result.sort_values("date").reset_index(drop=True)


def simulate_strategy(oos_df: pd.DataFrame, pred_col: str, cost_bps: float = ROUND_TRIP_COST_BPS) -> pd.DataFrame:
    """
    Non-overlapping simulation: only trade on every Nth row (N = horizon),
    long if predicted excess return > 0, short if < 0. Costs are deducted
    once per trade (round-trip), not per day.
    """
    trade_dates = get_non_overlapping_signal_dates(oos_df["date"], HORIZON_DAYS)
    trades = oos_df[oos_df["date"].isin(trade_dates)].copy()

    trades["position"] = np.sign(trades[pred_col])
    trades["gross_return"] = trades["position"] * trades["actual_fwd_return"]
    trades["cost"] = cost_bps / 10000.0
    trades["net_return"] = trades["gross_return"] - trades["cost"]

    return trades


def compute_metrics(trades: pd.DataFrame, label: str) -> dict:
    net = trades["net_return"]
    n_trades = len(net)
    win_rate = (net > 0).mean()
    cumulative_return = (1 + net).prod() - 1

    trades_per_year = 252 / HORIZON_DAYS
    ann_return = (1 + net.mean()) ** trades_per_year - 1
    ann_vol = net.std() * np.sqrt(trades_per_year)
    sharpe = ann_return / ann_vol if ann_vol > 0 else np.nan

    equity_curve = (1 + net).cumprod()
    running_max = equity_curve.cummax()
    drawdown = (equity_curve - running_max) / running_max
    max_drawdown = drawdown.min()

    return {
        "strategy": label, "n_trades": n_trades, "win_rate": win_rate,
        "cumulative_return": cumulative_return, "annualized_return": ann_return,
        "annualized_vol": ann_vol, "sharpe_ratio": sharpe, "max_drawdown": max_drawdown,
    }


def run():
    print("Loading data and generating out-of-sample predictions (this refits each fold)...")
    df = load_data()
    oos_df = collect_out_of_sample_predictions(df)
    print(f"Out-of-sample predictions collected: {len(oos_df)} rows "
          f"({oos_df['date'].min().date()} -> {oos_df['date'].max().date()})")

    results = []

    lgbm_trades = simulate_strategy(oos_df, "lgbm_pred")
    results.append(compute_metrics(lgbm_trades, "LightGBM (long/short)"))

    rf_trades = simulate_strategy(oos_df, "rf_pred")
    results.append(compute_metrics(rf_trades, "Random Forest (long/short)"))

    # Buy-and-hold benchmark: always long, same non-overlapping trade dates,
    # so it's directly comparable rather than a full daily-compounded curve
    trade_dates = get_non_overlapping_signal_dates(oos_df["date"], HORIZON_DAYS)
    bh_trades = oos_df[oos_df["date"].isin(trade_dates)].copy()
    bh_trades["position"] = 1
    bh_trades["gross_return"] = bh_trades["actual_fwd_return"]
    bh_trades["cost"] = 0  # no trading, no repeated cost
    bh_trades["net_return"] = bh_trades["gross_return"]
    results.append(compute_metrics(bh_trades, "Buy & Hold (benchmark)"))

    results_df = pd.DataFrame(results)
    print("\n" + "=" * 80)
    print(f"BACKTEST RESULTS — {HORIZON} horizon, non-overlapping trades, "
          f"{ROUND_TRIP_COST_BPS}bps round-trip cost")
    print("=" * 80)
    print(results_df.to_string(index=False))

    print("\nInterpretation:")
    print("  - A strategy must beat Buy & Hold on a risk-adjusted basis (Sharpe), not just")
    print("    raw return, to be worth the added complexity and trading activity.")
    print("  - max_drawdown shows the worst peak-to-trough loss an investor would have lived")
    print("    through — a high-return strategy with a brutal drawdown may not be usable.")
    print(f"  - n_trades is small by design (non-overlapping {HORIZON_DAYS}-day windows over")
    print("    ~7 years) — treat these results as suggestive, not statistically definitive.")

    out_path = PROJECT_ROOT / "evaluation" / "backtest_results.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(out_path, index=False)
    oos_df.to_csv(PROJECT_ROOT / "evaluation" / "oos_predictions.csv", index=False)
    print(f"\nSaved -> {out_path}")

    return results_df


if __name__ == "__main__":
    run()