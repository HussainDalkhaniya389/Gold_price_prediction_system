# # # import pandas as pd
# # # from pathlib import Path

# # # PROJECT_ROOT = Path(__file__).resolve().parent.parent  # features/ -> repo root
# # # RAW_DIR = PROJECT_ROOT / "data" / "raw"
# # # PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


# # # def load_market_series(name: str, ticker_col: str) -> pd.DataFrame:
# # #     path = RAW_DIR / "market" / name / f"{name}_latest.csv"
# # #     df = pd.read_csv(path, parse_dates=["date"])
# # #     df["value"] = pd.to_numeric(df["value"], errors="coerce")
# # #     return df[["date", "value"]].rename(columns={"value": ticker_col})


# # # def load_macro_series(name: str, col_name: str) -> pd.DataFrame:
# # #     path = RAW_DIR / "macro" / name / f"{name}_latest.csv"
# # #     df = pd.read_csv(path, parse_dates=["date"])
# # #     df["value"] = pd.to_numeric(df["value"], errors="coerce")
# # #     return df[["date", "value"]].rename(columns={"value": col_name})


# # # def load_cot_series() -> pd.DataFrame:
# # #     path = RAW_DIR / "fundamental" / "cot" / "cot_gold_history.csv"
# # #     df = pd.read_csv(path)
# # #     df["date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"]).dt.normalize()
# # #     cols = ["date", "open_interest_all", "noncomm_net_long",
# # #             "pct_of_oi_noncomm_long_all", "pct_of_oi_noncomm_short_all"]
# # #     df = df[cols].rename(columns={
# # #         "open_interest_all": "cot_open_interest",
# # #         "pct_of_oi_noncomm_long_all": "cot_pct_noncomm_long",
# # #         "pct_of_oi_noncomm_short_all": "cot_pct_noncomm_short",
# # #     })
# # #     return df.sort_values("date")


# # # def load_mcx_series() -> pd.DataFrame:
# # #     """
# # #     Loads MCX gold futures data, preferring the new consolidated
# # #     history file. Falls back to combining any older dated snapshot
# # #     files (mcx_gold_<date>.csv) if the history file doesn't exist yet —
# # #     this covers the transition period before the updated
# # #     fetch_market_data.py has run and created mcx_gold_history.csv.
# # #     """
# # #     mcx_dir = RAW_DIR / "market" / "mcx"
# # #     history_path = mcx_dir / "mcx_gold_history.csv"

# # #     if history_path.exists():
# # #         df = pd.read_csv(history_path)
# # #     else:
# # #         dated_files = sorted(mcx_dir.glob("mcx_gold_*.csv"))
# # #         dated_files = [f for f in dated_files if f.name != "mcx_gold_history.csv"]
# # #         if not dated_files:
# # #             print("[mcx] WARNING: no MCX gold data found at all — skipping MCX features")
# # #             return pd.DataFrame(columns=["date", "mcx_gold_10g", "mcx_active_contract", "mcx_volume"])
# # #         print(f"[mcx] history file not found yet — combining {len(dated_files)} dated snapshot(s)")
# # #         df = pd.concat([pd.read_csv(f) for f in dated_files], ignore_index=True)

# # #     df["date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
# # #     df["Volume"] = pd.to_numeric(df["Volume"], errors="coerce")

# # #     idx = df.groupby("date")["Volume"].idxmax()
# # #     representative = df.loc[idx, ["date", "Close", "ExpiryDate", "Volume"]].copy()
# # #     representative = representative.rename(columns={
# # #         "Close": "mcx_gold_10g",
# # #         "ExpiryDate": "mcx_active_contract",
# # #         "Volume": "mcx_volume",
# # #     })
# # #     return representative.sort_values("date")


# # # def build_master_dataset() -> pd.DataFrame:
# # #     print("Loading all sources...")

# # #     market_frames = [
# # #         load_market_series("xauusd", "xauusd"),
# # #         load_market_series("dxy", "dxy"),
# # #         load_market_series("usdinr", "usdinr"),
# # #         load_market_series("oil_wti", "oil_wti"),
# # #     ]
# # #     macro_frames = [
# # #         load_macro_series("real_yield_10y", "real_yield_10y"),
# # #         load_macro_series("nominal_yield_10y", "nominal_yield_10y"),
# # #         load_macro_series("fed_funds_rate", "fed_funds_rate"),
# # #     ]
# # #     cot_df = load_cot_series()
# # #     mcx_df = load_mcx_series()

# # #     all_dates = pd.concat([f["date"] for f in market_frames + macro_frames]
# # #                            + [cot_df["date"], mcx_df["date"]])
# # #     full_range = pd.date_range(all_dates.min(), all_dates.max(), freq="D")
# # #     master = pd.DataFrame({"date": full_range})

# # #     for df in market_frames + macro_frames + [cot_df, mcx_df]:
# # #         master = master.merge(df, on="date", how="left")

# # #     ffill_cols = [c for c in master.columns if c != "date"]
# # #     master[ffill_cols] = master[ffill_cols].ffill()

# # #     master["breakeven_inflation"] = master["nominal_yield_10y"] - master["real_yield_10y"]

# # #     print(f"Master dataset shape: {master.shape}")
# # #     print(f"Date range: {master['date'].min().date()} -> {master['date'].max().date()}")

# # #     return master


# # # def run():
# # #     master = build_master_dataset()
# # #     PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
# # #     out_path = PROCESSED_DIR / "master_daily.csv"
# # #     master.to_csv(out_path, index=False)
# # #     print(f"Saved -> {out_path}")


# # # if __name__ == "__main__":
# # #     run()


# # import pandas as pd
# # import numpy as np
# # from pathlib import Path

# # PROJECT_ROOT = Path(__file__).resolve().parent.parent
# # RAW_DIR = PROJECT_ROOT / "data" / "raw"
# # PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# # CORE_START_DATE = "2016-09-08"  # first date all Tier-1 market series exist
# # COT_PUBLICATION_LAG_DAYS = 3    # Tuesday report date -> Friday publication


# # # =================================================================
# # # LOADERS
# # # =================================================================

# # def load_market_series(name: str, ticker_col: str) -> pd.DataFrame:
# #     path = RAW_DIR / "market" / name / f"{name}_latest.csv"
# #     df = pd.read_csv(path, parse_dates=["date"])
# #     df["value"] = pd.to_numeric(df["value"], errors="coerce")
# #     return df[["date", "value"]].rename(columns={"value": ticker_col})


# # def load_macro_series(name: str, col_name: str) -> pd.DataFrame:
# #     path = RAW_DIR / "macro" / name / f"{name}_latest.csv"
# #     df = pd.read_csv(path, parse_dates=["date"])
# #     df["value"] = pd.to_numeric(df["value"], errors="coerce")
# #     return df[["date", "value"]].rename(columns={"value": col_name})


# # def load_cot_series() -> pd.DataFrame:
# #     """
# #     Loads COT with a leakage-safe availability date.
# #     report_date_as_yyyy_mm_dd is the AS-OF date (Tuesday); the report
# #     isn't actually published until ~3 days later (Friday). We shift
# #     the feature's effective date to publication, so a model trained
# #     "as of Tuesday" never sees Tuesday's COT report — only the
# #     previous week's, which is genuinely the last thing known.
# #     """
# #     path = RAW_DIR / "fundamental" / "cot" / "cot_gold_history.csv"
# #     df = pd.read_csv(path)
# #     df["report_date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"]).dt.normalize()
# #     df["date"] = df["report_date"] + pd.Timedelta(days=COT_PUBLICATION_LAG_DAYS)

# #     cols = ["date", "open_interest_all", "noncomm_net_long",
# #             "pct_of_oi_noncomm_long_all", "pct_of_oi_noncomm_short_all"]
# #     df = df[cols].rename(columns={
# #         "open_interest_all": "cot_open_interest",
# #         "pct_of_oi_noncomm_long_all": "cot_pct_noncomm_long",
# #         "pct_of_oi_noncomm_short_all": "cot_pct_noncomm_short",
# #     })
# #     return df.sort_values("date")


# # def load_mcx_series() -> pd.DataFrame:
# #     """
# #     Loads MCX gold futures, one representative (highest-volume)
# #     contract per actual trading day. Deliberately NOT reindexed onto
# #     a daily calendar or forward-filled here — that happens differently
# #     depending on which output (master_daily vs master_features) uses it.
# #     """
# #     mcx_dir = RAW_DIR / "market" / "mcx"
# #     history_path = mcx_dir / "mcx_gold_history.csv"

# #     if history_path.exists():
# #         df = pd.read_csv(history_path)
# #     else:
# #         dated_files = [f for f in sorted(mcx_dir.glob("mcx_gold_*.csv"))
# #                         if f.name != "mcx_gold_history.csv"]
# #         if not dated_files:
# #             return pd.DataFrame(columns=["date", "mcx_gold_10g", "mcx_active_contract", "mcx_volume"])
# #         df = pd.concat([pd.read_csv(f) for f in dated_files], ignore_index=True)

# #     df["date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
# #     df["Volume"] = pd.to_numeric(df["Volume"], errors="coerce")

# #     idx = df.groupby("date")["Volume"].idxmax()
# #     rep = df.loc[idx, ["date", "Close", "ExpiryDate", "Volume"]].copy()
# #     rep = rep.rename(columns={"Close": "mcx_gold_10g", "ExpiryDate": "mcx_active_contract", "Volume": "mcx_volume"})
# #     return rep.sort_values("date")


# # # =================================================================
# # # STAGE 1 — master_daily.csv (full-history reference, unchanged purpose)
# # # =================================================================

# # def build_master_daily(market_frames, macro_frames, cot_df, mcx_df) -> pd.DataFrame:
# #     all_dates = pd.concat([f["date"] for f in market_frames + macro_frames] + [cot_df["date"], mcx_df["date"]])
# #     full_range = pd.date_range(all_dates.min(), all_dates.max(), freq="D")
# #     master = pd.DataFrame({"date": full_range})

# #     for df in market_frames + macro_frames + [cot_df, mcx_df]:
# #         master = master.merge(df, on="date", how="left")

# #     # Market + macro + COT are legitimately fillable (last known value
# #     # genuinely persists until the next update). MCX is NOT — a gap
# #     # means "no trading happened," not "price stayed the same."
# #     ffill_cols = [c for c in master.columns
# #                   if c not in ("date", "mcx_gold_10g", "mcx_active_contract", "mcx_volume")]
# #     master[ffill_cols] = master[ffill_cols].ffill()

# #     master["breakeven_inflation"] = master["nominal_yield_10y"] - master["real_yield_10y"]
# #     return master


# # # =================================================================
# # # STAGE 2 — master_features.csv (model-ready, leakage-safe)
# # # =================================================================

# # def add_return_features(df: pd.DataFrame, col: str, horizons=(1, 5, 20)) -> pd.DataFrame:
# #     for h in horizons:
# #         df[f"{col}_ret_{h}d"] = df[col].pct_change(h)
# #     return df


# # def add_lag_features(df: pd.DataFrame, col: str, lags=(1, 2, 3, 5)) -> pd.DataFrame:
# #     for lag in lags:
# #         df[f"{col}_lag_{lag}"] = df[col].shift(lag)
# #     return df


# # def add_rolling_features(df: pd.DataFrame, col: str, windows=(5, 10, 20, 50)) -> pd.DataFrame:
# #     for w in windows:
# #         df[f"{col}_roll_mean_{w}"] = df[col].rolling(w).mean()
# #         df[f"{col}_roll_std_{w}"] = df[col].rolling(w).std()
# #     return df


# # def build_master_features(market_frames, macro_frames, cot_df) -> pd.DataFrame:
# #     all_dates = pd.concat([f["date"] for f in market_frames + macro_frames])
# #     full_range = pd.date_range(all_dates.min(), all_dates.max(), freq="D")
# #     df = pd.DataFrame({"date": full_range})

# #     for f in market_frames + macro_frames:
# #         df = df.merge(f, on="date", how="left")

# #     # Market + macro: legitimate to ffill (weekend = last real close persists)
# #     market_macro_cols = [c for f in market_frames + macro_frames for c in f.columns if c != "date"]
# #     df[market_macro_cols] = df[market_macro_cols].ffill()

# #     # COT: merge on its publication-shifted date, ffill only from first
# #     # available publication — never backfill before COT data existed
# #     df = df.merge(cot_df, on="date", how="left")
# #     cot_cols = [c for c in cot_df.columns if c != "date"]
# #     first_cot_date = cot_df["date"].min()
# #     mask = df["date"] >= first_cot_date
# #     df.loc[mask, cot_cols] = df.loc[mask, cot_cols].ffill()

# #     # --- Derived macro features ---
# #     df["breakeven_inflation"] = df["nominal_yield_10y"] - df["real_yield_10y"]
# #     df["real_yield_chg_5d"] = df["real_yield_10y"].diff(5)
# #     df["dxy_chg_5d"] = df["dxy"].pct_change(5)

# #     # --- Returns, lags, rolling stats on core market series ---
# #     for col in ["xauusd", "dxy", "usdinr", "oil_wti"]:
# #         df = add_return_features(df, col)
# #         df = add_lag_features(df, col)
# #     df = add_rolling_features(df, "xauusd")  # volatility features on the target series

# #     # --- COT-derived momentum feature ---
# #     df["cot_net_long_chg_1w"] = df["noncomm_net_long"].diff(5)  # ~1 week of trading days

# #     # --- Targets (forward-looking labels — fine to use shift(-n), this
# #     #     is the label the model learns to predict, not an input feature) ---
# #     df["target_xauusd_ret_1d"] = df["xauusd"].pct_change(1).shift(-1)
# #     df["target_xauusd_ret_5d"] = df["xauusd"].pct_change(5).shift(-5)
# #     df["target_usdinr_ret_1d"] = df["usdinr"].pct_change(1).shift(-1)
# #     df["target_usdinr_ret_5d"] = df["usdinr"].pct_change(5).shift(-5)

# #     # --- Restrict to the genuinely usable core window ---
# #     df = df[df["date"] >= CORE_START_DATE].reset_index(drop=True)

# #     # --- Drop warm-up rows where rolling/lag windows aren't fully populated ---
# #     feature_cols = [c for c in df.columns if not c.startswith("target_") and c != "date"]
# #     df = df.dropna(subset=feature_cols).reset_index(drop=True)

# #     return df


# # # =================================================================
# # # RUN
# # # =================================================================

# # def run():
# #     print("Loading all sources...")
# #     market_frames = [
# #         load_market_series("xauusd", "xauusd"),
# #         load_market_series("dxy", "dxy"),
# #         load_market_series("usdinr", "usdinr"),
# #         load_market_series("oil_wti", "oil_wti"),
# #     ]
# #     macro_frames = [
# #         load_macro_series("real_yield_10y", "real_yield_10y"),
# #         load_macro_series("nominal_yield_10y", "nominal_yield_10y"),
# #         load_macro_series("fed_funds_rate", "fed_funds_rate"),
# #     ]
# #     cot_df = load_cot_series()
# #     mcx_df = load_mcx_series()

# #     PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# #     print("\nBuilding master_daily.csv (full-history reference)...")
# #     master_daily = build_master_daily(market_frames, macro_frames, cot_df, mcx_df)
# #     master_daily.to_csv(PROCESSED_DIR / "master_daily.csv", index=False)
# #     print(f"  shape: {master_daily.shape} | saved -> master_daily.csv")

# #     print("\nBuilding master_features.csv (model-ready, leakage-safe)...")
# #     master_features = build_master_features(market_frames, macro_frames, cot_df)
# #     master_features.to_csv(PROCESSED_DIR / "master_features.csv", index=False)
# #     print(f"  shape: {master_features.shape}")
# #     print(f"  date range: {master_features['date'].min().date()} -> {master_features['date'].max().date()}")
# #     print(f"  saved -> master_features.csv")

# #     # MCX kept separate — for the MCX formula engine's validation step later,
# #     # not merged into the training feature set
# #     mcx_clean_path = PROCESSED_DIR / "mcx_gold_clean.csv"
# #     mcx_df.to_csv(mcx_clean_path, index=False)
# #     print(f"\nMCX clean series (trading days only, no ffill) -> {mcx_clean_path}")


# # if __name__ == "__main__":
# #     run()




# import pandas as pd
# import numpy as np
# from pathlib import Path


# # ============================================================
# # PROJECT PATHS
# # ============================================================

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# RAW_DIR = PROJECT_ROOT / "data" / "raw"
# PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


# # ============================================================
# # CORE CONFIGURATION
# # ============================================================

# CORE_START_DATE = pd.Timestamp("2016-09-08")
# COT_PUBLICATION_LAG_BUSINESS_DAYS = 3

# RETURN_HORIZONS = (1, 5, 20)
# LAGS = (1, 2, 3, 5)
# ROLLING_WINDOWS = (5, 10, 20, 50)
# EMA_WINDOWS = (20, 50, 200)
# VOLATILITY_WINDOW = 20


# # ============================================================
# # LOADERS
# # ============================================================

# def load_market_series(name: str, column_name: str) -> pd.DataFrame:
#     path = RAW_DIR / "market" / name / f"{name}_latest.csv"
#     if not path.exists():
#         raise FileNotFoundError(f"Market file not found: {path}")

#     df = pd.read_csv(path, parse_dates=["date"])
#     df["date"] = pd.to_datetime(df["date"]).dt.normalize()
#     df["value"] = pd.to_numeric(df["value"], errors="coerce")

#     return (
#         df[["date", "value"]]
#         .dropna(subset=["date"])
#         .drop_duplicates("date")
#         .sort_values("date")
#         .rename(columns={"value": column_name})
#     )


# def load_macro_series(name: str, column_name: str) -> pd.DataFrame:
#     path = RAW_DIR / "macro" / name / f"{name}_latest.csv"
#     if not path.exists():
#         raise FileNotFoundError(f"Macro file not found: {path}")

#     df = pd.read_csv(path, parse_dates=["date"])
#     df["date"] = pd.to_datetime(df["date"]).dt.normalize()
#     df["value"] = pd.to_numeric(df["value"], errors="coerce")

#     return (
#         df[["date", "value"]]
#         .dropna(subset=["date"])
#         .drop_duplicates("date")
#         .sort_values("date")
#         .rename(columns={"value": column_name})
#     )


# def load_cot_series() -> pd.DataFrame:
#     """
#     Load CFTC Gold COT data, shifted to its estimated publication date
#     (report date is Tuesday; publication is ~3 business days later).
#     We never backfill COT into dates before it was actually available.
#     """
#     path = RAW_DIR / "fundamental" / "cot" / "cot_gold_history.csv"
#     if not path.exists():
#         raise FileNotFoundError(f"COT file not found: {path}")

#     df = pd.read_csv(path)
#     df["report_date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"], errors="coerce").dt.normalize()
#     df = df.dropna(subset=["report_date"]).copy()

#     df["date"] = df["report_date"] + pd.offsets.BDay(COT_PUBLICATION_LAG_BUSINESS_DAYS)

#     columns = [
#         "date", "open_interest_all", "noncomm_net_long",
#         "pct_of_oi_noncomm_long_all", "pct_of_oi_noncomm_short_all",
#     ]
#     df = df[columns].rename(columns={
#         "open_interest_all": "cot_open_interest",
#         "pct_of_oi_noncomm_long_all": "cot_pct_noncomm_long",
#         "pct_of_oi_noncomm_short_all": "cot_pct_noncomm_short",
#     })

#     return (
#         df.sort_values("date")
#         .drop_duplicates(subset=["date"], keep="last")
#         .reset_index(drop=True)
#     )


# def load_mcx_series() -> pd.DataFrame:
#     """
#     Load MCX Gold futures — one representative FUTCOM contract per
#     trading day, chosen by highest volume. Deliberately kept OUT of
#     master_features.csv; used later for MCX-formula validation only.
#     """
#     mcx_dir = RAW_DIR / "market" / "mcx"
#     history_path = mcx_dir / "mcx_gold_history.csv"

#     if history_path.exists():
#         df = pd.read_csv(history_path)
#     else:
#         dated_files = [f for f in sorted(mcx_dir.glob("mcx_gold_*.csv"))
#                         if f.name != "mcx_gold_history.csv"]
#         if not dated_files:
#             return pd.DataFrame(columns=["date", "mcx_gold_10g", "mcx_active_contract", "mcx_volume"])
#         df = pd.concat([pd.read_csv(f) for f in dated_files], ignore_index=True)

#     df["date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
#     df = df.dropna(subset=["date"]).copy()
#     df["Volume"] = pd.to_numeric(df["Volume"], errors="coerce")
#     df["Close"] = pd.to_numeric(df["Close"], errors="coerce")

#     if "Symbol" in df.columns:
#         df = df[df["Symbol"].astype(str).str.upper().eq("GOLD")].copy()
#     if "InstrumentName" in df.columns:
#         df = df[df["InstrumentName"].astype(str).str.upper().eq("FUTCOM")].copy()

#     df = df.dropna(subset=["Volume", "Close"])
#     if df.empty:
#         return pd.DataFrame(columns=["date", "mcx_gold_10g", "mcx_active_contract", "mcx_volume"])

#     idx = df.groupby("date")["Volume"].idxmax()
#     representative = df.loc[idx, ["date", "Close", "ExpiryDate", "Volume"]].copy()
#     representative.rename(columns={
#         "Close": "mcx_gold_10g", "ExpiryDate": "mcx_active_contract", "Volume": "mcx_volume",
#     }, inplace=True)

#     return representative.sort_values("date").drop_duplicates("date").reset_index(drop=True)


# # ============================================================
# # TRADING CALENDAR
# # ============================================================

# def get_market_calendar(xauusd_df: pd.DataFrame) -> pd.DatetimeIndex:
#     """
#     Use actual XAUUSD observation dates as the master trading-session
#     index — intentionally NOT the union of all source dates, so a
#     macro/COT-only update date never creates a synthetic gold session.
#     """
#     dates = xauusd_df["date"].dropna().drop_duplicates().sort_values()
#     dates = dates[dates.dt.dayofweek < 5]  # weekday safety filter
#     return pd.DatetimeIndex(dates)


# # ============================================================
# # MASTER DAILY DATASET (full-history reference)
# # ============================================================

# def build_master_daily(xauusd_df, market_frames, macro_frames, cot_df, mcx_df) -> pd.DataFrame:
#     trading_days = get_market_calendar(xauusd_df)
#     master = pd.DataFrame({"date": trading_days})

#     for frame in market_frames + macro_frames:
#         master = master.merge(frame, on="date", how="left")

#     fill_columns = list(dict.fromkeys(
#         c for frame in market_frames + macro_frames for c in frame.columns if c != "date"
#     ))
#     master[fill_columns] = master[fill_columns].ffill()

#     master = master.merge(cot_df, on="date", how="left")
#     cot_columns = [c for c in cot_df.columns if c != "date"]
#     if cot_columns:
#         first_cot_date = cot_df["date"].min()
#         mask = master["date"] >= first_cot_date
#         master.loc[mask, cot_columns] = master.loc[mask, cot_columns].ffill()

#     # MCX stays un-forward-filled — a gap means no trading, not a flat price
#     master = master.merge(mcx_df, on="date", how="left")

#     master["breakeven_inflation"] = master["nominal_yield_10y"] - master["real_yield_10y"]

#     return master


# # ============================================================
# # FEATURE HELPERS
# # ============================================================

# def add_return_features(df, column, horizons=RETURN_HORIZONS):
#     for h in horizons:
#         df[f"{column}_ret_{h}d"] = df[column].pct_change(h)
#     return df


# def add_lag_features(df, column, lags=LAGS):
#     for lag in lags:
#         df[f"{column}_lag_{lag}"] = df[column].shift(lag)
#     return df


# def add_ema_features(df, column, windows=EMA_WINDOWS):
#     for window in windows:
#         ema = df[column].ewm(span=window, adjust=False).mean()
#         df[f"{column}_ema_{window}"] = ema
#         df[f"{column}_vs_ema_{window}_pct"] = (df[column] - ema) / ema
#     return df


# def add_rolling_features(df, column, windows=ROLLING_WINDOWS):
#     for window in windows:
#         df[f"{column}_roll_mean_{window}"] = df[column].rolling(window).mean()

#     daily_return = df[column].pct_change()
#     for window in windows:
#         df[f"{column}_return_vol_{window}"] = daily_return.rolling(window).std()

#     return df


# # ============================================================
# # BUILD MODEL FEATURES (leakage-safe, model-ready)
# # ============================================================

# def build_master_features(xauusd_df, market_frames, macro_frames, cot_df) -> pd.DataFrame:
#     """
#     Build the model-ready XAUUSD/USDINR feature dataset.
#     MCX is deliberately excluded — see mcx_gold_clean.csv instead.
#     Every feature uses only current/past information as of its row's date.
#     """
#     trading_days = get_market_calendar(xauusd_df)
#     df = pd.DataFrame({"date": trading_days})

#     for frame in market_frames + macro_frames:
#         df = df.merge(frame, on="date", how="left")

#     market_macro_columns = list(dict.fromkeys(
#         c for frame in market_frames + macro_frames for c in frame.columns if c != "date"
#     ))
#     df[market_macro_columns] = df[market_macro_columns].ffill()

#     df = df.merge(cot_df, on="date", how="left")
#     cot_columns = [c for c in cot_df.columns if c != "date"]
#     if cot_columns:
#         first_cot_date = cot_df["date"].min()
#         mask = df["date"] >= first_cot_date
#         df.loc[mask, cot_columns] = df.loc[mask, cot_columns].ffill()

#     # --- Macro features ---
#     df["breakeven_inflation"] = df["nominal_yield_10y"] - df["real_yield_10y"]
#     df["real_yield_chg_1d"] = df["real_yield_10y"].diff(1)
#     df["real_yield_chg_5d"] = df["real_yield_10y"].diff(5)
#     df["real_yield_chg_20d"] = df["real_yield_10y"].diff(20)
#     df["nominal_yield_chg_5d"] = df["nominal_yield_10y"].diff(5)
#     df["breakeven_chg_5d"] = df["breakeven_inflation"].diff(5)
#     df["fed_funds_chg_5d"] = df["fed_funds_rate"].diff(5)

#     # --- Market returns/lags ---
#     for column in ["xauusd", "dxy", "usdinr", "oil_wti"]:
#         df = add_return_features(df, column)
#         df = add_lag_features(df, column)

#     # --- Gold technicals ---
#     df = add_ema_features(df, "xauusd")
#     df = add_rolling_features(df, "xauusd")

#     # --- DXY/USDINR/oil volatility ---
#     for column in ["dxy", "usdinr", "oil_wti"]:
#         daily_return = df[column].pct_change()
#         df[f"{column}_return_vol_20"] = daily_return.rolling(VOLATILITY_WINDOW).std()

#     # --- COT features ---
#     df["cot_net_long_chg_1w"] = df["noncomm_net_long"].diff(5)
#     df["cot_open_interest_chg_1w"] = df["cot_open_interest"].diff(5)

#     # --- Targets (forward-looking labels, computed on real trading sessions) ---
#     df["target_xauusd_ret_1d"] = df["xauusd"].pct_change(1).shift(-1)
#     df["target_xauusd_ret_5d"] = df["xauusd"].pct_change(5).shift(-5)
#     df["target_xauusd_ret_20d"] = df["xauusd"].pct_change(20).shift(-20)
#     df["target_usdinr_ret_1d"] = df["usdinr"].pct_change(1).shift(-1)
#     df["target_usdinr_ret_5d"] = df["usdinr"].pct_change(5).shift(-5)
#     df["target_usdinr_ret_20d"] = df["usdinr"].pct_change(20).shift(-20)

#     # --- Core training window ---
#     df = df[df["date"] >= CORE_START_DATE].copy()

#     # --- Drop warm-up rows lacking full feature history ---
#     feature_columns = [c for c in df.columns if c != "date" and not c.startswith("target_")]
#     df = df.dropna(subset=feature_columns).reset_index(drop=True)

#     # --- Validation ---
#     if df.empty:
#         raise ValueError("master_features became empty after feature construction and validation.")
#     if df["date"].duplicated().any():
#         raise ValueError("Duplicate dates detected in master_features.")
#     weekend_count = df["date"].dt.dayofweek.isin([5, 6]).sum()
#     if weekend_count > 0:
#         raise ValueError(f"{weekend_count} weekend rows detected in master_features.")

#     return df


# # ============================================================
# # RUN
# # ============================================================

# def run():
#     print("Loading all sources...")

#     xauusd_df = load_market_series("xauusd", "xauusd")
#     market_frames = [
#         xauusd_df,
#         load_market_series("dxy", "dxy"),
#         load_market_series("usdinr", "usdinr"),
#         load_market_series("oil_wti", "oil_wti"),
#     ]
#     macro_frames = [
#         load_macro_series("real_yield_10y", "real_yield_10y"),
#         load_macro_series("nominal_yield_10y", "nominal_yield_10y"),
#         load_macro_series("fed_funds_rate", "fed_funds_rate"),
#     ]
#     cot_df = load_cot_series()
#     mcx_df = load_mcx_series()

#     PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

#     print("\nBuilding master_daily.csv...")
#     master_daily = build_master_daily(xauusd_df, market_frames, macro_frames, cot_df, mcx_df)
#     master_daily_path = PROCESSED_DIR / "master_daily.csv"
#     master_daily.to_csv(master_daily_path, index=False)
#     print(f"  shape: {master_daily.shape}")
#     print(f"  date range: {master_daily['date'].min().date()} -> {master_daily['date'].max().date()}")
#     print(f"  saved -> {master_daily_path}")

#     print("\nBuilding master_features.csv...")
#     master_features = build_master_features(xauusd_df, market_frames, macro_frames, cot_df)
#     master_features_path = PROCESSED_DIR / "master_features.csv"
#     master_features.to_csv(master_features_path, index=False)
#     print(f"  shape: {master_features.shape}")
#     print(f"  date range: {master_features['date'].min().date()} -> {master_features['date'].max().date()}")
#     print(f"  saved -> {master_features_path}")

#     mcx_clean_path = PROCESSED_DIR / "mcx_gold_clean.csv"
#     mcx_df.to_csv(mcx_clean_path, index=False)
#     print("\nMCX clean series:")
#     print(f"  rows: {len(mcx_df)}")
#     if not mcx_df.empty:
#         print(f"  date range: {mcx_df['date'].min().date()} -> {mcx_df['date'].max().date()}")
#     print(f"  saved -> {mcx_clean_path}")

#     weekend_rows = master_features["date"].dt.dayofweek.isin([5, 6]).sum()
#     print(f"\nWeekend rows in master_features.csv: {weekend_rows}")
#     print("\nFEATURE ENGINEERING COMPLETE.")


# if __name__ == "__main__":
#     run()





import pandas as pd
import numpy as np
from pathlib import Path


# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


# ============================================================
# CORE CONFIGURATION
# ============================================================

CORE_START_DATE = pd.Timestamp("2016-09-08")
COT_PUBLICATION_LAG_BUSINESS_DAYS = 3

RETURN_HORIZONS = (1, 5, 10, 20, 30)
LAGS = (1, 2, 3, 5)
ROLLING_WINDOWS = (5, 10, 20, 50)
EMA_WINDOWS = (20, 50, 200)
VOLATILITY_WINDOW = 20

TARGET_HORIZONS = {"10d": 10, "20d": 20, "30d": 30}
ROLLING_BASELINE_WINDOW = 60
FED_TIGHTENING_THRESHOLD = 0.05  # matches regime_detector.py's threshold, kept in sync


# ============================================================
# LOADERS
# ============================================================

def load_market_series(name: str, column_name: str) -> pd.DataFrame:
    path = RAW_DIR / "market" / name / f"{name}_latest.csv"
    if not path.exists():
        raise FileNotFoundError(f"Market file not found: {path}")

    df = pd.read_csv(path, parse_dates=["date"])
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    return (
        df[["date", "value"]]
        .dropna(subset=["date"])
        .drop_duplicates("date")
        .sort_values("date")
        .rename(columns={"value": column_name})
    )


def load_macro_series(name: str, column_name: str) -> pd.DataFrame:
    path = RAW_DIR / "macro" / name / f"{name}_latest.csv"
    if not path.exists():
        raise FileNotFoundError(f"Macro file not found: {path}")

    df = pd.read_csv(path, parse_dates=["date"])
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    return (
        df[["date", "value"]]
        .dropna(subset=["date"])
        .drop_duplicates("date")
        .sort_values("date")
        .rename(columns={"value": column_name})
    )


def load_cot_series() -> pd.DataFrame:
    """
    Load CFTC Gold COT data, shifted to its estimated publication date
    (report date is Tuesday; publication is ~3 business days later).
    We never backfill COT into dates before it was actually available.
    """
    path = RAW_DIR / "fundamental" / "cot" / "cot_gold_history.csv"
    if not path.exists():
        raise FileNotFoundError(f"COT file not found: {path}")

    df = pd.read_csv(path)
    df["report_date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"], errors="coerce").dt.normalize()
    df = df.dropna(subset=["report_date"]).copy()

    df["date"] = df["report_date"] + pd.offsets.BDay(COT_PUBLICATION_LAG_BUSINESS_DAYS)

    columns = [
        "date", "open_interest_all", "noncomm_net_long",
        "pct_of_oi_noncomm_long_all", "pct_of_oi_noncomm_short_all",
    ]
    df = df[columns].rename(columns={
        "open_interest_all": "cot_open_interest",
        "pct_of_oi_noncomm_long_all": "cot_pct_noncomm_long",
        "pct_of_oi_noncomm_short_all": "cot_pct_noncomm_short",
    })

    return (
        df.sort_values("date")
        .drop_duplicates(subset=["date"], keep="last")
        .reset_index(drop=True)
    )


def load_mcx_series() -> pd.DataFrame:
    """
    Load MCX Gold futures — one representative FUTCOM contract per
    trading day, chosen by highest volume. Deliberately kept OUT of
    master_features.csv; used later for MCX-formula validation only.
    """
    mcx_dir = RAW_DIR / "market" / "mcx"
    history_path = mcx_dir / "mcx_gold_history.csv"

    if history_path.exists():
        df = pd.read_csv(history_path)
    else:
        dated_files = [f for f in sorted(mcx_dir.glob("mcx_gold_*.csv"))
                        if f.name != "mcx_gold_history.csv"]
        if not dated_files:
            return pd.DataFrame(columns=["date", "mcx_gold_10g", "mcx_active_contract", "mcx_volume"])
        df = pd.concat([pd.read_csv(f) for f in dated_files], ignore_index=True)

    df["date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
    df = df.dropna(subset=["date"]).copy()
    df["Volume"] = pd.to_numeric(df["Volume"], errors="coerce")
    df["Close"] = pd.to_numeric(df["Close"], errors="coerce")

    if "Symbol" in df.columns:
        df = df[df["Symbol"].astype(str).str.upper().eq("GOLD")].copy()
    if "InstrumentName" in df.columns:
        df = df[df["InstrumentName"].astype(str).str.upper().eq("FUTCOM")].copy()

    df = df.dropna(subset=["Volume", "Close"])
    if df.empty:
        return pd.DataFrame(columns=["date", "mcx_gold_10g", "mcx_active_contract", "mcx_volume"])

    idx = df.groupby("date")["Volume"].idxmax()
    representative = df.loc[idx, ["date", "Close", "ExpiryDate", "Volume"]].copy()
    representative.rename(columns={
        "Close": "mcx_gold_10g", "ExpiryDate": "mcx_active_contract", "Volume": "mcx_volume",
    }, inplace=True)

    return representative.sort_values("date").drop_duplicates("date").reset_index(drop=True)


# ============================================================
# TRADING CALENDAR
# ============================================================

def get_market_calendar(xauusd_df: pd.DataFrame) -> pd.DatetimeIndex:
    """
    Use actual XAUUSD observation dates as the master trading-session
    index — intentionally NOT the union of all source dates, so a
    macro/COT-only update date never creates a synthetic gold session.
    """
    dates = xauusd_df["date"].dropna().drop_duplicates().sort_values()
    dates = dates[dates.dt.dayofweek < 5]  # weekday safety filter
    return pd.DatetimeIndex(dates)


# ============================================================
# MASTER DAILY DATASET (full-history reference)
# ============================================================

def build_master_daily(xauusd_df, market_frames, macro_frames, cot_df, mcx_df) -> pd.DataFrame:
    trading_days = get_market_calendar(xauusd_df)
    master = pd.DataFrame({"date": trading_days})

    for frame in market_frames + macro_frames:
        master = master.merge(frame, on="date", how="left")

    fill_columns = list(dict.fromkeys(
        c for frame in market_frames + macro_frames for c in frame.columns if c != "date"
    ))
    master[fill_columns] = master[fill_columns].ffill()

    master = master.merge(cot_df, on="date", how="left")
    cot_columns = [c for c in cot_df.columns if c != "date"]
    if cot_columns:
        first_cot_date = cot_df["date"].min()
        mask = master["date"] >= first_cot_date
        master.loc[mask, cot_columns] = master.loc[mask, cot_columns].ffill()

    # MCX stays un-forward-filled — a gap means no trading, not a flat price
    master = master.merge(mcx_df, on="date", how="left")

    master["breakeven_inflation"] = master["nominal_yield_10y"] - master["real_yield_10y"]

    return master


# ============================================================
# FEATURE HELPERS
# ============================================================

def add_return_features(df, column, horizons=RETURN_HORIZONS):
    for h in horizons:
        df[f"{column}_ret_{h}d"] = df[column].pct_change(h)
    return df


def add_lag_features(df, column, lags=LAGS):
    for lag in lags:
        df[f"{column}_lag_{lag}"] = df[column].shift(lag)
    return df


def add_ema_features(df, column, windows=EMA_WINDOWS):
    for window in windows:
        ema = df[column].ewm(span=window, adjust=False).mean()
        df[f"{column}_ema_{window}"] = ema
        df[f"{column}_vs_ema_{window}_pct"] = (df[column] - ema) / ema
    return df


def add_rolling_features(df, column, windows=ROLLING_WINDOWS):
    for window in windows:
        df[f"{column}_roll_mean_{window}"] = df[column].rolling(window).mean()

    daily_return = df[column].pct_change()
    for window in windows:
        df[f"{column}_return_vol_{window}"] = daily_return.rolling(window).std()

    return df


def add_interaction_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Explicit economic relationships, per research: gold's drivers don't
    act independently, and a tree model shouldn't have to rediscover
    known interactions from scratch out of raw inputs alone.
    """
    # Dollar-gold interaction: does DXY's recent move coincide with or
    # oppose gold's recent move? Captures regime-dependent relationship
    # strength rather than assuming a fixed inverse correlation.
    df["dxy_gold_interaction_5d"] = df["dxy_ret_5d"] * df["xauusd_ret_5d"]

    # Explicit "Fed tightening + real yields rising" flag — the specific
    # bearish combination identified in the original research, rather
    # than relying on the model to find this AND relationship on its own.
    df["fed_tightening_flag"] = (df["fed_funds_chg_5d"] > FED_TIGHTENING_THRESHOLD).astype(int)
    df["real_yield_rising_flag"] = (df["real_yield_chg_20d"] > 0).astype(int)
    df["tightening_and_yields_rising"] = df["fed_tightening_flag"] * df["real_yield_rising_flag"]

    # Oil's effect on gold is indirect (oil -> inflation expectations ->
    # Fed -> yields -> gold). A same-day oil price has little direct
    # meaning; a lagged oil-move interacting with the inflation-expectation
    # change is closer to the actual causal chain.
    df["oil_breakeven_interaction_20d"] = df["oil_wti_ret_20d"].shift(5) * df["breakeven_chg_5d"]

    # Rolling gold-DXY correlation — captures whether the usual inverse
    # relationship is currently holding or has decoupled (which happens
    # during acute risk-off events, per the original research).
    df["gold_dxy_rolling_corr_60d"] = df["xauusd"].pct_change().rolling(60).corr(df["dxy"].pct_change())

    return df


def add_detrended_targets(df: pd.DataFrame, price_column: str, target_prefix: str) -> pd.DataFrame:
    """
    Builds de-trended forward-looking targets: raw forward return minus
    its own trailing rolling mean. This removes the asset's historical
    drift from the label, so a model has to find genuine excess signal
    to beat a zero baseline.
    """
    for horizon_label, days in TARGET_HORIZONS.items():
        raw_ret = df[price_column].pct_change(days)
        trailing_mean = raw_ret.rolling(ROLLING_BASELINE_WINDOW, min_periods=ROLLING_BASELINE_WINDOW).mean()
        excess_ret = raw_ret - trailing_mean
        df[f"target_{target_prefix}_excess_ret_{horizon_label}"] = excess_ret.shift(-days)
    return df


# ============================================================
# DE-TREND BASELINES (for reconstructing real price forecasts)
# ============================================================

def build_price_calendar(trading_days: pd.DatetimeIndex, price_df: pd.DataFrame, column_name: str) -> pd.DataFrame:
    """
    Aligns a raw price series onto the shared XAUUSD trading calendar,
    forward-filling any gaps — mirrors exactly how build_master_features
    treats the same series, so the resulting baseline file's dates and
    values line up precisely with master_features.csv for later merging.
    """
    cal = pd.DataFrame({"date": trading_days}).merge(price_df, on="date", how="left")
    cal[column_name] = cal[column_name].ffill()
    return cal


def build_detrend_baselines(price_calendar_df: pd.DataFrame, price_column: str, prefix: str) -> pd.DataFrame:
    """
    Computed independently from the raw price calendar rather than from
    inside build_master_features' filtered/dropna'd output — this avoids
    any risk of the baseline file's date coverage silently diverging from
    master_features.csv due to unrelated feature columns having gaps.
    Used later to convert a predicted EXCESS return back into an actual
    predicted price: price_today * (1 + predicted_excess + trailing_mean).
    """
    df = price_calendar_df.sort_values("date").reset_index(drop=True)
    out = {"date": df["date"]}
    for horizon_label, days in TARGET_HORIZONS.items():
        raw_ret = df[price_column].pct_change(days)
        trailing_mean = raw_ret.rolling(ROLLING_BASELINE_WINDOW, min_periods=ROLLING_BASELINE_WINDOW).mean()
        out[f"{prefix}_trailing_mean_ret_{horizon_label}"] = trailing_mean
        out[f"{prefix}_price_{horizon_label}"] = df[price_column]
    return pd.DataFrame(out)


# ============================================================
# BUILD MODEL FEATURES (leakage-safe, model-ready)
# ============================================================

def build_master_features(xauusd_df, market_frames, macro_frames, cot_df) -> pd.DataFrame:
    """
    Build the model-ready XAUUSD/USDINR feature dataset.
    MCX is deliberately excluded — see mcx_gold_clean.csv instead.
    Every feature uses only current/past information as of its row's date.
    """
    trading_days = get_market_calendar(xauusd_df)
    df = pd.DataFrame({"date": trading_days})

    for frame in market_frames + macro_frames:
        df = df.merge(frame, on="date", how="left")

    market_macro_columns = list(dict.fromkeys(
        c for frame in market_frames + macro_frames for c in frame.columns if c != "date"
    ))
    df[market_macro_columns] = df[market_macro_columns].ffill()

    df = df.merge(cot_df, on="date", how="left")
    cot_columns = [c for c in cot_df.columns if c != "date"]
    if cot_columns:
        first_cot_date = cot_df["date"].min()
        mask = df["date"] >= first_cot_date
        df.loc[mask, cot_columns] = df.loc[mask, cot_columns].ffill()

    # --- Macro features ---
    df["breakeven_inflation"] = df["nominal_yield_10y"] - df["real_yield_10y"]
    df["real_yield_chg_1d"] = df["real_yield_10y"].diff(1)
    df["real_yield_chg_5d"] = df["real_yield_10y"].diff(5)
    df["real_yield_chg_20d"] = df["real_yield_10y"].diff(20)
    df["nominal_yield_chg_5d"] = df["nominal_yield_10y"].diff(5)
    df["breakeven_chg_5d"] = df["breakeven_inflation"].diff(5)
    df["fed_funds_chg_5d"] = df["fed_funds_rate"].diff(5)

    # --- Market returns/lags ---
    for column in ["xauusd", "dxy", "usdinr", "oil_wti"]:
        df = add_return_features(df, column)
        df = add_lag_features(df, column)

    # --- Gold technicals ---
    df = add_ema_features(df, "xauusd")
    df = add_rolling_features(df, "xauusd")

    # --- DXY/USDINR/oil volatility ---
    for column in ["dxy", "usdinr", "oil_wti"]:
        daily_return = df[column].pct_change()
        df[f"{column}_return_vol_20"] = daily_return.rolling(VOLATILITY_WINDOW).std()

    # --- COT features ---
    df["cot_net_long_chg_1w"] = df["noncomm_net_long"].diff(5)
    df["cot_open_interest_chg_1w"] = df["cot_open_interest"].diff(5)

    # --- Explicit interaction features (NEW) ---
    df = add_interaction_features(df)

    # --- De-trended targets (10d / 20d / 30d, both XAUUSD and USDINR) ---
    df = add_detrended_targets(df, "xauusd", "xauusd")
    df = add_detrended_targets(df, "usdinr", "usdinr")

    # --- Core training window ---
    df = df[df["date"] >= CORE_START_DATE].copy()

    # --- Drop warm-up rows lacking full feature history ---
    feature_columns = [c for c in df.columns if c != "date" and not c.startswith("target_")]
    df = df.dropna(subset=feature_columns).reset_index(drop=True)

    # --- Validation ---
    if df.empty:
        raise ValueError("master_features became empty after feature construction and validation.")
    if df["date"].duplicated().any():
        raise ValueError("Duplicate dates detected in master_features.")
    weekend_count = df["date"].dt.dayofweek.isin([5, 6]).sum()
    if weekend_count > 0:
        raise ValueError(f"{weekend_count} weekend rows detected in master_features.")

    return df


# ============================================================
# RUN
# ============================================================

def run():
    print("Loading all sources...")

    xauusd_df = load_market_series("xauusd", "xauusd")
    usdinr_df = load_market_series("usdinr", "usdinr")
    market_frames = [
        xauusd_df,
        load_market_series("dxy", "dxy"),
        usdinr_df,
        load_market_series("oil_wti", "oil_wti"),
    ]
    macro_frames = [
        load_macro_series("real_yield_10y", "real_yield_10y"),
        load_macro_series("nominal_yield_10y", "nominal_yield_10y"),
        load_macro_series("fed_funds_rate", "fed_funds_rate"),
    ]
    cot_df = load_cot_series()
    mcx_df = load_mcx_series()

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("\nBuilding master_daily.csv...")
    master_daily = build_master_daily(xauusd_df, market_frames, macro_frames, cot_df, mcx_df)
    master_daily_path = PROCESSED_DIR / "master_daily.csv"
    master_daily.to_csv(master_daily_path, index=False)
    print(f"  shape: {master_daily.shape}")
    print(f"  date range: {master_daily['date'].min().date()} -> {master_daily['date'].max().date()}")
    print(f"  saved -> {master_daily_path}")

    print("\nBuilding master_features.csv (10d/20d/30d de-trended targets + interactions)...")
    master_features = build_master_features(xauusd_df, market_frames, macro_frames, cot_df)
    master_features_path = PROCESSED_DIR / "master_features.csv"
    master_features.to_csv(master_features_path, index=False)
    print(f"  shape: {master_features.shape}")
    print(f"  date range: {master_features['date'].min().date()} -> {master_features['date'].max().date()}")
    print(f"  saved -> {master_features_path}")

    print("\nBuilding de-trend baseline files (for price-level reconstruction)...")
    trading_days = get_market_calendar(xauusd_df)
    xauusd_cal = build_price_calendar(trading_days, xauusd_df, "xauusd")
    usdinr_cal = build_price_calendar(trading_days, usdinr_df, "usdinr")

    xauusd_baselines = build_detrend_baselines(xauusd_cal, "xauusd", "xauusd")
    xauusd_baselines_path = PROCESSED_DIR / "xauusd_detrend_baselines.csv"
    xauusd_baselines.to_csv(xauusd_baselines_path, index=False)
    print(f"  saved -> {xauusd_baselines_path}")

    usdinr_baselines = build_detrend_baselines(usdinr_cal, "usdinr", "usdinr")
    usdinr_baselines_path = PROCESSED_DIR / "usdinr_detrend_baselines.csv"
    usdinr_baselines.to_csv(usdinr_baselines_path, index=False)
    print(f"  saved -> {usdinr_baselines_path}")

    mcx_clean_path = PROCESSED_DIR / "mcx_gold_clean.csv"
    mcx_df.to_csv(mcx_clean_path, index=False)
    print("\nMCX clean series:")
    print(f"  rows: {len(mcx_df)}")
    if not mcx_df.empty:
        print(f"  date range: {mcx_df['date'].min().date()} -> {mcx_df['date'].max().date()}")
    print(f"  saved -> {mcx_clean_path}")

    weekend_rows = master_features["date"].dt.dayofweek.isin([5, 6]).sum()
    print(f"\nWeekend rows in master_features.csv: {weekend_rows}")
    print("\nFEATURE ENGINEERING COMPLETE.")


if __name__ == "__main__":
    run()