"""Visualization Agent: selects appropriate Plotly chart types and builds verified charts from dataset & tool outputs."""

import json
import time
from typing import Any
import numpy as np
import pandas as pd

from app.agents.data_analysis_agent import _resolve_column
from app.agents.groq_client import GroqClientWrapper
from app.data_processing.viz_engine import SUPPORTED_CHART_TYPES, build_plotly_visualization, recommend_visualizations


def _extract_chart_metadata(built: dict[str, Any]) -> dict[str, Any]:
    """Attach explicit x_data, y_data, series, and Plotly config fields alongside figure."""
    figure = built.get("figure") or {}
    traces = figure.get("data") or []
    first = traces[0] if traces else {}
    x_data = first.get("x") or first.get("labels") or []
    y_data = first.get("y") or first.get("values") or []
    series = [
        {
            "name": t.get("name") or built.get("title"),
            "type": t.get("type"),
            "points": len(t.get("x") or t.get("labels") or t.get("y") or []),
        }
        for t in traces
    ]
    return {
        "title": built["title"],
        "chart_type": built["chart_type"],
        "insight": built.get("insight", ""),
        "x_data": x_data[:100] if isinstance(x_data, list) else [],
        "y_data": y_data[:100] if isinstance(y_data, list) else [],
        "series": series,
        "figure": figure,
        "config": {"responsive": True, "displayModeBar": True, "displaylogo": False},
    }


def _infer_requested_chart_type(q_lower: str) -> str | None:
    """Detect explicit chart type requested by the user."""
    if "correlation" in q_lower and ("matrix" in q_lower or "heatmap" in q_lower):
        return "correlation"
    if "correlation" in q_lower and "scatter" not in q_lower:
        return "correlation"
    if "stacked" in q_lower:
        return "stacked_bar"
    if "treemap" in q_lower:
        return "treemap"
    if "waterfall" in q_lower:
        return "waterfall"
    if "funnel" in q_lower:
        return "funnel"
    if "bubble" in q_lower:
        return "bubble"
    if "combo" in q_lower:
        return "combo"
    if "donut" in q_lower:
        return "donut"
    if "pie" in q_lower:
        return "pie"
    if "histogram" in q_lower or "distribution" in q_lower:
        return "histogram"
    if "box" in q_lower or "outlier" in q_lower:
        return "box"
    if "heatmap" in q_lower:
        return "heatmap"
    if "area" in q_lower:
        return "area"
    if "line" in q_lower:
        return "line"
    if "scatter" in q_lower:
        return "scatter"
    if "bar" in q_lower:
        return "bar"
    return None


class VisualizationAgent:
    """Builds Plotly chart configurations strictly from verified dataset & Pandas/NumPy outputs."""

    def _plan_charts_with_groq(
        self,
        question: str,
        df: pd.DataFrame,
        columns_meta: list[dict[str, Any]],
        groq: GroqClientWrapper,
    ) -> list[dict[str, Any]]:
        schema = [
            {"name": c.get("name"), "semantic_type": c.get("semantic_type")}
            for c in columns_meta[:35]
        ] or [{"name": str(c), "semantic_type": "numeric" if pd.api.types.is_numeric_dtype(df[c]) else "categorical"} for c in df.columns[:35]]

        prompt = (
            "You are the Visualization Agent in InsightFlow AI.\n"
            "Given the user's question and dataset columns, return 1 or 2 chart specifications using ONLY exact column names.\n"
            "Supported chart_type values: bar, stacked_bar, line, area, pie, donut, scatter, bubble, "
            "histogram, box, heatmap, correlation, treemap, waterfall, funnel, combo.\n"
            "For count queries (e.g. 'number of feedback entries for each Subject'), set "
            "x_column to the category column (e.g. 'Subject'), y_column to the target/ID column "
            "or null, and aggregation to 'count'.\n"
            "Rules:\n"
            "- For 'correlation heatmap' or 'correlation matrix', use chart_type='correlation' (x_column=null, y_column=null).\n"
            "- For 'histogram' or distribution of one numeric column, use chart_type='histogram' with x_column=<numeric_col>.\n"
            "- For 'pie' or 'donut', use x_column=<category_col>, y_column=<numeric_col_or_null>, aggregation='sum' or 'count'.\n"
            "- For 'line' or 'area' trends, use x_column=<date_or_ordered_col>, y_column=<numeric_col>, aggregation='sum' or 'mean'.\n"
            "- For comparing two numeric columns (e.g., sales vs profit), use chart_type='scatter' with x_column and y_column.\n"
            "Return strictly valid JSON: {\"charts\": [{\"chart_type\": \"...\", \"x_column\": \"...|null\", \"y_column\": \"...|null\", \"group_by\": \"...|null\", \"aggregation\": \"sum|mean|median|count|none\", \"title\": \"...\"}]}"
        )
        res = groq.complete_json(
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"Columns: {json.dumps(schema)}\nQuestion: {question}"},
            ],
            temperature=0.05,
            max_tokens=600,
        )
        return res.get("charts") or []

    def run(
        self,
        question: str,
        df: pd.DataFrame | None,
        analysis_results: list[dict[str, Any]],
        columns_meta: list[dict[str, Any]] | None = None,
        groq: GroqClientWrapper | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        charts: list[dict[str, Any]] = []
        recommendations: list[dict[str, str]] = []
        executed_tools: list[dict[str, Any]] = []
        q_lower = question.lower()
        explicit_type = _infer_requested_chart_type(q_lower)

        # ------------------------------------------------------------------
        # 1. Direct Dataset-Driven Visualization via Groq + viz_engine (10 types)
        # ------------------------------------------------------------------
        if df is not None and groq is not None and groq.is_configured:
            try:
                planned_specs = self._plan_charts_with_groq(
                    question=question,
                    df=df,
                    columns_meta=columns_meta or [],
                    groq=groq,
                )
                for spec in planned_specs[:2]:
                    ctype = (spec.get("chart_type") or explicit_type or "bar").lower().strip()
                    if explicit_type and ctype != explicit_type:
                        ctype = explicit_type
                    if ctype not in SUPPORTED_CHART_TYPES:
                        ctype = "bar"

                    x_col = _resolve_column(df, spec.get("x_column")) if spec.get("x_column") else None
                    y_col = _resolve_column(df, spec.get("y_column")) if spec.get("y_column") else None
                    g_col = _resolve_column(df, spec.get("group_by")) if spec.get("group_by") else None
                    agg = spec.get("aggregation") or "sum"

                    built = build_plotly_visualization(
                        df=df,
                        chart_type=ctype,
                        x_column=x_col,
                        y_column=y_col,
                        group_by=g_col,
                        aggregation=agg,
                        title=spec.get("title"),
                    )
                    charts.append(_extract_chart_metadata(built))
                    executed_tools.append(
                        {
                            "tool": f"viz_engine.{ctype}",
                            "args": {"x_column": x_col, "y_column": y_col, "group_by": g_col, "aggregation": agg},
                            "status": "success",
                            "duration_ms": 0,
                        }
                    )
            except Exception as exc:
                executed_tools.append(
                    {"tool": "viz_engine_planner", "args": {"question": question[:80]}, "status": "warning", "error": str(exc), "duration_ms": 0}
                )

        # ------------------------------------------------------------------
        # 2. Fallback / Complementary Charts from Verified Tool Outputs
        # ------------------------------------------------------------------
        if not charts:
            for res in analysis_results:
                if res.get("error"):
                    continue
                tool = res.get("tool")
                table = res.get("table") or []

                if tool == "aggregate_groupby" and table:
                    g_col = res["group_by"]
                    val_col = [k for k in table[0].keys() if k != g_col][0]
                    xs = [str(r[g_col]) for r in table]
                    ys = [r[val_col] for r in table]
                    if explicit_type in ("pie", "donut") or (("donut" in q_lower or "pie" in q_lower or "share" in q_lower or "proportion" in q_lower) and len(xs) <= 12):
                        chart_type = "donut" if (explicit_type == "donut" or "donut" in q_lower) else "pie"
                        figure = {
                            "data": [
                                {
                                    "labels": xs,
                                    "values": ys,
                                    "type": "pie",
                                    "hole": 0.55 if chart_type == "donut" else 0.0,
                                    "marker": {"colors": ["#D6AE72", "#704477", "#397C60", "#94679B", "#C4944E", "#C65B65"]},
                                }
                            ],
                            "layout": {"title": f"{val_col} Share by {g_col}"},
                        }
                    else:
                        chart_type = "bar"
                        figure = {
                            "data": [{"x": xs, "y": ys, "type": "bar", "name": val_col, "marker": {"color": "#704477"}}],
                            "layout": {"title": f"{val_col} by {g_col}", "xaxis": {"title": g_col}, "yaxis": {"title": val_col}},
                        }
                    top_idx = int(np.argmax([float(y or 0) for y in ys]))
                    charts.append(
                        _extract_chart_metadata(
                            {
                                "title": figure["layout"]["title"],
                                "chart_type": chart_type.title(),
                                "insight": f"Top segment is '{xs[top_idx]}' with {ys[top_idx]}.",
                                "figure": figure,
                            }
                        )
                    )

                elif tool == "analyze_trends" and table:
                    val_col = [k for k in table[0].keys() if k != "period"][0]
                    xs = [r["period"] for r in table]
                    ys = [r[val_col] for r in table]
                    is_area = explicit_type == "area" or ("area" in q_lower and "line" not in q_lower)
                    figure = {
                        "data": [
                            {
                                "x": xs,
                                "y": ys,
                                "type": "scatter",
                                "mode": "lines+markers",
                                "name": val_col,
                                "line": {"color": "#D6AE72", "width": 3, "shape": "spline"},
                                **({"fill": "tozeroy", "fillcolor": "rgba(214, 174, 114, 0.14)"} if is_area else {}),
                            }
                        ],
                        "layout": {
                            "title": f"Trend of {val_col} over Time",
                            "xaxis": {"title": res.get("date_column", "Period")},
                            "yaxis": {"title": val_col},
                        },
                    }
                    pct = res.get("overall_change_pct")
                    insight = f"Overall change across {len(xs)} periods: {pct}%." if pct is not None else f"Plotted {len(xs)} time periods."
                    charts.append(
                        _extract_chart_metadata(
                            {"title": figure["layout"]["title"], "chart_type": "Area" if is_area else "Line", "insight": insight, "figure": figure}
                        )
                    )

                elif tool == "compute_correlation" and table:
                    if df is not None and (explicit_type == "correlation" or "matrix" in q_lower or "heatmap" in q_lower or "correlations" in q_lower):
                        try:
                            corr_built = build_plotly_visualization(df, chart_type="correlation", title="Correlation Matrix")
                            charts.append(_extract_chart_metadata(corr_built))
                        except ValueError:
                            pass
                    first = table[0]
                    ca, cb = first["column_a"], first["column_b"]
                    if df is not None and ca in df.columns and cb in df.columns and len(charts) < 2:
                        built_sc = build_plotly_visualization(df, chart_type="scatter", x_column=ca, y_column=cb, title=f"{cb} vs {ca} (r = {first['pearson_r']})")
                        charts.append(_extract_chart_metadata(built_sc))

                elif tool == "detect_anomalies" and table and df is not None:
                    target_col = table[0]["column"]
                    built_box = build_plotly_visualization(df, chart_type="box", x_column=target_col, y_column=target_col, title=f"Outlier Distribution: {target_col}")
                    charts.append(_extract_chart_metadata(built_box))

                elif tool == "run_ml_prediction" and res.get("charts"):
                    primary = res["charts"].get("primary")
                    if primary:
                        charts.append(
                            _extract_chart_metadata(
                                {
                                    "title": primary["title"],
                                    "chart_type": "ML Evaluation",
                                    "insight": res.get("plain_summary", ""),
                                    "figure": {"data": primary["data"], "layout": primary["layout"]},
                                }
                            )
                        )

                elif tool == "summary_statistics" and table and not charts:
                    num_rows = [r for r in table if "mean" in r and r["mean"] is not None]
                    if num_rows:
                        xs = [r["column"] for r in num_rows[:10]]
                        ys = [r["mean"] for r in num_rows[:10]]
                        figure = {
                            "data": [{"x": xs, "y": ys, "type": "bar", "name": "Mean", "marker": {"color": "#704477"}}],
                            "layout": {"title": "Column Averages Overview", "xaxis": {"title": "Column"}, "yaxis": {"title": "Mean"}},
                        }
                        charts.append(
                            _extract_chart_metadata(
                                {
                                    "title": "Column Averages Overview",
                                    "chart_type": "Bar",
                                    "insight": f"Compared mean values across {len(xs)} numeric columns.",
                                    "figure": figure,
                                }
                            )
                        )

        if df is not None:
            recommendations = [
                {"chart_type": r["chart_type"].title(), "title": r["title"], "reason": r["reason"]}
                for r in recommend_visualizations(df)[:3]
            ]

        dur = int((time.perf_counter() - started) * 1000)
        executed_tools.append(
            {
                "tool": "plotly_chart_builder",
                "args": {"charts_generated": len(charts)},
                "status": "success" if charts else "warning",
                "duration_ms": dur,
            }
        )
        return {
            "agent": "VisualizationAgent",
            "executed_tools": executed_tools,
            "charts": charts[:2],
            "recommendations": recommendations[:3],
            "duration_ms": dur,
        }
