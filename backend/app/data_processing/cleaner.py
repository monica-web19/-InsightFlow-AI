"""Automatic data quality inspection and preprocessing engine using Pandas and NumPy."""

import re
from typing import Any
import numpy as np
import pandas as pd

from app.data_processing.profiler import dataframe_to_records, profile_columns

PLACEHOLDER_STRINGS = {"na", "n/a", "null", "none", "nan", "--", "-", "?", "undefined", ""}
CURRENCY_OR_NUMERIC_RE = re.compile(r"^[\s$€£¥₹+-]*[\d,]+(\.\d+)?\s*%?$")
DATE_LIKE_RE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}")


def _clean_numeric_string(val: Any) -> Any:
    if pd.isna(val):
        return np.nan
    s = str(val).strip()
    if s.lower() in PLACEHOLDER_STRINGS:
        return np.nan
    s = re.sub(r"[$€£¥₹,\s%]", "", s)
    return s


def inspect_data_quality(df: pd.DataFrame) -> dict[str, Any]:
    """Inspect a DataFrame for 9 categories of data quality problems and build actionable suggestions."""
    total_rows = int(len(df))
    total_cols = int(len(df.columns))
    missing_cells = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())

    issues: list[dict[str, Any]] = []
    suggestions: list[dict[str, Any]] = []

    # 1. Duplicate rows
    if duplicate_rows > 0:
        issues.append(
            {
                "id": "issue_duplicates",
                "issue_type": "duplicate_rows",
                "column": "__all__",
                "severity": "high" if duplicate_rows > max(5, total_rows * 0.05) else "medium",
                "count": duplicate_rows,
                "description": f"Detected {duplicate_rows:,} exact duplicate row(s).",
            }
        )
        suggestions.append(
            {
                "id": "op_remove_duplicates",
                "operation": "remove_duplicates",
                "label": f"Remove {duplicate_rows:,} duplicate rows",
                "column": "__all__",
                "issue_type": "duplicate_rows",
                "recommended": True,
                "params": {},
            }
        )

    for col in df.columns:
        col_name = str(col)
        series = df[col]
        null_count = int(series.isna().sum())

        # 2. Empty columns
        if total_rows > 0 and (
            null_count == total_rows
            or (
                series.dtype == object
                and series.dropna().astype(str).str.strip().eq("").all()
            )
        ):
            issues.append(
                {
                    "id": f"empty_{col_name}",
                    "issue_type": "empty_columns",
                    "column": col_name,
                    "severity": "high",
                    "count": total_rows,
                    "description": f"Column '{col_name}' is completely empty.",
                }
            )
            suggestions.append(
                {
                    "id": f"op_drop_empty_{col_name}",
                    "operation": "drop_empty_columns",
                    "label": f"Drop empty column '{col_name}'",
                    "column": col_name,
                    "issue_type": "empty_columns",
                    "recommended": True,
                    "params": {"columns": [col_name]},
                }
            )
            continue

        # 3. Missing values
        if null_count > 0:
            pct = round((null_count / max(total_rows, 1)) * 100, 1)
            issues.append(
                {
                    "id": f"missing_{col_name}",
                    "issue_type": "missing_values",
                    "column": col_name,
                    "severity": "high" if pct > 20 else "medium",
                    "count": null_count,
                    "description": f"Column '{col_name}' has {null_count:,} missing value(s) ({pct}%).",
                }
            )

        # String / object column checks
        if series.dtype == object or pd.api.types.is_string_dtype(series):
            non_null = series.dropna().astype(str)
            if not non_null.empty:
                sample = non_null.head(500)

                # 4. Unnecessary whitespace
                trimmed = sample.str.strip().str.replace(r"\s{2,}", " ", regex=True)
                ws_count = int((sample != trimmed).sum())
                if ws_count > 0:
                    issues.append(
                        {
                            "id": f"whitespace_{col_name}",
                            "issue_type": "unnecessary_whitespace",
                            "column": col_name,
                            "severity": "low",
                            "count": ws_count,
                            "description": f"Column '{col_name}' contains leading/trailing or extra whitespace in {ws_count} sampled cells.",
                        }
                    )

                # 5. Invalid placeholder strings
                invalid_mask = sample.str.strip().str.lower().isin(PLACEHOLDER_STRINGS)
                invalid_count = int(invalid_mask.sum())
                if invalid_count > 0:
                    issues.append(
                        {
                            "id": f"invalid_{col_name}",
                            "issue_type": "invalid_values",
                            "column": col_name,
                            "severity": "medium",
                            "count": invalid_count,
                            "description": f"Column '{col_name}' has {invalid_count} placeholder tokens (e.g., N/A, null, --).",
                        }
                    )

                # 6. Incorrect data types (numeric strings or boolean strings)
                cleaned_sample = sample[~invalid_mask]
                if not cleaned_sample.empty:
                    num_match_ratio = cleaned_sample.str.match(CURRENCY_OR_NUMERIC_RE).mean()
                    if num_match_ratio >= 0.8:
                        issues.append(
                            {
                                "id": f"type_num_{col_name}",
                                "issue_type": "incorrect_data_types",
                                "column": col_name,
                                "severity": "medium",
                                "count": int(len(cleaned_sample)),
                                "description": f"Column '{col_name}' is stored as text but looks numeric/currency ({round(num_match_ratio * 100)}% match).",
                            }
                        )
                        suggestions.append(
                            {
                                "id": f"op_convert_num_{col_name}",
                                "operation": "convert_numeric",
                                "label": f"Convert '{col_name}' to numeric",
                                "column": col_name,
                                "issue_type": "incorrect_data_types",
                                "recommended": True,
                                "params": {"columns": [col_name]},
                            }
                        )
                    else:
                        # 7. Date format inconsistencies
                        date_match_ratio = cleaned_sample.str.match(DATE_LIKE_RE).mean()
                        if date_match_ratio >= 0.7:
                            parsed = pd.to_datetime(cleaned_sample, errors="coerce", format="mixed")
                            if parsed.notna().mean() >= 0.75:
                                formats_count = cleaned_sample.str.contains("/").sum() > 0 and cleaned_sample.str.contains("-").sum() > 0
                                issues.append(
                                    {
                                        "id": f"date_{col_name}",
                                        "issue_type": "inconsistent_formats",
                                        "column": col_name,
                                        "severity": "medium",
                                        "count": int(parsed.notna().sum()),
                                        "description": f"Column '{col_name}' contains date strings"
                                        + (" with mixed separators (/ and -)." if formats_count else " stored as plain text."),
                                    }
                                )
                                suggestions.append(
                                    {
                                        "id": f"op_date_{col_name}",
                                        "operation": "standardize_dates",
                                        "label": f"Standardize dates in '{col_name}' to ISO format",
                                        "column": col_name,
                                        "issue_type": "inconsistent_formats",
                                        "recommended": True,
                                        "params": {"columns": [col_name]},
                                    }
                                )

                # 8. Inconsistent categorical values (case/whitespace collisions)
                nunique_raw = non_null.nunique()
                if 2 <= nunique_raw <= 80:
                    normalized_unique = non_null.str.strip().str.lower().nunique()
                    if normalized_unique < nunique_raw:
                        diff = int(nunique_raw - normalized_unique)
                        issues.append(
                            {
                                "id": f"cat_{col_name}",
                                "issue_type": "inconsistent_categorical",
                                "column": col_name,
                                "severity": "medium",
                                "count": diff,
                                "description": f"Column '{col_name}' has {diff} inconsistent category variant(s) differing only by case/spacing.",
                            }
                        )
                        suggestions.append(
                            {
                                "id": f"op_norm_cat_{col_name}",
                                "operation": "normalize_categories",
                                "label": f"Normalize category casing in '{col_name}'",
                                "column": col_name,
                                "issue_type": "inconsistent_categorical",
                                "recommended": True,
                                "params": {"columns": [col_name], "case": "title"},
                            }
                        )

        # Numeric checks: invalid infinities & outliers
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            inf_count = int(np.isinf(series.fillna(0)).sum())
            if inf_count > 0:
                issues.append(
                    {
                        "id": f"inf_{col_name}",
                        "issue_type": "invalid_values",
                        "column": col_name,
                        "severity": "high",
                        "count": inf_count,
                        "description": f"Column '{col_name}' contains {inf_count} infinite (+/-inf) value(s).",
                    }
                )

            clean_num = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            if len(clean_num) >= 10:
                q1 = float(clean_num.quantile(0.25))
                q3 = float(clean_num.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr
                    outlier_count = int(((clean_num < lower) | (clean_num > upper)).sum())
                    if outlier_count > 0:
                        issues.append(
                            {
                                "id": f"outlier_{col_name}",
                                "issue_type": "outliers",
                                "column": col_name,
                                "severity": "low" if outlier_count < total_rows * 0.05 else "medium",
                                "count": outlier_count,
                                "description": f"Column '{col_name}' has {outlier_count:,} IQR outlier(s) outside [{round(lower, 2)}, {round(upper, 2)}].",
                            }
                        )
                        suggestions.append(
                            {
                                "id": f"op_clip_outliers_{col_name}",
                                "operation": "handle_outliers",
                                "label": f"Cap IQR outliers in '{col_name}'",
                                "column": col_name,
                                "issue_type": "outliers",
                                "recommended": False,
                                "params": {"columns": [col_name], "strategy": "clip_iqr"},
                            }
                        )

    # Global suggestions when relevant
    has_whitespace_or_placeholder = any(
        i["issue_type"] in ("unnecessary_whitespace", "invalid_values") for i in issues
    )
    if has_whitespace_or_placeholder:
        suggestions.insert(
            0,
            {
                "id": "op_trim_whitespace",
                "operation": "trim_whitespace",
                "label": "Trim whitespace & convert placeholder tokens (N/A, null, --) to missing",
                "column": "__all__",
                "issue_type": "unnecessary_whitespace",
                "recommended": True,
                "params": {},
            },
        )

    if missing_cells > 0:
        suggestions.append(
            {
                "id": "op_handle_missing",
                "operation": "handle_missing",
                "label": f"Impute {missing_cells:,} missing values (median for numeric, mode for text)",
                "column": "__all__",
                "issue_type": "missing_values",
                "recommended": True,
                "params": {"strategy": "smart"},
            }
        )

    # Quality score (0-100)
    total_cells = max(total_rows * max(total_cols, 1), 1)
    missing_penalty = min(35, (missing_cells / total_cells) * 100 * 1.5)
    dup_penalty = min(20, (duplicate_rows / max(total_rows, 1)) * 100)
    issue_penalty = min(25, len(issues) * 2.5)
    quality_score = max(10, round(100 - missing_penalty - dup_penalty - issue_penalty))

    return {
        "row_count": total_rows,
        "column_count": total_cols,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
        "issue_count": len(issues),
        "quality_score": quality_score,
        "issues": issues,
        "suggestions": suggestions,
    }


def apply_cleaning_pipeline(df: pd.DataFrame, config: dict[str, Any]) -> dict[str, Any]:
    """Execute user-approved cleaning operations on a copy of the DataFrame without modifying input."""
    before_summary = {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "missing_cells": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "column_profiles": profile_columns(df),
    }
    before_preview = dataframe_to_records(df.head(10))

    cleaned = df.copy()
    operations_performed: list[dict[str, Any]] = []

    # 1. Column selection (optional drop_columns or keep_columns)
    keep_cols = config.get("keep_columns")
    drop_cols = config.get("drop_columns") or []
    if keep_cols:
        valid_keep = [c for c in keep_cols if c in cleaned.columns]
        if not valid_keep:
            raise ValueError("At least one valid column must remain after column selection.")
        removed = [c for c in cleaned.columns if c not in valid_keep]
        if removed:
            cleaned = cleaned[valid_keep]
            operations_performed.append(
                {
                    "operation": "select_columns",
                    "detail": f"Retained {len(valid_keep)} column(s), removed {len(removed)}: {', '.join(map(str, removed))}",
                    "affected": len(removed),
                }
            )
    elif drop_cols:
        valid_drop = [c for c in drop_cols if c in cleaned.columns]
        if valid_drop:
            if len(valid_drop) >= len(cleaned.columns):
                raise ValueError("Cannot drop all columns from the dataset.")
            cleaned = cleaned.drop(columns=valid_drop)
            operations_performed.append(
                {
                    "operation": "drop_columns",
                    "detail": f"Dropped {len(valid_drop)} column(s): {', '.join(map(str, valid_drop))}",
                    "affected": len(valid_drop),
                }
            )

    # 2. Drop empty columns
    if config.get("drop_empty_columns", True):
        empty_cols = []
        for col in cleaned.columns:
            s = cleaned[col]
            if len(cleaned) > 0 and (
                s.isna().all()
                or (s.dtype == object and s.dropna().astype(str).str.strip().eq("").all())
            ):
                empty_cols.append(col)
        if empty_cols and len(empty_cols) < len(cleaned.columns):
            cleaned = cleaned.drop(columns=empty_cols)
            operations_performed.append(
                {
                    "operation": "drop_empty_columns",
                    "detail": f"Removed {len(empty_cols)} empty column(s): {', '.join(map(str, empty_cols))}",
                    "affected": len(empty_cols),
                }
            )

    # 3. Trim whitespace and normalize invalid placeholder tokens + inf
    if config.get("trim_whitespace", True):
        trimmed_cells = 0
        for col in cleaned.select_dtypes(include=["object", "string"]).columns:
            s = cleaned[col]
            non_null_mask = s.notna()
            as_str = s[non_null_mask].astype(str)
            normalized = as_str.str.strip().str.replace(r"\s{2,}", " ", regex=True)
            changed = int((as_str != normalized).sum())
            placeholder_mask = normalized.str.lower().isin(PLACEHOLDER_STRINGS)
            placeholder_hits = int(placeholder_mask.sum())
            trimmed_cells += changed + placeholder_hits
            normalized = normalized.mask(placeholder_mask, np.nan)
            cleaned.loc[non_null_mask, col] = normalized

        # Replace +/-inf in numeric columns with NaN
        for col in cleaned.select_dtypes(include=[np.number]).columns:
            inf_mask = np.isinf(cleaned[col].fillna(0))
            if inf_mask.any():
                trimmed_cells += int(inf_mask.sum())
                cleaned[col] = cleaned[col].replace([np.inf, -np.inf], np.nan)

        if trimmed_cells > 0:
            operations_performed.append(
                {
                    "operation": "trim_whitespace_and_invalid",
                    "detail": f"Cleaned whitespace, +/-inf, and placeholder tokens in {trimmed_cells:,} cell(s).",
                    "affected": trimmed_cells,
                }
            )

    # 4. Data type conversion (numeric strings)
    convert_num_cols = config.get("convert_numeric_columns") or []
    if config.get("auto_convert_types", True) and not convert_num_cols:
        for col in cleaned.select_dtypes(include=["object", "string"]).columns:
            non_null = cleaned[col].dropna().astype(str)
            if not non_null.empty and non_null.head(500).str.match(CURRENCY_OR_NUMERIC_RE).mean() >= 0.85:
                convert_num_cols.append(str(col))

    for col in convert_num_cols:
        if col in cleaned.columns:
            converted = pd.to_numeric(cleaned[col].map(_clean_numeric_string), errors="coerce")
            cleaned[col] = converted
            operations_performed.append(
                {
                    "operation": "convert_numeric",
                    "detail": f"Converted column '{col}' to numeric dtype ({converted.dtype}).",
                    "affected": int(converted.notna().sum()),
                }
            )

    # 5. Date standardization
    date_cols = config.get("standardize_date_columns") or []
    if config.get("auto_standardize_dates", True) and not date_cols:
        for col in cleaned.select_dtypes(include=["object", "string"]).columns:
            non_null = cleaned[col].dropna().astype(str)
            if not non_null.empty and non_null.head(300).str.match(DATE_LIKE_RE).mean() >= 0.8:
                parsed = pd.to_datetime(non_null.head(300), errors="coerce", format="mixed")
                if parsed.notna().mean() >= 0.8:
                    date_cols.append(str(col))

    for col in date_cols:
        if col in cleaned.columns:
            parsed = pd.to_datetime(cleaned[col], errors="coerce", format="mixed")
            valid_count = int(parsed.notna().sum())
            if valid_count > 0:
                has_time = (parsed.dropna().dt.hour != 0).any() or (parsed.dropna().dt.minute != 0).any()
                fmt = "%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d"
                cleaned[col] = parsed.dt.strftime(fmt)
                operations_performed.append(
                    {
                        "operation": "standardize_dates",
                        "detail": f"Standardized {valid_count:,} date value(s) in '{col}' to {fmt}.",
                        "affected": valid_count,
                    }
                )

    # 6. Categorical value normalization
    norm_cat_cols = config.get("normalize_category_columns") or []
    cat_case = config.get("category_case", "title")
    if config.get("auto_normalize_categories", False) and not norm_cat_cols:
        for col in cleaned.select_dtypes(include=["object", "string"]).columns:
            if str(col) in date_cols:
                continue
            non_null = cleaned[col].dropna().astype(str)
            if 2 <= non_null.nunique() <= 80 and non_null.str.strip().str.lower().nunique() < non_null.nunique():
                norm_cat_cols.append(str(col))

    for col in norm_cat_cols:
        if col in cleaned.columns:
            mask = cleaned[col].notna()
            s = cleaned.loc[mask, col].astype(str).str.strip()
            cleaned.loc[mask, col] = s.str.lower() if cat_case == "lower" else s.str.title()
            operations_performed.append(
                {
                    "operation": "normalize_categories",
                    "detail": f"Normalized categorical casing ({cat_case}) in '{col}'.",
                    "affected": int(mask.sum()),
                }
            )

    # 7. Duplicate removal
    if config.get("remove_duplicates", True):
        before_dup = len(cleaned)
        cleaned = cleaned.drop_duplicates().reset_index(drop=True)
        removed_dups = before_dup - len(cleaned)
        if removed_dups > 0:
            operations_performed.append(
                {
                    "operation": "remove_duplicates",
                    "detail": f"Removed {removed_dups:,} duplicate row(s).",
                    "affected": removed_dups,
                }
            )

    # 8. Outlier handling
    outlier_strategy = config.get("outlier_strategy", "none")  # none | clip_iqr | remove_rows
    outlier_cols = config.get("outlier_columns") or []
    if outlier_strategy in ("clip_iqr", "remove_rows"):
        target_num_cols = (
            [c for c in outlier_cols if c in cleaned.columns]
            if outlier_cols
            else [str(c) for c in cleaned.select_dtypes(include=[np.number]).columns]
        )
        for col in target_num_cols:
            if not pd.api.types.is_numeric_dtype(cleaned[col]) or pd.api.types.is_bool_dtype(cleaned[col]):
                continue
            series = cleaned[col].dropna()
            if len(series) < 10:
                continue
            q1 = float(series.quantile(0.25))
            q3 = float(series.quantile(0.75))
            iqr = q3 - q1
            if iqr <= 0:
                continue
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            out_mask = (cleaned[col] < lower) | (cleaned[col] > upper)
            hits = int(out_mask.sum())
            if hits > 0:
                if outlier_strategy == "clip_iqr":
                    cleaned[col] = cleaned[col].clip(lower=lower, upper=upper)
                    operations_performed.append(
                        {
                            "operation": "clip_outliers",
                            "detail": f"Clipped {hits:,} IQR outlier(s) in '{col}' to [{round(lower, 2)}, {round(upper, 2)}].",
                            "affected": hits,
                        }
                    )
                elif outlier_strategy == "remove_rows":
                    cleaned = cleaned[~out_mask].reset_index(drop=True)
                    operations_performed.append(
                        {
                            "operation": "remove_outliers",
                            "detail": f"Removed {hits:,} row(s) with IQR outliers in '{col}'.",
                            "affected": hits,
                        }
                    )

    # 9. Missing value handling
    missing_strategy = config.get("missing_strategy", "smart")  # smart | drop_rows | mean | median | mode | zero | ffill | none
    if missing_strategy != "none" and int(cleaned.isna().sum().sum()) > 0:
        missing_before_step = int(cleaned.isna().sum().sum())
        if missing_strategy == "drop_rows":
            before_rows = len(cleaned)
            cleaned = cleaned.dropna().reset_index(drop=True)
            dropped = before_rows - len(cleaned)
            if dropped > 0:
                operations_performed.append(
                    {
                        "operation": "drop_missing_rows",
                        "detail": f"Dropped {dropped:,} row(s) containing missing values.",
                        "affected": dropped,
                    }
                )
        elif missing_strategy == "ffill":
            cleaned = cleaned.ffill().bfill()
            filled = missing_before_step - int(cleaned.isna().sum().sum())
            operations_performed.append(
                {
                    "operation": "forward_fill_missing",
                    "detail": f"Forward/backward filled {filled:,} missing cell(s).",
                    "affected": filled,
                }
            )
        else:
            filled_cells = 0
            for col in cleaned.columns:
                col_na = int(cleaned[col].isna().sum())
                if col_na == 0:
                    continue
                if pd.api.types.is_numeric_dtype(cleaned[col]) and not pd.api.types.is_bool_dtype(cleaned[col]):
                    if missing_strategy == "mean":
                        fill_val = cleaned[col].mean()
                    elif missing_strategy == "zero":
                        fill_val = 0
                    elif missing_strategy == "mode":
                        modes = cleaned[col].mode(dropna=True)
                        fill_val = modes.iloc[0] if not modes.empty else 0
                    else:  # smart or median
                        fill_val = cleaned[col].median()
                    if pd.notna(fill_val):
                        cleaned[col] = cleaned[col].fillna(fill_val)
                        filled_cells += col_na
                else:
                    modes = cleaned[col].mode(dropna=True)
                    fill_val = modes.iloc[0] if not modes.empty else "Unknown"
                    cleaned[col] = cleaned[col].fillna(fill_val)
                    filled_cells += col_na
            if filled_cells > 0:
                operations_performed.append(
                    {
                        "operation": f"impute_missing_{missing_strategy}",
                        "detail": f"Imputed {filled_cells:,} missing cell(s) using '{missing_strategy}' strategy.",
                        "affected": filled_cells,
                    }
                )

    # 10. Optional numeric transformations
    transform = config.get("numeric_transform", "none")  # none | standard_scale | minmax_scale | log1p
    transform_cols = config.get("transform_columns") or []
    if transform in ("standard_scale", "minmax_scale", "log1p") and transform_cols:
        for col in transform_cols:
            if col in cleaned.columns and pd.api.types.is_numeric_dtype(cleaned[col]):
                s = cleaned[col].astype(float)
                if transform == "standard_scale":
                    std = s.std(ddof=0)
                    if std and std > 0:
                        cleaned[col] = (s - s.mean()) / std
                elif transform == "minmax_scale":
                    rng = s.max() - s.min()
                    if rng and rng > 0:
                        cleaned[col] = (s - s.min()) / rng
                elif transform == "log1p":
                    if (s.dropna() >= 0).all():
                        cleaned[col] = np.log1p(s)
                operations_performed.append(
                    {
                        "operation": f"transform_{transform}",
                        "detail": f"Applied {transform} transformation to '{col}'.",
                        "affected": int(s.notna().sum()),
                    }
                )

    after_summary = {
        "rows": int(cleaned.shape[0]),
        "columns": int(cleaned.shape[1]),
        "missing_cells": int(cleaned.isna().sum().sum()),
        "duplicate_rows": int(cleaned.duplicated().sum()),
        "column_profiles": profile_columns(cleaned),
    }
    after_preview = dataframe_to_records(cleaned.head(10))

    return {
        "cleaned_df": cleaned,
        "operations_performed": operations_performed,
        "before_summary": before_summary,
        "after_summary": after_summary,
        "before_preview": before_preview,
        "after_preview": after_preview,
    }
