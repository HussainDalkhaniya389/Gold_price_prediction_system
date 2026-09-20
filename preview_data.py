# # # import pandas as pd
# # # from pathlib import Path

# # # RAW_DIR = Path("data/raw")

# # # for csv_path in sorted(RAW_DIR.rglob("*.csv")):
# # #     df = pd.read_csv(csv_path)
# # #     print("=" * 80)
# # #     print(f"FILE: {csv_path.relative_to(RAW_DIR)}")
# # #     print(f"SHAPE: {df.shape}")
# # #     print(f"COLUMNS: {list(df.columns)}")
# # #     print(df.head(3).to_string())
# # #     print()


# # import pandas as pd
# # df = pd.read_csv("data/processed/master_daily.csv", parse_dates=["date"])

# # core_cols = ["xauusd", "dxy", "usdinr", "oil_wti", "real_yield_10y", "nominal_yield_10y"]
# # complete_from = df.dropna(subset=core_cols)["date"].min()
# # print("All core features present from:", complete_from)
# # print("Usable rows from that point:", len(df[df["date"] >= complete_from]))


# import time
# from datetime import date, datetime, timedelta

# # ============================================================
# # TEMPORARY — FETCH MCX GOLD FOR AN ENTIRE YEAR
# # ============================================================

# # ============================================================
# # TEMPORARY MCX HISTORICAL DATA BACKFILL TOOL
# # ============================================================

# import time

# from datetime import date, timedelta

# # Reuse the already-tested MCX function
# from ingestion.fetch_market_data import fetch_mcx_bhavcopy


# # ============================================================
# # FETCH MCX GOLD FOR A DATE RANGE
# # ============================================================

# def fetch_mcx_year(
#     year: int,
#     start_month: int = 1,
#     start_day: int = 1,
#     end_month: int = 12,
#     end_day: int = 31,
# ):
#     """
#     TEMPORARY BULK FETCHER FOR MCX GOLD.

#     Fetches MCX Bhavcopy one weekday at a time using the
#     already-tested fetch_mcx_bhavcopy() function.

#     IMPORTANT:
#     - Saturdays and Sundays are skipped.
#     - MCX holidays are handled automatically by the
#       existing function when it returns "No data found".
#     - Existing history data is deduplicated by the
#       append/update logic inside fetch_mcx_bhavcopy().

#     Example:
#         fetch_mcx_year(2026)

#     Output history:
#         data/raw/market/mcx/mcx_bhavcopy_all_history.csv
#         data/raw/market/mcx/mcx_gold_history.csv
#     """

#     # --------------------------------------------------------
#     # Create start and end dates
#     # --------------------------------------------------------

#     start_date = date(
#         year,
#         start_month,
#         start_day
#     )

#     end_date = date(
#         year,
#         end_month,
#         end_day
#     )

#     current_date = start_date

#     # --------------------------------------------------------
#     # Counters
#     # --------------------------------------------------------

#     total_calendar_days = 0
#     successful_days = 0
#     weekend_days = 0
#     no_data_days = 0
#     failed_days = 0

#     # --------------------------------------------------------
#     # Header
#     # --------------------------------------------------------

#     print()
#     print("=" * 70)
#     print(f"MCX GOLD HISTORICAL FETCH — {year}")
#     print("=" * 70)

#     print(
#         f"Date range: {start_date} -> {end_date}"
#     )

#     print()

#     # ========================================================
#     # DATE LOOP
#     # ========================================================

#     while current_date <= end_date:

#         total_calendar_days += 1

#         # ----------------------------------------------------
#         # Skip Saturday and Sunday
#         # ----------------------------------------------------

#         if current_date.weekday() >= 5:

#             weekend_days += 1

#             current_date += timedelta(days=1)

#             continue

#         # ----------------------------------------------------
#         # Process trading-day candidate
#         # ----------------------------------------------------

#         print(
#             f"\n[{total_calendar_days}] "
#             f"Processing {current_date}..."
#         )

#         try:

#             result = fetch_mcx_bhavcopy(
#                 current_date
#             )

#             # ------------------------------------------------
#             # Successful API response
#             # ------------------------------------------------

#             if result is not None:

#                 successful_days += 1

#                 print(
#                     f"[bulk-mcx] "
#                     f"{current_date} completed successfully."
#                 )

#             # ------------------------------------------------
#             # No data
#             #
#             # Usually means MCX holiday / unavailable date.
#             # ------------------------------------------------

#             else:

#                 no_data_days += 1

#                 print(
#                     f"[bulk-mcx] "
#                     f"{current_date} returned no data."
#                 )

#         except Exception as e:

#             failed_days += 1

#             print(
#                 f"[bulk-mcx] ERROR on "
#                 f"{current_date}: {e}"
#             )

#         # ----------------------------------------------------
#         # Small delay between requests
#         # ----------------------------------------------------

#         time.sleep(0.5)

#         # ----------------------------------------------------
#         # Move to next date
#         # ----------------------------------------------------

#         current_date += timedelta(days=1)

#     # ========================================================
#     # SUMMARY
#     # ========================================================

#     print()
#     print("=" * 70)
#     print("MCX GOLD HISTORICAL FETCH COMPLETE")
#     print("=" * 70)

#     print(
#         f"Total calendar days : {total_calendar_days}"
#     )

#     print(
#         f"Weekends skipped    : {weekend_days}"
#     )

#     print(
#         f"Successful days     : {successful_days}"
#     )

#     print(
#         f"No-data/holidays    : {no_data_days}"
#     )

#     print(
#         f"Failed days         : {failed_days}"
#     )

#     print("=" * 70)
#     print()


# # ============================================================
# # TEST / EXECUTION
# # ============================================================

# if __name__ == "__main__":

#     fetch_mcx_year(2023)
#     fetch_mcx_year(2022)
    

from ingestion.fetch_market_data import fetch_mcx_bhavcopy
from datetime import date, timedelta

current = date(2026, 9, 12)
end = date(2026, 9, 18)
while current <= end:
    if current.weekday() < 5:
        fetch_mcx_bhavcopy(current)
    current += timedelta(days=1)