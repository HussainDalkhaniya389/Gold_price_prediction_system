import pandas as pd
import numpy as np
from pathlib import Path
import sys

from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from models.xauusd_model import FeatureSchema, drop_missing_target
from models.usdinr_model import UsdinrModel

FEATURES_DIR = PROJECT_ROOT / "data" / "features"
N_FOLDS = 5
MIN_TRAIN_SIZE = 500
HORIZON_DAYS = {"10d": 10, "20d": 20, "30d": 30}
PRIMARY_HORIZON = "30d"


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


def sign_safe(x, eps=1e-12):
    return np.sign(x + eps)


def score(preds, actual):
    mae = np.mean(np.abs(preds - actual))
    directional_accuracy = np.mean(sign_safe(preds) == sign_safe(actual))
    correlation = np.corrcoef(preds, actual)[0, 1] if len(preds) > 1 and np.std(preds) > 0 else np.nan
    return {"mae": mae, "directional_accuracy": directional_accuracy, "correlation": correlation, "n": len(actual)}


def baseline_naive_zero(val_df, target_col):
    return np.zeros(len(val_df))


def baseline_persistence(val_df, target_col, ret_col):
    return val_df[ret_col].values


def baseline_historical_mean(train_df, val_df, target_col):
    return np.full(len(val_df), train_df[target_col].mean())


def baseline_ridge(train_df, val_df, target_col, schema):
    train_df = drop_missing_target(train_df, target_col)
    val_clean = drop_missing_target(val_df, target_col)
    X_train, y_train = schema.transform(train_df), train_df[target_col]
    model = Ridge(alpha=1.0, random_state=42)
    model.fit(X_train, y_train)
    return model.predict(schema.transform(val_clean)), val_clean[target_col].values


def baseline_random_forest(train_df, val_df, target_col, schema):
    train_df = drop_missing_target(train_df, target_col)
    val_clean = drop_missing_target(val_df, target_col)
    X_train, y_train = schema.transform(train_df), train_df[target_col]
    model = RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=10, random_state=42, n_jobs=-1)
    model.fit(X_train, y_train)
    return model.predict(schema.transform(val_clean)), val_clean[target_col].values


def run_horizon(df: pd.DataFrame, horizon: str):
    target_col = f"target_usdinr_excess_ret_{horizon}"
    ret_col = f"usdinr_ret_{horizon}"
    purge_gap = HORIZON_DAYS[horizon]

    print(f"\n{'=' * 70}\nUSDINR — HORIZON: {horizon} (purge gap = {purge_gap} rows)\n{'=' * 70}")

    schema = FeatureSchema(df)
    all_results = {"naive_zero": [], "persistence": [], "historical_mean": [],
                   "ridge": [], "random_forest": [], "lightgbm": []}

    for i, (train_df, val_df) in enumerate(walk_forward_splits(df, N_FOLDS, MIN_TRAIN_SIZE, purge_gap)):
        val_clean = drop_missing_target(val_df, target_col)
        if val_clean.empty:
            continue
        actual = val_clean[target_col].values

        all_results["naive_zero"].append(score(baseline_naive_zero(val_clean, target_col), actual))
        all_results["persistence"].append(score(baseline_persistence(val_clean, target_col, ret_col), actual))
        all_results["historical_mean"].append(score(baseline_historical_mean(train_df, val_clean, target_col), actual))

        preds, act_r = baseline_ridge(train_df, val_df, target_col, schema)
        all_results["ridge"].append(score(preds, act_r))

        preds, act_rf = baseline_random_forest(train_df, val_df, target_col, schema)
        all_results["random_forest"].append(score(preds, act_rf))

        model = UsdinrModel(horizon=horizon, schema=schema)
        model.fit(train_df, val_df)
        val_for_lgb = drop_missing_target(val_df, target_col)
        preds = model.predict(val_for_lgb)
        all_results["lightgbm"].append(score(preds, val_for_lgb[target_col].values))

        print(f"Fold {i+1}: n={len(val_clean)} | "
              f"zero={all_results['naive_zero'][-1]['directional_accuracy']:.3f} | "
              f"persist={all_results['persistence'][-1]['directional_accuracy']:.3f} | "
              f"mean={all_results['historical_mean'][-1]['directional_accuracy']:.3f} | "
              f"ridge={all_results['ridge'][-1]['directional_accuracy']:.3f} | "
              f"rf={all_results['random_forest'][-1]['directional_accuracy']:.3f} | "
              f"lgbm={all_results['lightgbm'][-1]['directional_accuracy']:.3f}")

    summary_rows = []
    for model_name, fold_results in all_results.items():
        if not fold_results:
            continue
        rdf = pd.DataFrame(fold_results)
        summary_rows.append({
            "model": model_name,
            "mean_directional_acc": rdf["directional_accuracy"].mean(),
            "std_directional_acc": rdf["directional_accuracy"].std(),
            "mean_correlation": rdf["correlation"].mean(),
            "mean_mae": rdf["mae"].mean(),
        })
    summary_df = pd.DataFrame(summary_rows).sort_values("mean_directional_acc", ascending=False)
    print(f"\nUSDINR {horizon} SUMMARY:")
    print(summary_df.to_string(index=False))
    return summary_df


def run():
    df = load_data()
    all_summaries = {}
    for horizon in ["10d", "20d", "30d"]:
        all_summaries[horizon] = run_horizon(df, horizon)

    print("\n" + "=" * 70)
    print("USDINR CROSS-HORIZON COMPARISON")
    print("=" * 70)
    for horizon, summary in all_summaries.items():
        lgbm_acc = summary[summary["model"] == "lightgbm"]["mean_directional_acc"].values[0]
        real_baselines = summary[~summary["model"].isin(["lightgbm", "naive_zero"])]
        best_row = real_baselines.loc[real_baselines["mean_directional_acc"].idxmax()]
        edge = lgbm_acc - best_row["mean_directional_acc"]
        print(f"  {horizon}: lightgbm={lgbm_acc:.3f} | best_baseline={best_row['model']}"
              f"({best_row['mean_directional_acc']:.3f}) | edge={edge:+.3f}")

    # Final production model
    target_col = f"target_usdinr_excess_ret_{PRIMARY_HORIZON}"
    df_clean = drop_missing_target(df, target_col)
    schema = FeatureSchema(df)
    final_model = UsdinrModel(horizon=PRIMARY_HORIZON, schema=schema)
    final_model.fit(df_clean)
    save_path = final_model.save()
    print(f"\nFinal USDINR model saved -> {save_path}")
    print("\nTop 15 features:")
    print(final_model.feature_importance(15).to_string(index=False))

    return all_summaries


if __name__ == "__main__":
    run()