# import pandas as pd
# import numpy as np
# from pathlib import Path

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
# FEATURES_DIR = PROJECT_ROOT / "data" / "features"

# TREND_WINDOW = 60          # trading days for directional trend
# VOL_SHORT_WINDOW = 20      # short-term volatility window
# VOL_BASELINE_WINDOW = 100  # baseline volatility window for spike detection
# STRESS_RATIO_THRESHOLD = 1.5  # short-vol / baseline-vol above this = "stressed"


# def load_master_features() -> pd.DataFrame:
#     path = PROCESSED_DIR / "master_features.csv"
#     df = pd.read_csv(path, parse_dates=["date"])
#     return df.sort_values("date").reset_index(drop=True)


# def compute_regime_inputs(df: pd.DataFrame) -> pd.DataFrame:
#     df = df.copy()

#     df["real_yield_trend_60d"] = df["real_yield_10y"].diff(TREND_WINDOW)
#     df["fed_funds_trend_60d"] = df["fed_funds_rate"].diff(TREND_WINDOW)
#     df["breakeven_trend_60d"] = df["breakeven_inflation"].diff(TREND_WINDOW)

#     # Volatility spike proxy: is recent gold volatility elevated relative
#     # to its own recent baseline? A ratio > threshold flags market stress
#     # without needing an external VIX feed.
#     short_vol = df["xauusd"].pct_change().rolling(VOL_SHORT_WINDOW).std()
#     baseline_vol = df["xauusd"].pct_change().rolling(VOL_BASELINE_WINDOW).std()
#     df["vol_stress_ratio"] = short_vol / baseline_vol
#     df["is_stressed"] = df["vol_stress_ratio"] > STRESS_RATIO_THRESHOLD

#     return df


# def classify_regime(row: pd.Series) -> str:
#     """
#     Rule-based regime classification, per the four-regime framework:

#     - Recession / deflation shock: stress is elevated AND real yields
#       are falling (policy easing into the stress — the "second stage"
#       of the 2008/2020 pattern from your research)
#     - Geopolitical crisis: stress is elevated but real yields are NOT
#       falling (risk-driven, not yet a policy response)
#     - Inflationary recovery: no stress, but inflation expectations and
#       Fed funds are both rising together
#     - Goldilocks: everything else — stable growth, controlled inflation
#     """
#     if pd.isna(row["vol_stress_ratio"]) or pd.isna(row["real_yield_trend_60d"]):
#         return "insufficient_data"

#     if row["is_stressed"]:
#         if row["real_yield_trend_60d"] < 0:
#             return "recession_deflation_shock"
#         else:
#             return "geopolitical_crisis"

#     if row["breakeven_trend_60d"] > 0.10 and row["fed_funds_trend_60d"] > 0:
#         return "inflationary_recovery"

#     return "goldilocks"


# def run():
#     print("Loading master_features.csv...")
#     df = load_master_features()

#     print("Computing regime inputs (trends, volatility stress ratio)...")
#     df = compute_regime_inputs(df)

#     print("Classifying regimes...")
#     df["regime"] = df.apply(classify_regime, axis=1)

#     # Drop warm-up rows where the 60d/100d windows aren't fully populated yet
#     before = len(df)
#     df = df[df["regime"] != "insufficient_data"].reset_index(drop=True)
#     print(f"Dropped {before - len(df)} warm-up rows lacking full trend/volatility history")

#     FEATURES_DIR.mkdir(parents=True, exist_ok=True)
#     out_path = FEATURES_DIR / "master_features_with_regime.csv"
#     df.to_csv(out_path, index=False)

#     print(f"\nShape: {df.shape}")
#     print(f"Date range: {df['date'].min().date()} -> {df['date'].max().date()}")
#     print("\nRegime distribution:")
#     print(df["regime"].value_counts())
#     print(f"\nSaved -> {out_path}")

#     return df


# if __name__ == "__main__":
#     run()



import pandas as pd
import numpy as np
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FEATURES_DIR = PROJECT_ROOT / "data" / "features"


# ============================================================
# REGIME PARAMETERS
# ============================================================

TREND_WINDOW = 60
VOL_SHORT_WINDOW = 20
VOL_BASELINE_WINDOW = 100
STRESS_RATIO_THRESHOLD = 1.5

RETURN_STRESS_LOOKBACK = 252
RETURN_STRESS_PERCENTILE = 0.90

BREAKEVEN_RISE_THRESHOLD = 0.10
FED_TIGHTENING_THRESHOLD = 0.05
REAL_YIELD_NOT_FALLING_THRESHOLD = -0.05

# Columns that MUST be non-NaN for a row to receive a real regime
# label. Defined once, used by both the row-count check and the
# vectorized classifier — a column added here automatically protects
# every warm-up window, instead of needing to be remembered in two
# separate places (the bug that slipped through last version).
REQUIRED_REGIME_FIELDS = [
    "vol_stress_ratio",
    "real_yield_trend_60d",
    "fed_funds_trend_60d",
    "breakeven_trend_60d",
    "dxy_trend_60d",
    "is_stressed",
    "gold_move_threshold",
]


def load_master_features() -> pd.DataFrame:
    path = PROCESSED_DIR / "master_features.csv"
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values("date").reset_index(drop=True)


def compute_regime_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute backward-looking regime indicators.

    Note: df already contains only actual XAUUSD trading days
    (master_features.csv's own validation guarantees zero weekend
    rows), so no additional weekday filtering is needed here.
    """
    df = df.sort_values("date").reset_index(drop=True)
    market_df = df.copy()

    market_df["real_yield_trend_60d"] = market_df["real_yield_10y"].diff(TREND_WINDOW)
    market_df["fed_funds_trend_60d"] = market_df["fed_funds_rate"].diff(TREND_WINDOW)
    market_df["breakeven_trend_60d"] = market_df["breakeven_inflation"].diff(TREND_WINDOW)
    market_df["dxy_trend_60d"] = market_df["dxy"].diff(TREND_WINDOW)

    market_df["gold_return_1d"] = market_df["xauusd"].pct_change(1)
    market_df["gold_return_5d"] = market_df["xauusd"].pct_change(5)
    market_df["gold_abs_return_5d"] = market_df["gold_return_5d"].abs()

    short_vol = market_df["gold_return_1d"].rolling(VOL_SHORT_WINDOW).std()
    baseline_vol = market_df["gold_return_1d"].rolling(VOL_BASELINE_WINDOW).std()
    market_df["vol_stress_ratio"] = short_vol / baseline_vol

    # Adaptive threshold: is this move unusually large relative to
    # gold's own historical distribution, not a fixed constant?
    # min_periods=RETURN_STRESS_LOOKBACK means this is genuinely NaN
    # (not a misleadingly early estimate) until a full year of history
    # exists — that NaN is what correctly triggers insufficient_data.
    market_df["gold_move_threshold"] = (
        market_df["gold_abs_return_5d"]
        .rolling(RETURN_STRESS_LOOKBACK, min_periods=RETURN_STRESS_LOOKBACK)
        .quantile(RETURN_STRESS_PERCENTILE)
    )

    # NaN-safe comparison: pandas' >= against NaN silently returns False,
    # which would let "is_large_gold_move" default to False during warm-up
    # instead of propagating the missing-data signal. Compute it only
    # where the threshold actually exists, and leave it NaN otherwise so
    # downstream logic can detect the warm-up window explicitly.
    has_threshold = market_df["gold_move_threshold"].notna()
    market_df["is_large_gold_move"] = np.where(
        has_threshold,
        market_df["gold_abs_return_5d"] >= market_df["gold_move_threshold"],
        np.nan,
    )

    # Stress requires BOTH elevated relative volatility AND an
    # unusually large recent move — more robust than either alone.
    # Also NaN-safe for the same reason as above.
    has_vol_ratio = market_df["vol_stress_ratio"].notna()
    market_df["is_stressed"] = np.where(
        has_threshold & has_vol_ratio,
        (market_df["vol_stress_ratio"] > STRESS_RATIO_THRESHOLD) & (market_df["is_large_gold_move"] == True),
        np.nan,
    )

    regime_columns = [
        "date", "real_yield_trend_60d", "fed_funds_trend_60d", "breakeven_trend_60d",
        "dxy_trend_60d", "gold_return_1d", "gold_return_5d", "gold_abs_return_5d",
        "vol_stress_ratio", "gold_move_threshold", "is_large_gold_move", "is_stressed",
    ]
    regime_df = market_df[regime_columns].copy()

    df = df.merge(regime_df, on="date", how="left")

    # Carry latest known regime INPUTS across any residual gaps — never
    # backfill. Note: this ffill is for the numeric trend/vol columns;
    # the classification itself still requires a genuine (non-ffilled)
    # gold_move_threshold via REQUIRED_REGIME_FIELDS below, so ffill
    # here cannot mask a real warm-up gap in the final regime label.
    fill_columns = [c for c in regime_columns if c != "date"]
    df[fill_columns] = df[fill_columns].ffill()

    return df


def classify_regime_vectorized(df: pd.DataFrame) -> pd.Series:
    """
    Vectorized regime classifier — replaces row-by-row df.apply() for
    speed, and centralizes the warm-up guard so every required field
    is checked in exactly one place (REQUIRED_REGIME_FIELDS), removing
    the class of bug where a field used in scoring gets forgotten in
    the required-fields list.

    normal            No strong stress or inflation/tightening signal.
    inflationary       Inflation rising, Fed tightening, real yields
                        not falling materially.
    easing_risk_off     Market stress with falling real yields —
                        stress + policy easing pressure.
    crisis_risk_off     Market stress without falling real yields —
                        high stress, cause not specified.
    """
    has_data = df[REQUIRED_REGIME_FIELDS].notna().all(axis=1)

    is_stressed = df["is_stressed"] == True
    real_yield_falling = df["real_yield_trend_60d"] < 0

    inflation_rising = df["breakeven_trend_60d"] > BREAKEVEN_RISE_THRESHOLD
    fed_tightening = df["fed_funds_trend_60d"] > FED_TIGHTENING_THRESHOLD
    real_yield_not_falling = df["real_yield_trend_60d"] > REAL_YIELD_NOT_FALLING_THRESHOLD
    is_inflationary = inflation_rising & fed_tightening & real_yield_not_falling

    conditions = [
        ~has_data,
        is_stressed & real_yield_falling,
        is_stressed & ~real_yield_falling,
        is_inflationary,
    ]
    choices = [
        "insufficient_data",
        "easing_risk_off",
        "crisis_risk_off",
        "inflationary",
    ]

    return pd.Series(np.select(conditions, choices, default="normal"), index=df.index)


def print_regime_diagnostics(df: pd.DataFrame):
    print("\n" + "=" * 70)
    print("REGIME DIAGNOSTICS")
    print("=" * 70)

    print("\nRegime distribution:")
    counts = df["regime"].value_counts()
    percentages = df["regime"].value_counts(normalize=True).mul(100).round(2)
    print(pd.DataFrame({"days": counts, "percentage": percentages}))

    print("\nStress statistics:")
    print(df["is_stressed"].value_counts(dropna=False))

    # Regime persistence — average consecutive run length per regime.
    # Very short average runs (flickering day-to-day) would suggest the
    # thresholds are too twitchy to be a usable model feature.
    print("\nAverage regime run length (trading days):")
    run_id = (df["regime"] != df["regime"].shift()).cumsum()
    run_lengths = df.groupby(run_id)["regime"].agg(["first", "size"])
    print(run_lengths.groupby("first")["size"].mean().round(1))

    historical_windows = {
        "COVID_2020": ("2020-02-15", "2020-05-01"),
        "INFLATION_2022": ("2022-01-01", "2022-12-31"),
        "RECENT_2025_2026": ("2025-01-01", "2026-09-08"),
    }

    for name, (start, end) in historical_windows.items():
        window = df[(df["date"] >= start) & (df["date"] <= end)]
        print(f"\n{name}:")
        if window.empty:
            print("  No data available.")
            continue
        print(window["regime"].value_counts())
        print(f"  Maximum stress ratio: {window['vol_stress_ratio'].max():.3f}")


def run():
    print("Loading master_features.csv...")
    df = load_master_features()

    print("Computing leakage-safe regime inputs...")
    df = compute_regime_inputs(df)

    print("Classifying regimes (vectorized)...")
    df["regime"] = classify_regime_vectorized(df)

    before = len(df)
    df = df[df["regime"] != "insufficient_data"].reset_index(drop=True)
    print(f"Dropped {before - len(df)} warm-up rows lacking regime history.")

    # --- Validation ---
    if df.empty:
        raise ValueError("master_features_with_regime became empty after regime classification.")
    if df["date"].duplicated().any():
        raise ValueError("Duplicate dates detected in master_features_with_regime.")
    weekend_count = df["date"].dt.dayofweek.isin([5, 6]).sum()
    if weekend_count > 0:
        raise ValueError(f"{weekend_count} weekend rows detected in master_features_with_regime.")
    if df["gold_move_threshold"].isna().any():
        raise ValueError("gold_move_threshold contains NaN after warm-up filtering — guard failed.")

    FEATURES_DIR.mkdir(parents=True, exist_ok=True)
    out_path = FEATURES_DIR / "master_features_with_regime.csv"
    df.to_csv(out_path, index=False)

    print(f"\nShape: {df.shape}")
    print(f"Date range: {df['date'].min().date()} -> {df['date'].max().date()}")
    print_regime_diagnostics(df)
    print(f"\nSaved -> {out_path}")

    return df


if __name__ == "__main__":
    run()