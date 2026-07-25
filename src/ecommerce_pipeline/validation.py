from __future__ import annotations

from collections.abc import Iterable
import pandas as pd


class DataValidationError(ValueError):
    """Raised when an input file does not meet the expected schema."""


def require_columns(df: pd.DataFrame, columns: Iterable[str], dataset: str) -> None:
    missing = sorted(set(columns) - set(df.columns))
    if missing:
        raise DataValidationError(f"{dataset} is missing columns: {', '.join(missing)}")


def clean_text(series: pd.Series) -> pd.Series:
    return (
        series.astype("string")
        .fillna("")
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def duplicate_key_report(df: pd.DataFrame, keys: list[str], dataset: str) -> pd.DataFrame:
    duplicates = df[df.duplicated(keys, keep=False)].copy()
    if duplicates.empty:
        return pd.DataFrame(columns=["dataset", *keys])
    duplicates.insert(0, "dataset", dataset)
    return duplicates[["dataset", *keys]].sort_values(keys)


def positive_integer_mask(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    return numeric.notna() & numeric.gt(0) & numeric.mod(1).eq(0)
