import lightgbm as lgb
import pandas as pd
import numpy as np
import joblib
from pathlib import Path

from models.xauusd_model import FeatureSchema, drop_missing_target

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = PROJECT_ROOT / "models" / "artifacts"

VALID_HORIZONS = ("10d", "20d", "30d")


class UsdinrModel:
    def __init__(self, horizon: str = "20d", schema: FeatureSchema = None):
        if horizon not in VALID_HORIZONS:
            raise ValueError(f"Unsupported horizon: {horizon}. Must be one of {VALID_HORIZONS}")
        self.horizon = horizon
        self.target_col = f"target_usdinr_excess_ret_{horizon}"
        self.schema = schema
        self.model = None

    def _params(self) -> dict:
        # Same conservative starting params as XauusdModel — USDINR is a
        # different-sized dataset in the sense that it shares the same
        # ~2,200 rows, so overfitting risk is identical.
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
        path = path or ARTIFACTS_DIR / f"usdinr_model_{self.horizon}.joblib"
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": self.model, "schema": self.schema, "horizon": self.horizon}, path)
        return path

    @classmethod
    def load(cls, path: Path):
        data = joblib.load(path)
        instance = cls(horizon=data["horizon"], schema=data["schema"])
        instance.model = data["model"]
        return instance