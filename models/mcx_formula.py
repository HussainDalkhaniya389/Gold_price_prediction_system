import pandas as pd
import numpy as np
from pathlib import Path
import joblib

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ARTIFACTS_DIR = PROJECT_ROOT / "models" / "artifacts"

TROY_OUNCE_GRAMS = 31.1034768
GRAMS_PER_MCX_UNIT = 10  # MCX gold quoted per 10g

DUTY_CHANGE_DATE = pd.Timestamp("2026-05-13")
DUTY_BEFORE = 0.06
DUTY_AFTER = 0.15

BASIS_SMOOTHING_WINDOW = 20  # trading days — smooths day-to-day noise in the
                              # local premium/basis without erasing real drift


def get_import_duty(date: pd.Timestamp) -> float:
    """
    India's effective gold import duty. Confirmed historical change:
    ~6% -> ~15% effective May 13, 2026. Using a flat rate outside this
    known window would misrepresent the actual cost structure that
    produced the historical MCX prices we calibrate against.
    """
    return DUTY_AFTER if date >= DUTY_CHANGE_DATE else DUTY_BEFORE


def theoretical_mcx_price(xauusd: float, usdinr: float, duty: float) -> float:
    """
    Pure currency-conversion + duty math — no calibration, no ML.
    This is the formula from the original research:
    MCX ≈ (XAUUSD × USDINR × 10 / 31.1034768) × (1 + duty)
    """
    return (xauusd * usdinr * GRAMS_PER_MCX_UNIT / TROY_OUNCE_GRAMS) * (1 + duty)


class MCXFormulaEngine:
    """
    Combines the deterministic conversion formula with a calibrated,
    time-varying local premium/basis learned from real historical MCX
    prices. The basis is NOT a single constant — it's a smoothed
    residual series, since the true gap between theoretical and actual
    MCX price drifts over time (local demand, liquidity, futures roll).
    """

    def __init__(self):
        self.basis_series = None  # DataFrame: date, basis_pct (smoothed)
        self.calibration_stats = None

    def fit(self, mcx_actual_df: pd.DataFrame, xauusd_df: pd.DataFrame, usdinr_df: pd.DataFrame):
        """
        mcx_actual_df: columns [date, mcx_gold_10g] — real MCX closes
        xauusd_df, usdinr_df: columns [date, value] — real market prices
        on the SAME dates as mcx_actual_df (actuals only — this is
        calibration against ground truth, not a forecast).
        """
        df = mcx_actual_df.merge(xauusd_df.rename(columns={"value": "xauusd"}), on="date", how="inner")
        df = df.merge(usdinr_df.rename(columns={"value": "usdinr"}), on="date", how="inner")
        df = df.dropna(subset=["mcx_gold_10g", "xauusd", "usdinr"]).sort_values("date").reset_index(drop=True)

        if df.empty:
            raise ValueError("No overlapping dates between MCX actuals and XAUUSD/USDINR data to calibrate against.")

        df["duty"] = df["date"].apply(get_import_duty)
        df["theoretical"] = theoretical_mcx_price(df["xauusd"], df["usdinr"], df["duty"])

        # Basis as a percentage gap, not an absolute rupee amount — this
        # generalizes across gold price levels (a ₹1000 gap means very
        # different things at ₹80,000 gold vs ₹1,55,000 gold)
        df["basis_pct"] = (df["mcx_gold_10g"] - df["theoretical"]) / df["theoretical"]
        df["basis_pct_smoothed"] = df["basis_pct"].rolling(BASIS_SMOOTHING_WINDOW, min_periods=1).mean()

        self.basis_series = df[["date", "basis_pct", "basis_pct_smoothed", "theoretical", "mcx_gold_10g"]].copy()

        residual_after_basis = df["mcx_gold_10g"] - df["theoretical"] * (1 + df["basis_pct_smoothed"])
        self.calibration_stats = {
            "n_days": len(df),
            "date_range": (df["date"].min(), df["date"].max()),
            "raw_formula_mae": (df["mcx_gold_10g"] - df["theoretical"]).abs().mean(),
            "raw_formula_mape": ((df["mcx_gold_10g"] - df["theoretical"]).abs() / df["mcx_gold_10g"]).mean() * 100,
            "calibrated_mae": residual_after_basis.abs().mean(),
            "calibrated_mape": (residual_after_basis.abs() / df["mcx_gold_10g"]).mean() * 100,
            "mean_basis_pct": df["basis_pct"].mean() * 100,
            "latest_basis_pct": df["basis_pct_smoothed"].iloc[-1] * 100,
        }
        return self

    def get_latest_basis(self, as_of_date: pd.Timestamp = None) -> float:
        """
        Returns the most recently known smoothed basis, as of a given
        date (or the latest available if unspecified) — never looks
        forward past as_of_date, so this is safe to use when forecasting.
        """
        if self.basis_series is None:
            raise RuntimeError("Engine not fit yet — call fit() first.")
        available = self.basis_series[self.basis_series["date"] <= as_of_date] if as_of_date is not None else self.basis_series
        if available.empty:
            raise ValueError(f"No calibration data available on or before {as_of_date}")
        return available["basis_pct_smoothed"].iloc[-1]

    def predict(self, xauusd_pred: float, usdinr_pred: float, target_date: pd.Timestamp, as_of_date: pd.Timestamp = None) -> dict:
        """
    Produces a predicted MCX price for target_date, using only
    information genuinely available AT forecast time (as_of_date).

    Leakage-safety note: duty is looked up at as_of_date, NOT
    target_date. A forecast made before a duty change must not know
    that change is coming — using target_date's duty would leak future
    policy information into a "past" prediction. This is the
    conservative choice absent an announcement-date dataset; if a duty
    change is publicly announced before taking effect, a forecast made
    after the announcement could legitimately use the future rate —
    but without that data, as_of_date is the safe default.
        """
        forecast_date = as_of_date if as_of_date is not None else target_date

        duty = get_import_duty(forecast_date)
        theoretical = theoretical_mcx_price(xauusd_pred, usdinr_pred, duty)
        basis = self.get_latest_basis(forecast_date)
        predicted_price = theoretical * (1 + basis)

        return {
            "theoretical_price": theoretical,
            "basis_pct_applied": basis * 100,
            "predicted_mcx_price": predicted_price,
            "duty_applied": duty,
        }

    def save(self, path: Path = None):
        path = path or ARTIFACTS_DIR / "mcx_formula_engine.joblib"
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"basis_series": self.basis_series, "calibration_stats": self.calibration_stats}, path)
        return path

    @classmethod
    def load(cls, path: Path):
        data = joblib.load(path)
        instance = cls()
        instance.basis_series = data["basis_series"]
        instance.calibration_stats = data["calibration_stats"]
        return instance


def run():
    print("Loading MCX actuals and market data for calibration...")
    mcx_df = pd.read_csv(PROCESSED_DIR / "mcx_gold_clean.csv", parse_dates=["date"])[["date", "mcx_gold_10g"]]
    xauusd_df = pd.read_csv(PROCESSED_DIR / "xauusd_detrend_baselines.csv", parse_dates=["date"])
    xauusd_df = xauusd_df[["date", "xauusd_price_30d"]].rename(columns={"xauusd_price_30d": "value"})
    usdinr_df = pd.read_csv(PROCESSED_DIR / "usdinr_detrend_baselines.csv", parse_dates=["date"])
    usdinr_df = usdinr_df[["date", "usdinr_price_30d"]].rename(columns={"usdinr_price_30d": "value"})

    engine = MCXFormulaEngine()
    engine.fit(mcx_df, xauusd_df, usdinr_df)

    print(f"\nCalibration complete — {engine.calibration_stats['n_days']} days, "
          f"{engine.calibration_stats['date_range'][0].date()} -> {engine.calibration_stats['date_range'][1].date()}")
    print(f"\nRaw formula (no basis adjustment):")
    print(f"  MAE:  ₹{engine.calibration_stats['raw_formula_mae']:.0f}/10g")
    print(f"  MAPE: {engine.calibration_stats['raw_formula_mape']:.2f}%")
    print(f"\nCalibrated (with smoothed basis):")
    print(f"  MAE:  ₹{engine.calibration_stats['calibrated_mae']:.0f}/10g")
    print(f"  MAPE: {engine.calibration_stats['calibrated_mape']:.2f}%")
    print(f"\nMean basis over full period: {engine.calibration_stats['mean_basis_pct']:+.2f}%")
    print(f"Latest basis (most recent): {engine.calibration_stats['latest_basis_pct']:+.2f}%")

    save_path = engine.save()
    print(f"\nSaved -> {save_path}")

    engine.basis_series.to_csv(PROCESSED_DIR / "mcx_basis_calibration.csv", index=False)
    print(f"Saved basis series -> {PROCESSED_DIR / 'mcx_basis_calibration.csv'}")

    return engine


if __name__ == "__main__":
    run()