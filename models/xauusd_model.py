# import lightgbm as lgb
# import pandas as pd
# import numpy as np
# import joblib
# from pathlib import Path

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# ARTIFACTS_DIR = PROJECT_ROOT / "models" / "artifacts"

# EXCLUDE_COLS = {
#     "date", "xauusd", "dxy", "usdinr", "oil_wti",
#     "target_xauusd_ret_1d", "target_xauusd_ret_5d", "target_xauusd_ret_20d",
#     "target_usdinr_ret_1d", "target_usdinr_ret_5d", "target_usdinr_ret_20d",
# }
# CATEGORICAL_COLS = ["regime"]


# class FeatureSchema:
#     """
#     Freezes the feature column universe ONCE, from the full dataset,
#     before any split happens. Every fold and every future inference
#     call encodes against this exact frozen schema — no per-split
#     get_dummies(), no after-the-fact column patching. This removes
#     the entire class of "column present in train but not val" bugs.
#     """

#     def __init__(self, full_df: pd.DataFrame):
#         raw_cols = [c for c in full_df.columns if c not in EXCLUDE_COLS]
#         prepared = pd.get_dummies(full_df[raw_cols], columns=CATEGORICAL_COLS, prefix="regime")
#         self.feature_names = list(prepared.columns)

#     def transform(self, df: pd.DataFrame) -> pd.DataFrame:
#         raw_cols = [c for c in df.columns if c not in EXCLUDE_COLS]
#         prepared = pd.get_dummies(df[raw_cols], columns=CATEGORICAL_COLS, prefix="regime")
#         # Reindex to the frozen schema exactly: any column missing in
#         # this slice (e.g. a regime category absent from this fold)
#         # becomes 0; any unexpected column is silently dropped.
#         return prepared.reindex(columns=self.feature_names, fill_value=0)


# def drop_missing_target(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
#     """Rows with NaN target (recent dates whose forward window hasn't
#     occurred yet) must never be used for fitting or evaluation."""
#     before = len(df)
#     out = df.dropna(subset=[target_col]).reset_index(drop=True)
#     dropped = before - len(out)
#     if dropped:
#         print(f"  Dropped {dropped} rows with missing target ({target_col})")
#     return out


# class XauusdModel:
#     def __init__(self, horizon: str = "1d", schema: FeatureSchema = None):
#         if horizon not in ("1d", "5d", "20d"):
#             raise ValueError(f"Unsupported horizon: {horizon}")
#         self.horizon = horizon
#         self.target_col = f"target_xauusd_ret_{horizon}"
#         self.schema = schema
#         self.model = None

#     def _params(self) -> dict:
#         return {
#             "objective": "regression", "metric": "mae",
#             "num_leaves": 15, "max_depth": 4, "learning_rate": 0.03,
#             "n_estimators": 300, "min_child_samples": 20,
#             "subsample": 0.8, "colsample_bytree": 0.8,
#             "reg_alpha": 0.1, "reg_lambda": 0.1,
#             "random_state": 42, "verbosity": -1,
#         }

#     def fit(self, train_df: pd.DataFrame, val_df: pd.DataFrame = None):
#         train_df = drop_missing_target(train_df, self.target_col)
#         X_train = self.schema.transform(train_df)
#         y_train = train_df[self.target_col]

#         eval_set, callbacks = None, []
#         if val_df is not None:
#             val_df = drop_missing_target(val_df, self.target_col)
#             X_val = self.schema.transform(val_df)
#             y_val = val_df[self.target_col]
#             eval_set = [(X_val, y_val)]
#             callbacks = [lgb.early_stopping(stopping_rounds=30, verbose=False)]

#         self.model = lgb.LGBMRegressor(**self._params())
#         self.model.fit(X_train, y_train, eval_set=eval_set, callbacks=callbacks)
#         return self

#     def predict(self, df: pd.DataFrame) -> np.ndarray:
#         if self.model is None:
#             raise RuntimeError("Model not trained yet.")
#         return self.model.predict(self.schema.transform(df))

#     def feature_importance(self, top_n: int = 20) -> pd.DataFrame:
#         importance = pd.DataFrame({
#             "feature": self.schema.feature_names,
#             "importance": self.model.feature_importances_,
#         }).sort_values("importance", ascending=False)
#         return importance.head(top_n)

#     def save(self, path: Path = None):
#         path = path or ARTIFACTS_DIR / f"xauusd_model_{self.horizon}.joblib"
#         path.parent.mkdir(parents=True, exist_ok=True)
#         joblib.dump({"model": self.model, "schema": self.schema, "horizon": self.horizon}, path)
#         return path

#     @classmethod
#     def load(cls, path: Path):
#         data = joblib.load(path)
#         instance = cls(horizon=data["horizon"], schema=data["schema"])
#         instance.model = data["model"]
#         return instance


import lightgbm as lgb
import pandas as pd
import numpy as np
import joblib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = PROJECT_ROOT / "models" / "artifacts"

VALID_HORIZONS = ("10d", "20d", "30d")

EXCLUDE_COLS = {
    "date", "xauusd", "dxy", "usdinr", "oil_wti",
    "target_xauusd_excess_ret_10d", "target_xauusd_excess_ret_20d", "target_xauusd_excess_ret_30d",
    "target_usdinr_excess_ret_10d", "target_usdinr_excess_ret_20d", "target_usdinr_excess_ret_30d",
}
CATEGORICAL_COLS = ["regime"]


class FeatureSchema:
    """
    Freezes the feature column universe ONCE, from the full dataset,
    before any split happens. Every fold and every future inference
    call encodes against this exact frozen schema — no per-split
    get_dummies(), no after-the-fact column patching.
    """

    def __init__(self, full_df: pd.DataFrame):
        raw_cols = [c for c in full_df.columns if c not in EXCLUDE_COLS]
        prepared = pd.get_dummies(full_df[raw_cols], columns=CATEGORICAL_COLS, prefix="regime")
        self.feature_names = list(prepared.columns)

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        raw_cols = [c for c in df.columns if c not in EXCLUDE_COLS]
        prepared = pd.get_dummies(df[raw_cols], columns=CATEGORICAL_COLS, prefix="regime")
        return prepared.reindex(columns=self.feature_names, fill_value=0)


def drop_missing_target(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    """Rows with NaN target (recent dates whose forward window hasn't
    occurred yet) must never be used for fitting or evaluation."""
    before = len(df)
    out = df.dropna(subset=[target_col]).reset_index(drop=True)
    dropped = before - len(out)
    if dropped:
        print(f"  Dropped {dropped} rows with missing target ({target_col})")
    return out


class XauusdModel:
    def __init__(self, horizon: str = "20d", schema: FeatureSchema = None):
        if horizon not in VALID_HORIZONS:
            raise ValueError(f"Unsupported horizon: {horizon}. Must be one of {VALID_HORIZONS}")
        self.horizon = horizon
        self.target_col = f"target_xauusd_excess_ret_{horizon}"
        self.schema = schema
        self.model = None

    def _params(self) -> dict:
        return {
            "objective": "regression", "metric": "mae",
            "num_leaves": 15, "max_depth": 4, "learning_rate": 0.03,
            "n_estimators": 300, "min_child_samples": 20,
            "subsample": 0.8, "colsample_bytree": 0.8,
            "reg_alpha": 0.1, "reg_lambda": 0.1,
            "random_state": 42, "verbosity": -1,
        }

    def fit(self, train_df: pd.DataFrame, val_df: pd.DataFrame = None):
        train_df = drop_missing_target(train_df, self.target_col)
        X_train = self.schema.transform(train_df)
        y_train = train_df[self.target_col]

        eval_set, callbacks = None, []
        if val_df is not None:
            val_df = drop_missing_target(val_df, self.target_col)
            X_val = self.schema.transform(val_df)
            y_val = val_df[self.target_col]
            eval_set = [(X_val, y_val)]
            callbacks = [lgb.early_stopping(stopping_rounds=30, verbose=False)]

        self.model = lgb.LGBMRegressor(**self._params())
        self.model.fit(X_train, y_train, eval_set=eval_set, callbacks=callbacks)
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("Model not trained yet.")
        return self.model.predict(self.schema.transform(df))

    def feature_importance(self, top_n: int = 20) -> pd.DataFrame:
        importance = pd.DataFrame({
            "feature": self.schema.feature_names,
            "importance": self.model.feature_importances_,
        }).sort_values("importance", ascending=False)
        return importance.head(top_n)

    def save(self, path: Path = None):
        path = path or ARTIFACTS_DIR / f"xauusd_model_{self.horizon}.joblib"
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": self.model, "schema": self.schema, "horizon": self.horizon}, path)
        return path

    @classmethod
    def load(cls, path: Path):
        data = joblib.load(path)
        instance = cls(horizon=data["horizon"], schema=data["schema"])
        instance.model = data["model"]
        return instance