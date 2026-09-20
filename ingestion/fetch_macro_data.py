# # import requests
# # import pandas as pd
# # from pathlib import Path
# # from datetime import datetime
# # import os
# # from dotenv import load_dotenv

# # load_dotenv()

# # FRED_API_KEY = os.environ["FRED_API_KEY"]  # get free key at fred.stlouisfed.org
# # RAW_DIR = Path("data/raw/macro")

# # SERIES = {
# #     "real_yield_10y": "DFII10",
# #     "nominal_yield_10y": "DGS10",
# #     "fed_funds_rate": "DFF",
# # }

# # def fetch_fred_series(name: str, series_id: str):
# #     url = "https://api.stlouisfed.org/fred/series/observations"
# #     params = {"series_id": series_id, "api_key": FRED_API_KEY, "file_type": "json"}
# #     resp = requests.get(url, params=params, timeout=30)
# #     resp.raise_for_status()
# #     obs = resp.json()["observations"]
# #     df = pd.DataFrame(obs)[["date", "value"]]
# #     out_dir = RAW_DIR / name
# #     out_dir.mkdir(parents=True, exist_ok=True)
# #     df.to_csv(out_dir / f"{name}_{datetime.now().date()}.csv", index=False)
# #     return df

# # def run():
# #     for name, series_id in SERIES.items():
# #         fetch_fred_series(name, series_id)

# # if __name__ == "__main__":
# #     run()


# import requests
# import pandas as pd
# from pathlib import Path
# from datetime import datetime
# import os
# from dotenv import load_dotenv

# load_dotenv()

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# RAW_DIR = PROJECT_ROOT / "data" / "raw" / "macro"
# FRED_API_KEY = os.environ["FRED_API_KEY"]

# SERIES = {
#     "real_yield_10y": "DFII10",
#     "nominal_yield_10y": "DGS10",
#     "fed_funds_rate": "DFF",
# }

# def fetch_fred_series(name: str, series_id: str):
#     url = "https://api.stlouisfed.org/fred/series/observations"
#     params = {"series_id": series_id, "api_key": FRED_API_KEY, "file_type": "json"}
#     resp = requests.get(url, params=params, timeout=30)
#     resp.raise_for_status()
#     obs = resp.json()["observations"]
#     df = pd.DataFrame(obs)[["date", "value"]]
#     out_dir = RAW_DIR / name
#     out_dir.mkdir(parents=True, exist_ok=True)
#     df.to_csv(out_dir / f"{name}_{datetime.now().date()}.csv", index=False)
#     print(f"[{name}] saved {len(df)} rows")
#     return df

# def run():
#     for name, series_id in SERIES.items():
#         fetch_fred_series(name, series_id)

# if __name__ == "__main__":
#     run()


import requests
import pandas as pd
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "macro"
FRED_API_KEY = os.environ["FRED_API_KEY"]

# Full-history source — every call returns everything since inception,
# so we overwrite one canonical `_latest.csv` file each run.
SERIES = {
    "real_yield_10y": "DFII10",
    "nominal_yield_10y": "DGS10",
    "fed_funds_rate": "DFF",
}


def fetch_fred_series(name: str, series_id: str):
    url = "https://api.stlouisfed.org/fred/series/observations"
    params = {"series_id": series_id, "api_key": FRED_API_KEY, "file_type": "json"}

    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()

    obs = resp.json()["observations"]
    df = pd.DataFrame(obs)[["date", "value"]]

    # FRED marks missing days with the literal string "." — coerce to NaN
    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    out_dir = RAW_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / f"{name}_latest.csv"
    df.to_csv(out_path, index=False)

    print(f"[{name}] saved {len(df)} rows -> {out_path}")
    return df


def run():
    for name, series_id in SERIES.items():
        fetch_fred_series(name, series_id)


if __name__ == "__main__":
    run()