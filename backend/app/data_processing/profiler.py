"""Structured data profiling, parsing, and table preview utilities using Pandas and NumPy."""

from datetime import date, datetime
import math
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd


SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def load_dataframe(file_path: str | Path, file_type: str | None = None) -> pd.DataFrame:
    """Load a CSV, XLSX, or XLS file into a Pandas DataFrame with robust encoding handling."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found on disk: {path.name}")

    ext = (f".{file_type.lower().lstrip('.')}" if file_type else path.suffix.lower())
    if ext == ".csv":
        last_err = None
        for encoding in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
            try:
                return pd.read_csv(path, encoding=encoding, low_memory=False)
            except UnicodeDecodeError as exc:
                last_err = exc
        raise ValueError(f"Unable to decode CSV file: {last_err}")
    if ext == ".xlsx":
        return pd.read_excel(path, engine="openpyxl")
    if ext == ".xls":
        return pd.read_excel(path, engine="xlrd")
    raise ValueError(f"Unsupported dataset format '{ext}'. Supported formats: CSV, XLSX, XLS.")


def _to_json_safe(val: Any) -> Any:
    """Convert Pandas/NumPy scalar values into JSON-serializable Python primitives."""
    if val is None:
        return None
    if isinstance(val, (pd.Timestamp, datetime, date)):
        if pd.isna(val):
            return None
        return val.isoformat()
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        fval = float(val)
        if math.isnan(fval) or math.isinf(fval):
            return None
        return round(fval, 6)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return str(val) if not isinstance(val, (str, int, float, bool)) else val


def infer_semantic_type(series: pd.Series) -> str:
    """Classify a Pandas Series into semantic data categories."""
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    non_null = series.dropna()
    if non_null.empty:
        return "empty"

    # Check if string column parses cleanly as datetime
    sample = non_null.astype(str).head(50)
    if sample.str.contains(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}", regex=True).mean() > 0.7:
        try:
            parsed = pd.to_datetime(sample, errors="coerce")
            if parsed.notna().mean() > 0.8:
                return "datetime"
        except Exception:
            pass

    unique_ratio = non_null.nunique(dropna=True) / max(len(non_null), 1)
    if non_null.nunique(dropna=True) <= 30 or unique_ratio < 0.25:
        return "categorical"
    return "text"


def profile_columns(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Compute column-level schema, null counts, cardinality, and basic stats."""
    profiles: list[dict[str, Any]] = []
    total_rows = max(len(df), 1)

    for col in df.columns:
        series = df[col]
        null_count = int(series.isna().sum())
        unique_count = int(series.nunique(dropna=True))
        semantic = infer_semantic_type(series)
        samples = [_to_json_safe(v) for v in series.dropna().head(3).tolist()]

        col_info: dict[str, Any] = {
            "name": str(col),
            "dtype": str(series.dtype),
            "semantic_type": semantic,
            "null_count": null_count,
            "null_pct": round((null_count / total_rows) * 100, 2),
            "unique_count": unique_count,
            "sample_values": samples,
        }

        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            clean_num = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            if not clean_num.empty:
                col_info["stats"] = {
                    "min": _to_json_safe(clean_num.min()),
                    "max": _to_json_safe(clean_num.max()),
                    "mean": _to_json_safe(clean_num.mean()),
                    "median": _to_json_safe(clean_num.median()),
                    "std": _to_json_safe(clean_num.std(ddof=1)) if len(clean_num) > 1 else 0.0,
                }
        else:
            top_vals = series.dropna().astype(str).value_counts().head(3)
            if not top_vals.empty:
                col_info["top_values"] = [{"value": str(k), "count": int(v)} for k, v in top_vals.items()]

        profiles.append(col_info)
    return profiles


def summarize_dataframe(df: pd.DataFrame) -> dict[str, object]:
    """Generate a compact statistical summary for a Pandas DataFrame."""
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "numeric_columns": [str(c) for c in numeric_cols],
        "missing_cells": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
    }


def dataframe_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert DataFrame slice into JSON-safe list of dicts."""
    cols = [str(c) for c in df.columns]
    records: list[dict[str, Any]] = []
    for row_tuple in df.itertuples(index=False, name=None):
        records.append({col: _to_json_safe(val) for col, val in zip(cols, row_tuple)})
    return records


def preview_dataframe(
    df: pd.DataFrame,
    search: str = "",
    sort_by: str = "",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    """Search, sort, and paginate a DataFrame for interactive table preview."""
    working = df
    total_rows = int(len(df))

    if search and search.strip():
        needle = search.strip().lower()
        str_df = working.astype(str).apply(lambda col: col.str.lower().str.contains(needle, regex=False, na=False))
        mask = str_df.any(axis=1)
        working = working[mask]

    filtered_rows = int(len(working))

    if sort_by and sort_by in working.columns:
        ascending = sort_dir.lower() != "desc"
        try:
            working = working.sort_values(by=sort_by, ascending=ascending, na_position="last", kind="mergesort")
        except TypeError:
            working = working.assign(_sort_key=working[sort_by].astype(str)).sort_values(
                by="_sort_key", ascending=ascending, na_position="last"
            ).drop(columns=["_sort_key"])

    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    total_pages = max(1, math.ceil(filtered_rows / page_size)) if filtered_rows > 0 else 1
    page = min(page, total_pages)

    start = (page - 1) * page_size
    end = start + page_size
    page_df = working.iloc[start:end]

    return {
        "total_rows": total_rows,
        "filtered_rows": filtered_rows,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "columns": [str(c) for c in df.columns],
        "rows": dataframe_to_records(page_df),
    }
