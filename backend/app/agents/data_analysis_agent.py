"""Data Analysis Agent: controlled Pandas & NumPy tool execution guided by Groq LLM."""

import json
import time
from typing import Any
import numpy as np
import pandas as pd

from app.agents.groq_client import GroqClientWrapper
from app.data_processing.ml_engine import run_ml_task
from app.data_processing.profiler import _to_json_safe, profile_columns


def _resolve_column(df: pd.DataFrame, col_name: str | None) -> str | None:
    if not col_name:
        return None
    if col_name in df.columns:
        return col_name
    lower_map = {str(c).lower(): str(c) for c in df.columns}
    if col_name.lower().strip() in lower_map:
        return lower_map[col_name.lower().strip()]
    # Substring fallback
    needle = col_name.lower().strip()
    for col in df.columns:
        if needle in str(col).lower():
            return str(col)
    return None


def tool_dataset_overview(df: pd.DataFrame) -> dict[str, Any]:
    """Return verified structural & statistical overview of the dataset."""
    profiles = profile_columns(df)
    numeric_cols = [p["name"] for p in profiles if p["semantic_type"] == "numeric"]
    categorical_cols = [p["name"] for p in profiles if p["semantic_type"] == "categorical"]
    datetime_cols = [p["name"] for p in profiles if p["semantic_type"] == "datetime"]
    return {
        "tool": "dataset_overview",
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "missing_cells": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "datetime_columns": datetime_cols,
        "column_profiles": profiles[:25],
    }


def tool_summary_statistics(df: pd.DataFrame, columns: list[str] | None = None) -> dict[str, Any]:
    """Compute descriptive statistics (mean, median, std, min, max, sum) for numeric columns."""
    target_cols = (
        [c for c in (_resolve_column(df, name) for name in columns) if c]
        if columns
        else [str(c) for c in df.select_dtypes(include=[np.number]).columns]
    )
    if not target_cols:
        target_cols = [str(c) for c in df.columns[:6]]

    stats_rows: list[dict[str, Any]] = []
    for col in target_cols[:12]:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            clean = pd.to_numeric(s, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            if clean.empty:
                continue
            stats_rows.append(
                {
                    "column": col,
                    "count": int(clean.count()),
                    "missing": int(s.isna().sum()),
                    "sum": _to_json_safe(clean.sum()),
                    "mean": _to_json_safe(clean.mean()),
                    "median": _to_json_safe(clean.median()),
                    "std": _to_json_safe(clean.std(ddof=1)) if len(clean) > 1 else 0.0,
                    "min": _to_json_safe(clean.min()),
                    "max": _to_json_safe(clean.max()),
                }
            )
        else:
            top = s.dropna().astype(str).value_counts().head(3)
            stats_rows.append(
                {
                    "column": col,
                    "count": int(s.notna().sum()),
                    "missing": int(s.isna().sum()),
                    "unique": int(s.nunique(dropna=True)),
                    "top_values": ", ".join(f"{k} ({v})" for k, v in top.items()),
                }
            )

    return {"tool": "summary_statistics", "columns_analyzed": len(stats_rows), "table": stats_rows}


def tool_aggregate_groupby(
    df: pd.DataFrame,
    group_by: str,
    metric_column: str | None = None,
    agg: str = "sum",
    sort_dir: str = "desc",
    limit: int = 15,
) -> dict[str, Any]:
    """Execute a verified Pandas groupby aggregation."""
    g_col = _resolve_column(df, group_by)
    if not g_col:
        return {"tool": "aggregate_groupby", "error": f"Grouping column '{group_by}' not found."}

    m_col = _resolve_column(df, metric_column) if metric_column else None
    agg_fn = agg.lower() if agg and agg.lower() in ("sum", "mean", "median", "count", "min", "max") else "sum"
    limit = max(1, min(int(limit or 15), 50))

    if m_col:
        working = df[[g_col, m_col]].copy()
        if agg_fn != "count":
            working[m_col] = pd.to_numeric(working[m_col], errors="coerce")
        grouped = working.dropna(subset=[g_col]).groupby(g_col, dropna=True)[m_col]
        res = getattr(grouped, agg_fn)()
        value_label = f"{agg_fn}_{m_col}"
    else:
        res = df[g_col].dropna().value_counts()
        value_label = "row_count"

    res = res.sort_values(ascending=(sort_dir == "asc")).head(limit)
    rows = [
        {g_col: _to_json_safe(idx), value_label: _to_json_safe(val)}
        for idx, val in res.items()
    ]
    return {
        "tool": "aggregate_groupby",
        "group_by": g_col,
        "metric_column": m_col or "count",
        "aggregation": agg_fn if m_col else "count",
        "row_count": len(rows),
        "table": rows,
    }


def tool_compute_correlation(
    df: pd.DataFrame,
    col_a: str | None = None,
    col_b: str | None = None,
) -> dict[str, Any]:
    """Compute Pearson correlation between two columns or top correlated numeric pairs."""
    num_df = df.select_dtypes(include=[np.number]).replace([np.inf, -np.inf], np.nan)
    if num_df.shape[1] < 2:
        return {"tool": "compute_correlation", "error": "Dataset requires at least 2 numeric columns for correlation."}

    ca = _resolve_column(num_df, col_a) if col_a else None
    cb = _resolve_column(num_df, col_b) if col_b else None

    if ca and cb and ca != cb:
        valid = num_df[[ca, cb]].dropna()
        if len(valid) < 3:
            return {"tool": "compute_correlation", "error": f"Insufficient paired observations for '{ca}' and '{cb}'."}
        r = float(valid[ca].corr(valid[cb]))
        return {
            "tool": "compute_correlation",
            "pair": {"column_a": ca, "column_b": cb, "pearson_r": round(r, 4), "sample_size": int(len(valid))},
            "table": [{"column_a": ca, "column_b": cb, "pearson_r": round(r, 4), "sample_size": int(len(valid))}],
        }

    corr_matrix = num_df.corr()
    pairs: list[dict[str, Any]] = []
    cols = corr_matrix.columns.tolist()
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            val = corr_matrix.iloc[i, j]
            if pd.notna(val):
                pairs.append(
                    {
                        "column_a": str(cols[i]),
                        "column_b": str(cols[j]),
                        "pearson_r": round(float(val), 4),
                        "abs_r": round(abs(float(val)), 4),
                    }
                )
    pairs.sort(key=lambda p: p["abs_r"], reverse=True)
    return {"tool": "compute_correlation", "table": pairs[:12]}


def tool_analyze_trends(
    df: pd.DataFrame,
    date_column: str | None = None,
    metric_column: str | None = None,
    freq: str = "ME",
    agg: str = "sum",
) -> dict[str, Any]:
    """Analyze temporal trends by parsing a date column and aggregating a numeric metric."""
    d_col = _resolve_column(df, date_column) if date_column else None
    if not d_col:
        # Auto-detect date column
        for c in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[c]) or "date" in str(c).lower() or "time" in str(c).lower():
                d_col = str(c)
                break
    if not d_col:
        return {"tool": "analyze_trends", "error": "No date/time column detected in dataset for trend analysis."}

    m_col = _resolve_column(df, metric_column) if metric_column else None
    if not m_col:
        num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        m_col = str(num_cols[0]) if num_cols else None

    working = df.copy()
    working["_dt"] = pd.to_datetime(working[d_col], errors="coerce", format="mixed")
    working = working.dropna(subset=["_dt"]).sort_values("_dt")
    if working.empty:
        return {"tool": "analyze_trends", "error": f"Could not parse valid timestamps in '{d_col}'."}

    # Normalize frequency alias for pandas >= 2.2
    freq_map = {"D": "D", "W": "W", "M": "ME", "ME": "ME", "Q": "QE", "QE": "QE", "Y": "YE", "YE": "YE"}
    pd_freq = freq_map.get(str(freq).upper(), "ME")
    agg_fn = agg.lower() if agg and agg.lower() in ("sum", "mean", "median", "count") else "sum"

    if m_col:
        working[m_col] = pd.to_numeric(working[m_col], errors="coerce")
        series = working.set_index("_dt")[m_col].resample(pd_freq)
        grouped = getattr(series, agg_fn)().dropna()
        value_name = f"{agg_fn}_{m_col}"
    else:
        grouped = working.set_index("_dt").resample(pd_freq).size()
        value_name = "record_count"

    if grouped.empty:
        return {"tool": "analyze_trends", "error": "No trend buckets produced after resampling."}

    points = [
        {"period": idx.strftime("%Y-%m-%d"), value_name: _to_json_safe(val)}
        for idx, val in grouped.items()
    ]
    vals = [float(v) for v in grouped.values if pd.notna(v)]
    pct_change = None
    if len(vals) >= 2 and vals[0] != 0:
        pct_change = round(((vals[-1] - vals[0]) / abs(vals[0])) * 100, 2)

    return {
        "tool": "analyze_trends",
        "date_column": d_col,
        "metric_column": m_col or "record_count",
        "aggregation": agg_fn,
        "periods": len(points),
        "overall_change_pct": pct_change,
        "table": points[-36:],
    }


def tool_detect_anomalies(df: pd.DataFrame, column: str | None = None) -> dict[str, Any]:
    """Detect statistical outliers/anomalies using IQR and Z-score."""
    num_cols = (
        [c for c in [_resolve_column(df, column)] if c]
        if column
        else [str(c) for c in df.select_dtypes(include=[np.number]).columns[:6]]
    )
    if not num_cols:
        return {"tool": "detect_anomalies", "error": "No numeric columns available for anomaly detection."}

    findings: list[dict[str, Any]] = []
    sample_anomalies: list[dict[str, Any]] = []

    for col in num_cols:
        s = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
        valid = s.dropna()
        if len(valid) < 8:
            continue
        q1, q3 = float(valid.quantile(0.25)), float(valid.quantile(0.75))
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = (s < lower) | (s > upper) if iqr > 0 else pd.Series(False, index=df.index)
        count = int(mask.sum())
        findings.append(
            {
                "column": col,
                "outlier_count": count,
                "outlier_pct": round((count / max(len(valid), 1)) * 100, 2),
                "iqr_lower": round(lower, 4),
                "iqr_upper": round(upper, 4),
                "min_observed": _to_json_safe(valid.min()),
                "max_observed": _to_json_safe(valid.max()),
            }
        )
        if count > 0 and len(sample_anomalies) < 8:
            for idx in df[mask].index[:3]:
                sample_anomalies.append(
                    {"row_index": int(idx), "column": col, "value": _to_json_safe(df.loc[idx, col])}
                )

    return {
        "tool": "detect_anomalies",
        "table": findings,
        "sample_anomalies": sample_anomalies,
    }


def tool_filter_and_summarize(
    df: pd.DataFrame,
    column: str,
    operator: str,
    value: Any,
    metric_column: str | None = None,
) -> dict[str, Any]:
    """Filter rows by condition and compute exact count/mean/sum."""
    col = _resolve_column(df, column)
    if not col:
        return {"tool": "filter_and_summarize", "error": f"Filter column '{column}' not found."}

    s = df[col]
    op = operator.lower().strip()
    if op == "contains":
        mask = s.astype(str).str.lower().str.contains(str(value).lower(), regex=False, na=False)
    elif op in ("eq", "=="):
        mask = s.astype(str).str.lower() == str(value).lower() if not pd.api.types.is_numeric_dtype(s) else pd.to_numeric(s, errors="coerce") == float(value)
    elif op in ("gt", ">"):
        mask = pd.to_numeric(s, errors="coerce") > float(value)
    elif op in ("gte", ">="):
        mask = pd.to_numeric(s, errors="coerce") >= float(value)
    elif op in ("lt", "<"):
        mask = pd.to_numeric(s, errors="coerce") < float(value)
    elif op in ("lte", "<="):
        mask = pd.to_numeric(s, errors="coerce") <= float(value)
    else:
        return {"tool": "filter_and_summarize", "error": f"Unsupported operator '{operator}'."}

    filtered = df[mask]
    m_col = _resolve_column(df, metric_column) if metric_column else None
    summary: dict[str, Any] = {
        "matching_rows": int(len(filtered)),
        "share_pct": round((len(filtered) / max(len(df), 1)) * 100, 2),
    }
    if m_col and pd.api.types.is_numeric_dtype(filtered[m_col]):
        num = pd.to_numeric(filtered[m_col], errors="coerce").dropna()
        if not num.empty:
            summary[f"sum_{m_col}"] = _to_json_safe(num.sum())
            summary[f"mean_{m_col}"] = _to_json_safe(num.mean())
            summary[f"median_{m_col}"] = _to_json_safe(num.median())

    return {"tool": "filter_and_summarize", "filter": f"{col} {op} {value}", "summary": summary}


def tool_run_ml_prediction(
    df: pd.DataFrame,
    task_type: str = "regression",
    target_column: str | None = None,
    algorithm: str | None = None,
    n_clusters: int = 3,
) -> dict[str, Any]:
    """Train and evaluate a Scikit-learn model on the dataset."""
    resolved_target = _resolve_column(df, target_column) if target_column else None
    try:
        res = run_ml_task(
            df=df,
            task_type=task_type,
            algorithm=algorithm,
            target_column=resolved_target,
            n_clusters=n_clusters,
        )
        return {
            "tool": "run_ml_prediction",
            "algorithm": res["algorithm"],
            "task_type": res["task_type"],
            "target_column": res["target_column"],
            "metrics": res["metrics"],
            "plain_summary": res["plain_summary"],
            "charts": res.get("charts"),
            "table": res["predictions_preview"][:10],
        }
    except ValueError as exc:
        return {"tool": "run_ml_prediction", "error": str(exc)}


TOOL_REGISTRY = {
    "dataset_overview": tool_dataset_overview,
    "summary_statistics": tool_summary_statistics,
    "aggregate_groupby": tool_aggregate_groupby,
    "compute_correlation": tool_compute_correlation,
    "analyze_trends": tool_analyze_trends,
    "detect_anomalies": tool_detect_anomalies,
    "filter_and_summarize": tool_filter_and_summarize,
    "run_ml_prediction": tool_run_ml_prediction,
}


class DataAnalysisAgent:
    """Selects and executes verified Pandas/NumPy tools based on natural-language questions."""

    def run(
        self,
        question: str,
        df: pd.DataFrame,
        dataset_name: str,
        columns_meta: list[dict[str, Any]],
        groq: GroqClientWrapper,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        schema_summary = [
            {
                "name": c.get("name"),
                "dtype": c.get("dtype"),
                "semantic_type": c.get("semantic_type"),
                "samples": c.get("sample_values", [])[:2],
            }
            for c in columns_meta[:40]
        ]

        planner_prompt = (
            "You are the Data Analysis Agent inside InsightFlow AI.\n"
            "Given a user question and the dataset schema, select 1 to 3 deterministic Pandas/NumPy tool calls.\n"
            "Available tools and arguments:\n"
            "1. dataset_overview: {}\n"
            "2. summary_statistics: {\"columns\": [\"col1\", ...]}\n"
            "3. aggregate_groupby: {\"group_by\": \"col\", \"metric_column\": \"num_col_or_null\", \"agg\": \"sum|mean|median|count|min|max\", \"sort_dir\": \"desc|asc\", \"limit\": 15}\n"
            "4. compute_correlation: {\"col_a\": \"col_or_null\", \"col_b\": \"col_or_null\"}\n"
            "5. analyze_trends: {\"date_column\": \"col_or_null\", \"metric_column\": \"num_col_or_null\", \"freq\": \"D|W|M|Q|Y\", \"agg\": \"sum|mean|count\"}\n"
            "6. detect_anomalies: {\"column\": \"num_col_or_null\"}\n"
            "7. filter_and_summarize: {\"column\": \"col\", \"operator\": \"eq|gt|gte|lt|lte|contains\", \"value\": \"val\", \"metric_column\": \"num_col_or_null\"}\n"
            "8. run_ml_prediction: {\"task_type\": \"regression|classification|clustering\", \"target_column\": \"col_or_null\", \"algorithm\": \"random_forest|linear_regression|logistic_regression|decision_tree|svm|kmeans\", \"n_clusters\": 3}\n\n"
            "Return strictly valid JSON: {\"reasoning\": \"...\", \"tool_calls\": [{\"tool\": \"...\", \"args\": {...}}]}"
        )

        context_msgs = [{"role": "system", "content": planner_prompt}]
        if history:
            for m in history[-4:]:
                context_msgs.append({"role": m["role"], "content": m["content"][:400]})
        context_msgs.append(
            {
                "role": "user",
                "content": (
                    f"Dataset: {dataset_name} ({df.shape[0]} rows x {df.shape[1]} cols)\n"
                    f"Schema: {json.dumps(schema_summary)}\n"
                    f"Question: {question}"
                ),
            }
        )

        plan = groq.complete_json(context_msgs, temperature=0.05, max_tokens=900)
        tool_calls = plan.get("tool_calls") or [{"tool": "dataset_overview", "args": {}}]

        executed_tools: list[dict[str, Any]] = []
        results: list[dict[str, Any]] = []

        for call in tool_calls[:4]:
            t_name = call.get("tool")
            t_args = call.get("args") or {}
            fn = TOOL_REGISTRY.get(t_name)
            t0 = time.perf_counter()
            if not fn:
                executed_tools.append(
                    {"tool": t_name, "args": t_args, "status": "skipped", "error": "Unknown tool", "duration_ms": 0}
                )
                continue
            try:
                output = fn(df, **t_args)
                dur = int((time.perf_counter() - t0) * 1000)
                status = "warning" if output.get("error") else "success"
                executed_tools.append({"tool": t_name, "args": t_args, "status": status, "duration_ms": dur})
                results.append(output)
            except Exception as exc:
                dur = int((time.perf_counter() - t0) * 1000)
                executed_tools.append({"tool": t_name, "args": t_args, "status": "error", "error": str(exc), "duration_ms": dur})

        total_ms = int((time.perf_counter() - started) * 1000)
        return {
            "agent": "DataAnalysisAgent",
            "reasoning": plan.get("reasoning", ""),
            "executed_tools": executed_tools,
            "results": results,
            "duration_ms": total_ms,
        }
