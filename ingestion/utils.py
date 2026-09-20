import pandas as pd
from pathlib import Path


def append_or_update_csv(path: Path, new_df: pd.DataFrame, dedup_keys: list) -> pd.DataFrame:
    """
    Appends new_df to the CSV at `path`, removing duplicates based on
    dedup_keys (keeping the newest version of any repeated row).
    Creates the file if it doesn't exist yet. Returns the full,
    deduplicated DataFrame after the merge.
    """
    if path.exists():
        existing_df = pd.read_csv(path)
        combined = pd.concat([existing_df, new_df], ignore_index=True)
        combined = combined.drop_duplicates(subset=dedup_keys, keep="last")
    else:
        combined = new_df.copy()

    combined = combined.sort_values(dedup_keys).reset_index(drop=True)
    combined.to_csv(path, index=False)
    return combined