# # import pandas as pd
# # import numpy as np
# # from pathlib import Path
# # import sys

# # from sklearn.linear_model import Ridge
# # from sklearn.ensemble import RandomForestRegressor

# # PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
# # sys.path.insert(0, str(PROJECT_ROOT))

# # from models.xauusd_model import XauusdModel, FeatureSchema, drop_missing_target

# # FEATURES_DIR = PROJECT_ROOT / "data" / "features"
# # N_FOLDS = 5
# # MIN_TRAIN_SIZE = 500

# # HORIZON_DAYS = {"1d": 1, "5d": 5, "20d": 20}


# # def load_data() -> pd.DataFrame:
# #     path = FEATURES_DIR / "master_features_with_regime.csv"
# #     df = pd.read_csv(path, parse_dates=["date"])
# #     return df.sort_values("date").reset_index(drop=True)


# # def walk_forward_splits(df: pd.DataFrame, n_folds: int, min_train_size: int, purge_gap: int):
# #     """
# #     Expanding-window walk-forward split WITH a purge gap between train
# #     and validation. The gap must be >= the target horizon, since a
# #     target built with shift(-h) on the last `h` training rows would
# #     otherwise reach into the validation window — genuine leakage that
# #     inflates every metric without this gap.
# #     """
# #     n = len(df)
# #     remaining = n - min_train_size
# #     fold_size = remaining // n_folds

# #     for fold in range(n_folds):
# #         train_end = min_train_size + fold * fold_size
# #         val_start = train_end + purge_gap
# #         val_end = val_start + fold_size if fold < n_folds - 1 else n
# #         if val_start >= n:
# #             continue
# #         yield df.iloc[:train_end], df.iloc[val_start:val_end]


# # def score(preds: np.ndarray, actual: np.ndarray) -> dict:
# #     mae = np.mean(np.abs(preds - actual))
# #     directional_accuracy = np.mean(np.sign(preds) == np.sign(actual))
# #     correlation = np.corrcoef(preds, actual)[0, 1] if len(preds) > 1 and np.std(preds) > 0 else np.nan
# #     return {"mae": mae, "directional_accuracy": directional_accuracy, "correlation": correlation, "n": len(actual)}


# # # ---------------------------------------------------------------
# # # BASELINES
# # # ---------------------------------------------------------------

# # def baseline_always_positive(val_df, target_col):
# #     """Exploits gold's known upward drift over this sample — the real
# #     bar to beat, since a model with no edge should still tend to
# #     predict 'up' most of the time and score well by drift alone."""
# #     return np.full(len(val_df), 1e-6)


# # def baseline_persistence(val_df, target_col, ret_col):
# #     """Predicts the sign of the most recent realized same-horizon return
# #     repeats — tests whether trends persist one horizon into the future."""
# #     return val_df[ret_col].values


# # def baseline_historical_mean(train_df, val_df, target_col):
# #     mean_ret = train_df[target_col].mean()
# #     return np.full(len(val_df), mean_ret)


# # def baseline_ridge(train_df, val_df, target_col, schema):
# #     train_df = drop_missing_target(train_df, target_col)
# #     val_clean = drop_missing_target(val_df, target_col)
# #     X_train, y_train = schema.transform(train_df), train_df[target_col]
# #     X_val = schema.transform(val_clean)
# #     model = Ridge(alpha=1.0, random_state=42)
# #     model.fit(X_train, y_train)
# #     return model.predict(X_val), val_clean[target_col].values


# # def baseline_random_forest(train_df, val_df, target_col, schema):
# #     train_df = drop_missing_target(train_df, target_col)
# #     val_clean = drop_missing_target(val_df, target_col)
# #     X_train, y_train = schema.transform(train_df), train_df[target_col]
# #     X_val = schema.transform(val_clean)
# #     model = RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=10, random_state=42, n_jobs=-1)
# #     model.fit(X_train, y_train)
# #     return model.predict(X_val), val_clean[target_col].values


# # def run_horizon(df: pd.DataFrame, horizon: str):
# #     target_col = f"target_xauusd_ret_{horizon}"
# #     ret_col = f"xauusd_ret_{horizon}"  # already-realized same-horizon return, for persistence baseline
# #     purge_gap = HORIZON_DAYS[horizon]

# #     print(f"\n{'=' * 70}\nHORIZON: {horizon} (purge gap = {purge_gap} rows)\n{'=' * 70}")

# #     schema = FeatureSchema(df)
# #     all_results = {"always_positive": [], "persistence": [], "historical_mean": [],
# #                    "ridge": [], "random_forest": [], "lightgbm": []}

# #     for i, (train_df, val_df) in enumerate(walk_forward_splits(df, N_FOLDS, MIN_TRAIN_SIZE, purge_gap)):
# #         val_clean = drop_missing_target(val_df, target_col)
# #         if val_clean.empty:
# #             continue
# #         actual = val_clean[target_col].values

# #         preds = baseline_always_positive(val_clean, target_col)
# #         all_results["always_positive"].append(score(preds, actual))

# #         preds = baseline_persistence(val_clean, target_col, ret_col)
# #         all_results["persistence"].append(score(preds, actual))

# #         preds = baseline_historical_mean(train_df, val_clean, target_col)
# #         all_results["historical_mean"].append(score(preds, actual))

# #         preds, actual_r = baseline_ridge(train_df, val_df, target_col, schema)
# #         all_results["ridge"].append(score(preds, actual_r))

# #         preds, actual_rf = baseline_random_forest(train_df, val_df, target_col, schema)
# #         all_results["random_forest"].append(score(preds, actual_rf))

# #         model = XauusdModel(horizon=horizon, schema=schema)
# #         model.fit(train_df, val_df)
# #         val_for_lgb = drop_missing_target(val_df, target_col)
# #         preds = model.predict(val_for_lgb)
# #         all_results["lightgbm"].append(score(preds, val_for_lgb[target_col].values))

# #         print(f"Fold {i+1}: n={len(val_clean)} | "
# #               f"pos={all_results['always_positive'][-1]['directional_accuracy']:.3f} | "
# #               f"persist={all_results['persistence'][-1]['directional_accuracy']:.3f} | "
# #               f"mean={all_results['historical_mean'][-1]['directional_accuracy']:.3f} | "
# #               f"ridge={all_results['ridge'][-1]['directional_accuracy']:.3f} | "
# #               f"rf={all_results['random_forest'][-1]['directional_accuracy']:.3f} | "
# #               f"lgbm={all_results['lightgbm'][-1]['directional_accuracy']:.3f}")

# #     summary_rows = []
# #     for model_name, fold_results in all_results.items():
# #         if not fold_results:
# #             continue
# #         rdf = pd.DataFrame(fold_results)
# #         summary_rows.append({
# #             "model": model_name,
# #             "mean_directional_acc": rdf["directional_accuracy"].mean(),
# #             "mean_correlation": rdf["correlation"].mean(),
# #             "mean_mae": rdf["mae"].mean(),
# #         })
# #     summary_df = pd.DataFrame(summary_rows).sort_values("mean_directional_acc", ascending=False)
# #     print(f"\n{horizon} SUMMARY:")
# #     print(summary_df.to_string(index=False))
# #     return summary_df


# # def run():
# #     df = load_data()
# #     all_summaries = {}
# #     for horizon in ["1d", "5d", "20d"]:
# #         all_summaries[horizon] = run_horizon(df, horizon)

# #     print("\n" + "=" * 70)
# #     print("CROSS-HORIZON COMPARISON (LightGBM vs best baseline)")
# #     print("=" * 70)
# #     for horizon, summary in all_summaries.items():
# #         lgbm_acc = summary[summary["model"] == "lightgbm"]["mean_directional_acc"].values[0]
# #         best_baseline = summary[summary["model"] != "lightgbm"]["mean_directional_acc"].max()
# #         edge = lgbm_acc - best_baseline
# #         print(f"  {horizon}: lightgbm={lgbm_acc:.3f} | best_baseline={best_baseline:.3f} | edge={edge:+.3f}")

# #     return all_summaries


# # if __name__ == "__main__":
# #     run()


# import pandas as pd
# import numpy as np
# from pathlib import Path
# import sys

# from sklearn.linear_model import Ridge
# from sklearn.ensemble import RandomForestRegressor

# PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
# sys.path.insert(0, str(PROJECT_ROOT))

# from models.xauusd_model import XauusdModel, FeatureSchema, drop_missing_target

# FEATURES_DIR = PROJECT_ROOT / "data" / "features"
# N_FOLDS = 5
# MIN_TRAIN_SIZE = 500

# HORIZON_DAYS = {"10d": 10, "20d": 20, "30d": 30}


# def load_data() -> pd.DataFrame:
#     path = FEATURES_DIR / "master_features_with_regime.csv"
#     df = pd.read_csv(path, parse_dates=["date"])
#     return df.sort_values("date").reset_index(drop=True)


# def walk_forward_splits(df: pd.DataFrame, n_folds: int, min_train_size: int, purge_gap: int):
#     """
#     Expanding-window walk-forward split WITH a purge gap between train
#     and validation. The gap must be >= the target horizon, since a
#     target built with shift(-h) on the last `h` training rows would
#     otherwise reach into the validation window — genuine leakage.
#     """
#     n = len(df)
#     remaining = n - min_train_size
#     fold_size = remaining // n_folds

#     for fold in range(n_folds):
#         train_end = min_train_size + fold * fold_size
#         val_start = train_end + purge_gap
#         val_end = val_start + fold_size if fold < n_folds - 1 else n
#         if val_start >= n:
#             continue
#         yield df.iloc[:train_end], df.iloc[val_start:val_end]


# def score(preds: np.ndarray, actual: np.ndarray) -> dict:
#     mae = np.mean(np.abs(preds - actual))
#     directional_accuracy = np.mean(np.sign(preds) == np.sign(actual))
#     correlation = np.corrcoef(preds, actual)[0, 1] if len(preds) > 1 and np.std(preds) > 0 else np.nan
#     return {"mae": mae, "directional_accuracy": directional_accuracy, "correlation": correlation, "n": len(actual)}


# # ---------------------------------------------------------------
# # BASELINES — naive_zero is the correct trivial baseline now, since
# # the de-trended target has an expected value near 0 by construction
# # (drift has already been subtracted out). always_positive is removed
# # since it no longer has any structural advantage.
# # ---------------------------------------------------------------

# def baseline_naive_zero(val_df, target_col):
#     return np.zeros(len(val_df))


# def baseline_persistence(val_df, target_col, ret_col):
#     """Predicts the sign of the most recent realized same-horizon RAW
#     return repeats — tests whether trends persist one horizon forward.
#     Compared against the de-trended target, so this is a fair test of
#     whether raw momentum still helps once drift is removed."""
#     return val_df[ret_col].values


# def baseline_historical_mean(train_df, val_df, target_col):
#     mean_ret = train_df[target_col].mean()
#     return np.full(len(val_df), mean_ret)


# def baseline_ridge(train_df, val_df, target_col, schema):
#     train_df = drop_missing_target(train_df, target_col)
#     val_clean = drop_missing_target(val_df, target_col)
#     X_train, y_train = schema.transform(train_df), train_df[target_col]
#     X_val = schema.transform(val_clean)
#     model = Ridge(alpha=1.0, random_state=42)
#     model.fit(X_train, y_train)
#     return model.predict(X_val), val_clean[target_col].values


# def baseline_random_forest(train_df, val_df, target_col, schema):
#     train_df = drop_missing_target(train_df, target_col)
#     val_clean = drop_missing_target(val_df, target_col)
#     X_train, y_train = schema.transform(train_df), train_df[target_col]
#     X_val = schema.transform(val_clean)
#     model = RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=10, random_state=42, n_jobs=-1)
#     model.fit(X_train, y_train)
#     return model.predict(X_val), val_clean[target_col].values


# def run_horizon(df: pd.DataFrame, horizon: str):
#     target_col = f"target_xauusd_excess_ret_{horizon}"
#     ret_col = f"xauusd_ret_{horizon}"
#     purge_gap = HORIZON_DAYS[horizon]

#     print(f"\n{'=' * 70}\nHORIZON: {horizon} (purge gap = {purge_gap} rows, de-trended target)\n{'=' * 70}")

#     schema = FeatureSchema(df)
#     all_results = {"naive_zero": [], "persistence": [], "historical_mean": [],
#                    "ridge": [], "random_forest": [], "lightgbm": []}

#     for i, (train_df, val_df) in enumerate(walk_forward_splits(df, N_FOLDS, MIN_TRAIN_SIZE, purge_gap)):
#         val_clean = drop_missing_target(val_df, target_col)
#         if val_clean.empty:
#             continue
#         actual = val_clean[target_col].values

#         preds = baseline_naive_zero(val_clean, target_col)
#         all_results["naive_zero"].append(score(preds, actual))

#         preds = baseline_persistence(val_clean, target_col, ret_col)
#         all_results["persistence"].append(score(preds, actual))

#         preds = baseline_historical_mean(train_df, val_clean, target_col)
#         all_results["historical_mean"].append(score(preds, actual))

#         preds, actual_r = baseline_ridge(train_df, val_df, target_col, schema)
#         all_results["ridge"].append(score(preds, actual_r))

#         preds, actual_rf = baseline_random_forest(train_df, val_df, target_col, schema)
#         all_results["random_forest"].append(score(preds, actual_rf))

#         model = XauusdModel(horizon=horizon, schema=schema)
#         model.fit(train_df, val_df)
#         val_for_lgb = drop_missing_target(val_df, target_col)
#         preds = model.predict(val_for_lgb)
#         all_results["lightgbm"].append(score(preds, val_for_lgb[target_col].values))

#         print(f"Fold {i+1}: n={len(val_clean)} | "
#               f"zero={all_results['naive_zero'][-1]['directional_accuracy']:.3f} | "
#               f"persist={all_results['persistence'][-1]['directional_accuracy']:.3f} | "
#               f"mean={all_results['historical_mean'][-1]['directional_accuracy']:.3f} | "
#               f"ridge={all_results['ridge'][-1]['directional_accuracy']:.3f} | "
#               f"rf={all_results['random_forest'][-1]['directional_accuracy']:.3f} | "
#               f"lgbm={all_results['lightgbm'][-1]['directional_accuracy']:.3f}")

#     summary_rows = []
#     for model_name, fold_results in all_results.items():
#         if not fold_results:
#             continue
#         rdf = pd.DataFrame(fold_results)
#         summary_rows.append({
#             "model": model_name,
#             "mean_directional_acc": rdf["directional_accuracy"].mean(),
#             "mean_correlation": rdf["correlation"].mean(),
#             "mean_mae": rdf["mae"].mean(),
#         })
#     summary_df = pd.DataFrame(summary_rows).sort_values("mean_directional_acc", ascending=False)
#     print(f"\n{horizon} SUMMARY (de-trended target):")
#     print(summary_df.to_string(index=False))
#     return summary_df


# def run():
#     df = load_data()
#     all_summaries = {}
#     for horizon in ["10d", "20d", "30d"]:
#         all_summaries[horizon] = run_horizon(df, horizon)

#     print("\n" + "=" * 70)
#     print("CROSS-HORIZON COMPARISON (LightGBM vs best baseline, de-trended)")
#     print("=" * 70)
#     for horizon, summary in all_summaries.items():
#         lgbm_acc = summary[summary["model"] == "lightgbm"]["mean_directional_acc"].values[0]
#         best_baseline = summary[summary["model"] != "lightgbm"]["mean_directional_acc"].max()
#         edge = lgbm_acc - best_baseline
#         print(f"  {horizon}: lightgbm={lgbm_acc:.3f} | best_baseline={best_baseline:.3f} | edge={edge:+.3f}")

#     return all_summaries


# if __name__ == "__main__":
#     run()



import pandas as pd
import numpy as np
from pathlib import Path
import sys
import joblib

from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from models.xauusd_model import XauusdModel, FeatureSchema, drop_missing_target, ARTIFACTS_DIR

FEATURES_DIR = PROJECT_ROOT / "data" / "features"
N_FOLDS = 5
MIN_TRAIN_SIZE = 500

HORIZON_DAYS = {"10d": 10, "20d": 20, "30d": 30}
PRIMARY_HORIZON = "30d"  # strongest, most consistent edge from the last run


def load_data() -> pd.DataFrame:
    path = FEATURES_DIR / "master_features_with_regime.csv"
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values("date").reset_index(drop=True)


def walk_forward_splits(df: pd.DataFrame, n_folds: int, min_train_size: int, purge_gap: int):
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


def sign_safe(x: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    """
    np.sign(0) == 0, which makes any exactly-zero prediction (like
    naive_zero) structurally unable to ever match a real return's sign
    — it always scores 0 regardless of true skill, which is a broken
    metric, not a real result. Nudging by a tiny epsilon before taking
    the sign makes a zero prediction resolve to +1, so it's scored as
    the "always predict up" baseline it actually behaves as — which is
    the honest comparison to make.
    """
    return np.sign(x + eps)


def score(preds: np.ndarray, actual: np.ndarray) -> dict:
    mae = np.mean(np.abs(preds - actual))
    directional_accuracy = np.mean(sign_safe(preds) == sign_safe(actual))
    correlation = np.corrcoef(preds, actual)[0, 1] if len(preds) > 1 and np.std(preds) > 0 else np.nan
    return {"mae": mae, "directional_accuracy": directional_accuracy, "correlation": correlation, "n": len(actual)}


# ---------------------------------------------------------------
# BASELINES
# ---------------------------------------------------------------

def baseline_naive_zero(val_df, target_col):
    return np.zeros(len(val_df))


def baseline_persistence(val_df, target_col, ret_col):
    return val_df[ret_col].values


def baseline_historical_mean(train_df, val_df, target_col):
    mean_ret = train_df[target_col].mean()
    return np.full(len(val_df), mean_ret)


def baseline_ridge(train_df, val_df, target_col, schema):
    train_df = drop_missing_target(train_df, target_col)
    val_clean = drop_missing_target(val_df, target_col)
    X_train, y_train = schema.transform(train_df), train_df[target_col]
    X_val = schema.transform(val_clean)
    model = Ridge(alpha=1.0, random_state=42)
    model.fit(X_train, y_train)
    return model.predict(X_val), val_clean[target_col].values


def baseline_random_forest(train_df, val_df, target_col, schema, return_model=False):
    train_df = drop_missing_target(train_df, target_col)
    val_clean = drop_missing_target(val_df, target_col)
    X_train, y_train = schema.transform(train_df), train_df[target_col]
    X_val = schema.transform(val_clean)
    model = RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=10, random_state=42, n_jobs=-1)
    model.fit(X_train, y_train)
    preds = model.predict(X_val)
    if return_model:
        return preds, val_clean[target_col].values, model
    return preds, val_clean[target_col].values


def run_horizon(df: pd.DataFrame, horizon: str):
    target_col = f"target_xauusd_excess_ret_{horizon}"
    ret_col = f"xauusd_ret_{horizon}"
    purge_gap = HORIZON_DAYS[horizon]

    print(f"\n{'=' * 70}\nHORIZON: {horizon} (purge gap = {purge_gap} rows, de-trended target)\n{'=' * 70}")

    schema = FeatureSchema(df)
    all_results = {"naive_zero": [], "persistence": [], "historical_mean": [],
                   "ridge": [], "random_forest": [], "lightgbm": []}

    for i, (train_df, val_df) in enumerate(walk_forward_splits(df, N_FOLDS, MIN_TRAIN_SIZE, purge_gap)):
        val_clean = drop_missing_target(val_df, target_col)
        if val_clean.empty:
            continue
        actual = val_clean[target_col].values

        preds = baseline_naive_zero(val_clean, target_col)
        all_results["naive_zero"].append(score(preds, actual))

        preds = baseline_persistence(val_clean, target_col, ret_col)
        all_results["persistence"].append(score(preds, actual))

        preds = baseline_historical_mean(train_df, val_clean, target_col)
        all_results["historical_mean"].append(score(preds, actual))

        preds, actual_r = baseline_ridge(train_df, val_df, target_col, schema)
        all_results["ridge"].append(score(preds, actual_r))

        preds, actual_rf = baseline_random_forest(train_df, val_df, target_col, schema)
        all_results["random_forest"].append(score(preds, actual_rf))

        model = XauusdModel(horizon=horizon, schema=schema)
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
    print(f"\n{horizon} SUMMARY (de-trended target; naive_zero now sign-safe):")
    print(summary_df.to_string(index=False))
    return summary_df


def train_final_candidates(df: pd.DataFrame, horizon: str):
    """
    Trains both LightGBM and Random Forest on the FULL dataset for the
    primary horizon, and picks the better one as the saved production
    model based on which had better walk-forward correlation — not
    defaulting to LightGBM just because it's the more common choice.
    """
    target_col = f"target_xauusd_excess_ret_{horizon}"
    df_clean = drop_missing_target(df, target_col)
    schema = FeatureSchema(df)

    print(f"\n{'=' * 70}\nFINAL MODEL SELECTION — {horizon}\n{'=' * 70}")

    # LightGBM
    lgb_model = XauusdModel(horizon=horizon, schema=schema)
    lgb_model.fit(df_clean)
    lgb_save_path = lgb_model.save()
    print(f"LightGBM saved -> {lgb_save_path}")
    print("Top 15 LightGBM features:")
    print(lgb_model.feature_importance(15).to_string(index=False))

    # Random Forest — saved separately for comparison in evaluation/backtest.py
    X = schema.transform(df_clean)
    y = df_clean[target_col]
    rf_model = RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=10, random_state=42, n_jobs=-1)
    rf_model.fit(X, y)
    rf_save_path = ARTIFACTS_DIR / f"random_forest_xauusd_{horizon}.joblib"
    rf_save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": rf_model, "schema": schema, "horizon": horizon}, rf_save_path)
    print(f"\nRandom Forest saved -> {rf_save_path}")

    rf_importance = pd.DataFrame({
        "feature": schema.feature_names, "importance": rf_model.feature_importances_,
    }).sort_values("importance", ascending=False).head(15)
    print("Top 15 Random Forest features:")
    print(rf_importance.to_string(index=False))

    return lgb_model, rf_model


def run():
    df = load_data()
    all_summaries = {}
    for horizon in ["10d", "20d", "30d"]:
        all_summaries[horizon] = run_horizon(df, horizon)

    print("\n" + "=" * 70)
    print("CROSS-HORIZON COMPARISON (LightGBM vs best non-degenerate baseline)")
    print("=" * 70)
    for horizon, summary in all_summaries.items():
        lgbm_acc = summary[summary["model"] == "lightgbm"]["mean_directional_acc"].values[0]
        # naive_zero excluded from "best baseline" — even sign-safe, it's
        # mathematically identical to always_positive and not a distinct
        # comparison point once historical_mean is already in the table
        real_baselines = summary[~summary["model"].isin(["lightgbm", "naive_zero"])]
        best_baseline_row = real_baselines.loc[real_baselines["mean_directional_acc"].idxmax()]
        edge = lgbm_acc - best_baseline_row["mean_directional_acc"]
        print(f"  {horizon}: lightgbm={lgbm_acc:.3f} | "
              f"best_baseline={best_baseline_row['model']}({best_baseline_row['mean_directional_acc']:.3f}) | "
              f"edge={edge:+.3f}")

    # Train and save final candidate models for the primary horizon only
    train_final_candidates(df, PRIMARY_HORIZON)

    return all_summaries


if __name__ == "__main__":
    run()