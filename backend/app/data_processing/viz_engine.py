"""Interactive Plotly visualization builder and automatic chart recommender."""

import logging
from typing import Any
import numpy as np
import pandas as pd

from app.data_processing.profiler import _to_json_safe, profile_columns

logger = logging.getLogger(__name__)

SUPPORTED_CHART_TYPES = {
    "bar",
    "stacked_bar",
    "line",
    "area",
    "pie",
    "donut",
    "scatter",
    "bubble",
    "histogram",
    "box",
    "heatmap",
    "correlation",
    "treemap",
    "waterfall",
    "funnel",
    "combo",
    "geo",
}

PALETTE = ["#D6AE72", "#704477", "#397C60", "#94679B", "#C4944E", "#C65B65", "#493155", "#E0BE8B"]


def apply_chart_filter(
    df: pd.DataFrame,
    filter_column: str | None = None,
    filter_operator: str = "eq",
    filter_value: str | None = None,
) -> pd.DataFrame:
    """Filter DataFrame rows cleanly before charting."""
    if not filter_column or filter_column not in df.columns or filter_value is None or str(filter_value).strip() == "":
        return df

    s = df[filter_column]
    op = (filter_operator or "eq").lower().strip()
    val_str = str(filter_value).strip()

    if op == "contains":
        return df[s.astype(str).str.lower().str.contains(val_str.lower(), regex=False, na=False)]
    if op == "eq":
        if pd.api.types.is_numeric_dtype(s):
            try:
                return df[pd.to_numeric(s, errors="coerce") == float(val_str)]
            except ValueError:
                pass
        return df[s.astype(str).str.lower() == val_str.lower()]
    if op in ("gt", "gte", "lt", "lte"):
        num_s = pd.to_numeric(s, errors="coerce")
        num_v = float(val_str)
        if op == "gt":
            return df[num_s > num_v]
        if op == "gte":
            return df[num_s >= num_v]
        if op == "lt":
            return df[num_s < num_v]
        return df[num_s <= num_v]
    return df


def recommend_visualizations(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Automatically recommend meaningful visualizations based on dataset column profiles."""
    profiles = profile_columns(df)
    numeric_cols = [p["name"] for p in profiles if p["semantic_type"] == "numeric"]
    cat_cols = [p["name"] for p in profiles if p["semantic_type"] in ("categorical", "boolean")]
    date_cols = [p["name"] for p in profiles if p["semantic_type"] == "datetime"]

    recs: list[dict[str, Any]] = []

    if date_cols and numeric_cols:
        recs.append(
            {
                "chart_type": "area",
                "x_column": date_cols[0],
                "y_column": numeric_cols[0],
                "aggregation": "sum",
                "title": f"{numeric_cols[0]} Trend Over {date_cols[0]}",
                "reason": "Shows trajectory and cumulative momentum across time.",
            }
        )
    if cat_cols and numeric_cols:
        recs.append(
            {
                "chart_type": "bar",
                "x_column": cat_cols[0],
                "y_column": numeric_cols[0],
                "aggregation": "sum",
                "title": f"{numeric_cols[0]} by {cat_cols[0]}",
                "reason": "Compares performance across categorical segments.",
            }
        )
        recs.append(
            {
                "chart_type": "donut",
                "x_column": cat_cols[0],
                "y_column": numeric_cols[0],
                "aggregation": "sum",
                "title": f"{numeric_cols[0]} Share by {cat_cols[0]}",
                "reason": "Highlights proportional contribution of top categories.",
            }
        )
    if len(numeric_cols) >= 2:
        recs.append(
            {
                "chart_type": "scatter",
                "x_column": numeric_cols[0],
                "y_column": numeric_cols[1],
                "aggregation": "none",
                "title": f"{numeric_cols[1]} vs {numeric_cols[0]}",
                "reason": "Reveals relationships, clusters, and outliers between numeric features.",
            }
        )
        recs.append(
            {
                "chart_type": "correlation",
                "x_column": numeric_cols[0],
                "y_column": numeric_cols[1],
                "aggregation": "none",
                "title": "Numeric Correlation Matrix",
                "reason": "Quantifies pairwise Pearson correlations across all numeric columns.",
            }
        )
    if numeric_cols:
        recs.append(
            {
                "chart_type": "box",
                "x_column": cat_cols[0] if cat_cols else numeric_cols[0],
                "y_column": numeric_cols[0],
                "aggregation": "none",
                "title": f"Distribution & Outliers: {numeric_cols[0]}",
                "reason": "Identifies quartiles, spread, and statistical outliers.",
            }
        )
        recs.append(
            {
                "chart_type": "histogram",
                "x_column": numeric_cols[0],
                "y_column": None,
                "aggregation": "none",
                "title": f"Frequency Distribution of {numeric_cols[0]}",
                "reason": "Shows value density and skewness.",
            }
        )
    if len(cat_cols) >= 2 and numeric_cols:
        recs.append(
            {
                "chart_type": "heatmap",
                "x_column": cat_cols[0],
                "y_column": cat_cols[1],
                "group_by": numeric_cols[0],
                "aggregation": "mean",
                "title": f"{numeric_cols[0]} Heatmap ({cat_cols[0]} × {cat_cols[1]})",
                "reason": "Visualizes two-dimensional segment intensity.",
            }
        )

    return recs[:8]


def build_plotly_visualization(
    df: pd.DataFrame,
    chart_type: str,
    x_column: str | None = None,
    y_column: str | None = None,
    group_by: str | None = None,
    aggregation: str = "mean",
    title: str | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
    filter_column: str | None = None,
    filter_operator: str = "eq",
    filter_value: str | None = None,
) -> dict[str, Any]:
    """Build a Plotly figure + insight + exportable data table for all 10 supported chart types."""
    chart = chart_type.lower().strip()
    if chart not in SUPPORTED_CHART_TYPES:
        raise ValueError(f"Unsupported chart type '{chart_type}'.")

    working = apply_chart_filter(df, filter_column, filter_operator, filter_value)
    if working.empty:
        raise ValueError("No rows match the selected filter.")

    data: list[dict[str, Any]] = []
    layout: dict[str, Any] = {}
    insight = ""
    export_data: list[dict[str, Any]] = []

    if chart == "correlation":
        num_df = working.select_dtypes(include=[np.number]).replace([np.inf, -np.inf], np.nan)
        if num_df.shape[1] < 2:
            raise ValueError("Correlation matrix requires at least 2 numeric columns.")
        corr = num_df.corr().round(3)
        cols = [str(c) for c in corr.columns.tolist()]
        z_vals = [[_to_json_safe(corr.iloc[i, j]) for j in range(len(cols))] for i in range(len(cols))]
        data = [
            {
                "z": z_vals,
                "x": cols,
                "y": cols,
                "type": "heatmap",
                "colorscale": "Viridis",
                "zmin": -1,
                "zmax": 1,
                "text": z_vals,
                "texttemplate": "%{text}",
                "hovertemplate": "%{x} vs %{y}: r = %{z}<extra></extra>",
            }
        ]
        resolved_title = title or "Correlation Matrix"
        layout = {"title": resolved_title}
        # Find strongest non-diagonal pair
        best_pair = None
        best_r = 0.0
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                r_val = float(corr.iloc[i, j]) if pd.notna(corr.iloc[i, j]) else 0.0
                if abs(r_val) >= abs(best_r):
                    best_r = r_val
                    best_pair = (cols[i], cols[j])
        insight = (
            f"Strongest correlation: '{best_pair[0]}' & '{best_pair[1]}' (r = {best_r:.3f})."
            if best_pair
            else "Computed pairwise Pearson correlation matrix."
        )
        export_data = [{"column": cols[i], **{cols[j]: z_vals[i][j] for j in range(len(cols))}} for i in range(len(cols))]
        return {"title": resolved_title, "chart_type": "Correlation", "insight": insight, "figure": {"data": data, "layout": layout}, "export_data": export_data}

    if not x_column or x_column not in working.columns:
        raise ValueError(f"Column '{x_column}' not found in dataset.")
    if y_column and y_column not in working.columns:
        raise ValueError(f"Column '{y_column}' not found in dataset.")
    if group_by and group_by not in working.columns:
        raise ValueError(f"Grouping column '{group_by}' not found in dataset.")

    resolved_title = title or f"{chart.title()}: {x_column}" + (f" vs {y_column}" if y_column else "")

    if chart == "histogram":
        vals = pd.to_numeric(working[x_column], errors="coerce").dropna()
        if vals.empty:
            raise ValueError(f"Column '{x_column}' has no numeric values for a histogram.")
        data = [{"x": vals.head(10000).tolist(), "type": "histogram", "name": x_column, "marker": {"color": PALETTE[0]}}]
        layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or "Count"}}
        insight = f"Distribution of '{x_column}' across {len(vals):,} values (mean {vals.mean():.2f}, median {vals.median():.2f})."
        counts, edges = np.histogram(vals, bins=15)
        export_data = [
            {"bin_start": round(float(edges[i]), 4), "bin_end": round(float(edges[i + 1]), 4), "count": int(counts[i])}
            for i in range(len(counts))
        ]

    elif chart == "box":
        target_y = y_column or x_column
        num_vals = pd.to_numeric(working[target_y], errors="coerce")
        if num_vals.dropna().empty:
            raise ValueError(f"Column '{target_y}' has no numeric values for a box plot.")
        if y_column and x_column != y_column:
            top_cats = working[x_column].dropna().astype(str).value_counts().head(10).index.tolist()
            for idx, cat in enumerate(top_cats):
                sub_vals = pd.to_numeric(working[working[x_column].astype(str) == cat][target_y], errors="coerce").dropna().tolist()
                data.append({"y": sub_vals[:3000], "type": "box", "name": cat, "marker": {"color": PALETTE[idx % len(PALETTE)]}})
            layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or target_y}}
        else:
            data = [{"y": num_vals.dropna().head(5000).tolist(), "type": "box", "name": target_y, "marker": {"color": PALETTE[1]}}]
            layout = {"title": resolved_title, "yaxis": {"title": y_label or target_y}}
        insight = f"Spread & IQR outlier profile for '{target_y}' (median {num_vals.median():.2f})."
        export_data = [{"metric": target_y, "min": _to_json_safe(num_vals.min()), "q25": _to_json_safe(num_vals.quantile(0.25)), "median": _to_json_safe(num_vals.median()), "q75": _to_json_safe(num_vals.quantile(0.75)), "max": _to_json_safe(num_vals.max())}]

    elif chart == "scatter":
        if not y_column:
            raise ValueError("Scatter plot requires both X and Y columns.")
        cols_needed = [x_column, y_column] + ([group_by] if group_by else [])
        sample = working[cols_needed].dropna().head(2000)
        if group_by:
            for idx, (g_val, grp) in enumerate(sample.groupby(group_by)):
                data.append(
                    {
                        "x": grp[x_column].tolist(),
                        "y": pd.to_numeric(grp[y_column], errors="coerce").tolist(),
                        "type": "scatter",
                        "mode": "markers",
                        "name": str(g_val),
                        "marker": {"color": PALETTE[idx % len(PALETTE)], "size": 7, "opacity": 0.78},
                    }
                )
        else:
            data = [
                {
                    "x": sample[x_column].tolist(),
                    "y": pd.to_numeric(sample[y_column], errors="coerce").tolist(),
                    "type": "scatter",
                    "mode": "markers",
                    "name": f"{y_column} vs {x_column}",
                    "marker": {"color": PALETTE[1], "size": 7, "opacity": 0.78},
                }
            ]
        layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or y_column}}
        insight = f"Plotted {len(sample):,} points comparing '{x_column}' and '{y_column}'."
        export_data = sample.head(500).to_dict(orient="records")

    elif chart in ("pie", "donut", "treemap", "funnel"):
        hole = 0.55 if chart == "donut" else 0.0
        if y_column and aggregation != "none" and y_column != x_column:
            if aggregation == "count":
                grouped = working.dropna(subset=[x_column, y_column]).groupby(x_column)[y_column].count().sort_values(ascending=False).head(15)
                labels = [str(k) for k in grouped.index.tolist()]
                values = [int(v) for v in grouped.values.tolist()]
            else:
                tmp = working[[x_column, y_column]].copy()
                tmp[y_column] = pd.to_numeric(tmp[y_column], errors="coerce")
                valid = tmp.dropna()
                if valid.empty:
                    counts = working[x_column].dropna().astype(str).value_counts().head(15)
                    labels = counts.index.tolist()
                    values = [int(v) for v in counts.values]
                else:
                    grouped = getattr(valid.groupby(x_column)[y_column], aggregation)().sort_values(ascending=False).head(15)
                    labels = [str(k) for k in grouped.index.tolist()]
                    values = [round(float(v), 4) for v in grouped.values.tolist()]
        else:
            counts = working[x_column].dropna().astype(str).value_counts().head(15)
            labels = counts.index.tolist()
            values = [int(v) for v in counts.values]

        if chart == "treemap":
            data = [{"type": "treemap", "labels": labels, "parents": [""] * len(labels), "values": values, "textinfo": "label+value+percent root", "marker": {"colors": PALETTE}}]
        elif chart == "funnel":
            data = [{"type": "funnel", "y": labels, "x": values, "textinfo": "value+percent initial", "marker": {"color": PALETTE[: len(labels)]}}]
        else:
            data = [{"labels": labels, "values": values, "type": "pie", "hole": hole, "marker": {"colors": PALETTE}}]
        layout = {"title": resolved_title}
        insight = f"Top share: '{labels[0]}' ({values[0]:,})." if labels else "Category breakdown."
        export_data = [{"category": l, "value": v} for l, v in zip(labels, values)]

    elif chart == "bubble":
        if not y_column:
            raise ValueError("Bubble chart requires X and Y columns.")
        size_col = group_by or y_column
        cols_needed = list(dict.fromkeys([x_column, y_column, size_col]))
        sample = working[cols_needed].dropna().head(600)
        sizes_raw = pd.to_numeric(sample[size_col], errors="coerce").fillna(10).abs()
        max_s = float(sizes_raw.max()) if not sizes_raw.empty and float(sizes_raw.max()) > 0 else 1.0
        marker_sizes = [max(8.0, min(42.0, (float(v) / max_s) * 40.0)) for v in sizes_raw]
        data = [
            {
                "x": sample[x_column].tolist(),
                "y": pd.to_numeric(sample[y_column], errors="coerce").tolist(),
                "type": "scatter",
                "mode": "markers",
                "name": f"{y_column} vs {x_column} (size: {size_col})",
                "marker": {"size": marker_sizes, "color": PALETTE[0], "opacity": 0.72},
            }
        ]
        layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or y_column}}
        insight = f"Bubble chart comparing '{x_column}', '{y_column}', and bubble size '{size_col}'."
        export_data = sample.head(300).to_dict(orient="records")

    elif chart == "waterfall":
        if y_column and aggregation != "none":
            tmp = working[[x_column, y_column]].copy()
            tmp[y_column] = pd.to_numeric(tmp[y_column], errors="coerce")
            valid = tmp.dropna()
            grouped = getattr(valid.groupby(x_column)[y_column], aggregation if aggregation in ("sum", "mean") else "sum")().head(15)
            xs = [str(k) for k in grouped.index.tolist()]
            ys = [round(float(v), 4) for v in grouped.values.tolist()]
        else:
            counts = working[x_column].dropna().astype(str).value_counts().head(15)
            xs = counts.index.tolist()
            ys = [int(v) for v in counts.values]
        data = [
            {
                "type": "waterfall",
                "x": xs + ["Total"],
                "y": ys + [sum(ys)],
                "measure": ["relative"] * len(xs) + ["total"],
                "increasing": {"marker": {"color": "#397C60"}},
                "decreasing": {"marker": {"color": "#C65B65"}},
                "totals": {"marker": {"color": "#D6AE72"}},
            }
        ]
        layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or (y_column or "Count")}}
        insight = f"Cumulative waterfall contribution totaling {sum(ys):,.2f}."
        export_data = [{x_column: x, "value": y} for x, y in zip(xs, ys)]

    elif chart == "geo":
        if not x_column:
            raise ValueError("Geographic chart requires a location/country X column.")
        if y_column and aggregation != "none" and y_column != x_column:
            tmp = working[[x_column, y_column]].copy()
            tmp[y_column] = pd.to_numeric(tmp[y_column], errors="coerce")
            valid = tmp.dropna()
            agg_fn = aggregation if aggregation in ("sum", "mean", "median", "count", "min", "max") else "sum"
            if valid.empty or agg_fn == "count":
                grouped = working.dropna(subset=[x_column]).groupby(x_column)[y_column].count()
            else:
                grouped = getattr(valid.groupby(x_column)[y_column], agg_fn)()
            locs = [str(k) for k in grouped.index.tolist()]
            vals = [round(float(v), 4) for v in grouped.values.tolist()]
            metric_label = f"{agg_fn}({y_column})"
        else:
            counts = working[x_column].dropna().astype(str).value_counts()
            locs = counts.index.tolist()
            vals = [int(v) for v in counts.values]
            metric_label = "Count"
        loc_mode = "ISO-3" if locs and all(len(x) == 3 and x.isalpha() and x.isupper() for x in locs[:10]) else "country names"
        data = [
            {
                "type": "choropleth",
                "locations": locs,
                "locationmode": loc_mode,
                "z": vals,
                "text": locs,
                "colorscale": [[0, "#F6F0E8"], [0.5, "#704477"], [1, "#D6AE72"]],
                "colorbar": {"title": metric_label},
            }
        ]
        layout = {
            "title": resolved_title,
            "geo": {"showframe": False, "showcoastlines": True, "projection": {"type": "natural earth"}, "bgcolor": "rgba(0,0,0,0)"},
        }
        if locs:
            top_idx = int(np.argmax(vals))
            insight = f"Geographic leader: '{locs[top_idx]}' ({vals[top_idx]:,})."
        export_data = [{x_column: l, metric_label: v} for l, v in zip(locs, vals)]

    elif chart == "heatmap":
        if not y_column:
            raise ValueError("Heatmap requires both X and Y columns.")
        metric = group_by
        if metric and metric in working.columns:
            tmp = working[[x_column, y_column, metric]].copy()
            tmp[metric] = pd.to_numeric(tmp[metric], errors="coerce")
            agg_fn = aggregation if aggregation in ("sum", "mean", "median", "count", "min", "max") else "mean"
            piv = tmp.pivot_table(index=y_column, columns=x_column, values=metric, aggfunc=agg_fn, fill_value=0)
        else:
            piv = pd.crosstab(working[y_column], working[x_column])
        piv = piv.iloc[:20, :20]
        xs = [str(c) for c in piv.columns.tolist()]
        ys = [str(i) for i in piv.index.tolist()]
        zs = [[_to_json_safe(piv.iloc[r, c]) for c in range(len(xs))] for r in range(len(ys))]
        data = [{"z": zs, "x": xs, "y": ys, "type": "heatmap", "colorscale": "Purples"}]
        layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or y_column}}
        insight = f"2D heatmap across {len(xs)} '{x_column}' × {len(ys)} '{y_column}' buckets."
        export_data = [{y_column: ys[r], **{xs[c]: zs[r][c] for c in range(len(xs))}} for r in range(len(ys))]

    else:
        # bar, stacked_bar, line, area, combo
        agg_fn = aggregation if aggregation in ("sum", "mean", "median", "count", "min", "max") else "mean"
        if group_by and group_by != x_column and y_column:
            tmp = working[[x_column, group_by, y_column]].copy()
            if agg_fn == "count":
                piv = tmp.dropna(subset=[x_column, group_by, y_column]).pivot_table(
                    index=x_column, columns=group_by, values=y_column, aggfunc="count", fill_value=0
                ).head(25)
            else:
                tmp[y_column] = pd.to_numeric(tmp[y_column], errors="coerce")
                piv = tmp.pivot_table(index=x_column, columns=group_by, values=y_column, aggfunc=agg_fn, fill_value=0).head(25)
            xs = [str(i) for i in piv.index.tolist()]
            for idx, col_g in enumerate(list(piv.columns)[:8]):
                ys = [round(float(v), 4) for v in piv[col_g].tolist()]
                if chart in ("line", "area"):
                    data.append(
                        {
                            "x": xs,
                            "y": ys,
                            "type": "scatter",
                            "mode": "lines+markers",
                            "name": str(col_g),
                            "line": {"color": PALETTE[idx % len(PALETTE)], "width": 2.5, "shape": "spline"},
                            **({"fill": "tozeroy"} if chart == "area" else {}),
                        }
                    )
                else:
                    data.append({"x": xs, "y": ys, "type": "bar", "name": str(col_g), "marker": {"color": PALETTE[idx % len(PALETTE)]}})
            barmode = "stack" if chart == "stacked_bar" else "group"
            layout = {"title": resolved_title, "barmode": barmode, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or f"{agg_fn}({y_column})"}}
            insight = f"Grouped {chart} chart of {y_column} across {x_column} by {group_by}."
            export_data = [{x_column: xs[r], **{str(c): _to_json_safe(piv[c].iloc[r]) for c in list(piv.columns)[:8]}} for r in range(len(xs))]
        elif chart == "combo" and y_column and group_by and group_by != y_column:
            tmp = working[[x_column, y_column, group_by]].copy()
            tmp[y_column] = pd.to_numeric(tmp[y_column], errors="coerce")
            tmp[group_by] = pd.to_numeric(tmp[group_by], errors="coerce")
            grp = tmp.dropna().groupby(x_column)[[y_column, group_by]].sum().head(25)
            xs = [str(k) for k in grp.index.tolist()]
            ys_bar = [round(float(v), 4) for v in grp[y_column].tolist()]
            ys_line = [round(float(v), 4) for v in grp[group_by].tolist()]
            data = [
                {"x": xs, "y": ys_bar, "type": "bar", "name": y_column, "marker": {"color": PALETTE[1]}},
                {"x": xs, "y": ys_line, "type": "scatter", "mode": "lines+markers", "name": group_by, "line": {"color": PALETTE[0], "width": 3}},
            ]
            layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or f"{y_column} / {group_by}"}}
            insight = f"Combo chart comparing {y_column} (bars) and {group_by} (line) across {x_column}."
            export_data = [{x_column: x, y_column: b, group_by: l} for x, b, l in zip(xs, ys_bar, ys_line)]
        else:
            if y_column and aggregation != "none" and y_column != x_column:
                if agg_fn == "count":
                    # Count non-null entries safely for text, categorical, or numeric columns
                    grouped = working.dropna(subset=[x_column, y_column]).groupby(x_column)[y_column].count()
                    grouped = grouped.sort_values(ascending=False).head(30) if chart in ("bar", "stacked_bar") else grouped.head(100)
                    xs = [str(k) for k in grouped.index.tolist()]
                    ys = [int(v) for v in grouped.values.tolist()]
                    y_name = f"count({y_column})"
                else:
                    tmp = working[[x_column, y_column]].copy()
                    tmp[y_column] = pd.to_numeric(tmp[y_column], errors="coerce")
                    valid = tmp.dropna()
                    if valid.empty:
                        # Fallback to categorical count when target y_column is non-numeric text
                        counts = working.dropna(subset=[x_column, y_column]).groupby(x_column)[y_column].count().sort_values(ascending=False).head(30)
                        xs = [str(k) for k in counts.index.tolist()]
                        ys = [int(v) for v in counts.values.tolist()]
                        y_name = f"count({y_column})"
                    else:
                        grouped = getattr(valid.groupby(x_column)[y_column], agg_fn)()
                        grouped = grouped.sort_values(ascending=False).head(30) if chart in ("bar", "stacked_bar") else grouped.head(100)
                        xs = [str(k) for k in grouped.index.tolist()]
                        ys = [round(float(v), 4) for v in grouped.values.tolist()]
                        y_name = f"{agg_fn}({y_column})"
            else:
                counts = working[x_column].dropna().astype(str).value_counts().head(30)
                xs = counts.index.tolist()
                ys = [int(v) for v in counts.values]
                y_name = "Count"

            if chart in ("line", "area"):
                data = [
                    {
                        "x": xs,
                        "y": ys,
                        "type": "scatter",
                        "mode": "lines+markers",
                        "name": y_name,
                        "line": {"color": PALETTE[0], "width": 3, "shape": "spline"},
                        **({"fill": "tozeroy", "fillcolor": "rgba(214, 174, 114, 0.14)"} if chart == "area" else {}),
                    }
                ]
            else:
                data = [{"x": xs, "y": ys, "type": "bar", "name": y_name, "marker": {"color": PALETTE[1]}}]
            layout = {"title": resolved_title, "xaxis": {"title": x_label or x_column}, "yaxis": {"title": y_label or y_name}}
            if xs:
                top_idx = int(np.argmax(ys))
                insight = f"Peak value at '{xs[top_idx]}' ({ys[top_idx]:,})."
            export_data = [{x_column: x, y_name: y} for x, y in zip(xs, ys)]

    logger.info(
        "viz_engine built %s chart '%s': traces=%d, first_x=%s, first_y=%s",
        chart,
        resolved_title,
        len(data),
        (data[0].get("x") or data[0].get("labels") or [])[:5] if data else [],
        (data[0].get("y") or data[0].get("values") or [])[:5] if data else [],
    )

    return {
        "title": resolved_title,
        "chart_type": chart.replace("_", " ").title(),
        "insight": insight,
        "figure": {"data": data, "layout": layout},
        "export_data": export_data,
    }


def _format_kpi_number(val: float) -> str:
    abs_v = abs(val)
    if abs_v >= 1_000_000:
        return f"{val / 1_000_000:,.2f}M"
    if abs_v >= 10_000:
        return f"{val:,.0f}"
    if float(val).is_integer():
        return f"{int(val):,}"
    return f"{val:,.2f}"


def generate_auto_dashboard(df: pd.DataFrame, dataset_name: str = "Dataset") -> dict[str, Any]:
    """Automatically compute dataset-specific KPIs, multiple Plotly charts, and real insights."""
    if df is None or df.empty or len(df.columns) == 0:
        return {
            "dataset_name": dataset_name,
            "row_count": 0,
            "column_count": 0,
            "kpis": [
                {"label": "Total Records", "value": "0", "subtext": "Empty dataset"},
                {"label": "Total Columns", "value": str(len(df.columns) if df is not None else 0), "subtext": "Schema columns"},
                {"label": "Missing Values", "value": "0", "subtext": "No rows available"},
            ],
            "charts": [],
            "insights": ["The selected dataset has no rows to visualize. Upload a non-empty CSV or Excel file."],
            "column_summary": {"numeric": [], "categorical": [], "datetime": [], "geographic": []},
        }

    row_count = int(len(df))
    col_count = int(len(df.columns))
    missing_total = int(df.isna().sum().sum())
    total_cells = max(1, row_count * col_count)
    completeness = ((total_cells - missing_total) / total_cells) * 100.0

    profiles = profile_columns(df)
    numeric_cols = [p["name"] for p in profiles if p["semantic_type"] == "numeric"]
    cat_cols = [p["name"] for p in profiles if p["semantic_type"] in ("categorical", "boolean")]
    date_cols = [p["name"] for p in profiles if p["semantic_type"] == "datetime"]

    # Prefer non-ID numeric columns for aggregations and KPIs
    metric_cols = [c for c in numeric_cols if not any(tok in c.lower() for tok in ("id", "index", "code", "zip"))]
    if not metric_cols:
        metric_cols = list(numeric_cols)

    # Detect geographic columns (e.g., country, nation, iso, state)
    geo_cols = [
        c
        for c in cat_cols
        if any(tok in c.lower() for tok in ("country", "nation", "iso", "country_code"))
    ]

    # 1. Dataset-specific KPIs
    kpis: list[dict[str, str]] = [
        {"label": "Total Records", "value": f"{row_count:,}", "subtext": f"Across {col_count} columns"},
        {
            "label": "Missing Values",
            "value": f"{missing_total:,}",
            "subtext": f"{completeness:.1f}% data completeness",
        },
    ]

    # Domain-specific revenue / sales / profit KPIs when matching columns exist
    added_kpi_cols: set[str] = set()
    for col in metric_cols:
        low = col.lower()
        if any(tok in low for tok in ("revenue", "sales", "amount", "income", "gmv", "turnover")):
            series = pd.to_numeric(df[col], errors="coerce").dropna()
            if not series.empty:
                kpis.append(
                    {
                        "label": f"Total {col}",
                        "value": _format_kpi_number(float(series.sum())),
                        "subtext": f"Avg {_format_kpi_number(float(series.mean()))} per record",
                    }
                )
                added_kpi_cols.add(col)
                break

    for col in metric_cols:
        low = col.lower()
        if col not in added_kpi_cols and any(tok in low for tok in ("profit", "margin", "net", "ebitda")):
            series = pd.to_numeric(df[col], errors="coerce").dropna()
            if not series.empty:
                kpis.append(
                    {
                        "label": f"Total {col}",
                        "value": _format_kpi_number(float(series.sum())),
                        "subtext": f"Avg {_format_kpi_number(float(series.mean()))} per record",
                    }
                )
                added_kpi_cols.add(col)
                break

    for col in metric_cols:
        if len(kpis) >= 5:
            break
        if col in added_kpi_cols:
            continue
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if not series.empty:
            kpis.append(
                {
                    "label": f"Average {col}",
                    "value": _format_kpi_number(float(series.mean())),
                    "subtext": f"Min {_format_kpi_number(float(series.min()))} · Max {_format_kpi_number(float(series.max()))}",
                }
            )
            added_kpi_cols.add(col)

    if not metric_cols and cat_cols:
        top_cat = cat_cols[0]
        vc = df[top_cat].dropna().astype(str).value_counts()
        kpis.append(
            {
                "label": f"Unique {top_cat}",
                "value": f"{int(vc.shape[0]):,}",
                "subtext": f"Top: {vc.index[0]} ({int(vc.iloc[0]):,})" if not vc.empty else "No values",
            }
        )
        if len(cat_cols) > 1:
            sec_cat = cat_cols[1]
            kpis.append(
                {
                    "label": f"Unique {sec_cat}",
                    "value": f"{int(df[sec_cat].dropna().nunique()):,}",
                    "subtext": "Distinct categories",
                }
            )

    # 2. Automatic multi-chart selection
    specs: list[dict[str, Any]] = []
    if date_cols and metric_cols:
        specs.append(
            {
                "chart_type": "area",
                "x_column": date_cols[0],
                "y_column": metric_cols[0],
                "aggregation": "sum",
                "title": f"{metric_cols[0]} Trend Over {date_cols[0]}",
            }
        )
    if geo_cols:
        specs.append(
            {
                "chart_type": "geo",
                "x_column": geo_cols[0],
                "y_column": metric_cols[0] if metric_cols else None,
                "aggregation": "sum" if metric_cols else "count",
                "title": f"{metric_cols[0]} by {geo_cols[0]}" if metric_cols else f"Records by {geo_cols[0]}",
            }
        )
    if cat_cols and metric_cols:
        specs.append(
            {
                "chart_type": "bar",
                "x_column": cat_cols[0],
                "y_column": metric_cols[0],
                "aggregation": "sum",
                "title": f"{metric_cols[0]} by {cat_cols[0]}",
            }
        )
        if df[cat_cols[0]].dropna().nunique() <= 12:
            specs.append(
                {
                    "chart_type": "donut",
                    "x_column": cat_cols[0],
                    "y_column": metric_cols[0],
                    "aggregation": "sum",
                    "title": f"{metric_cols[0]} Share by {cat_cols[0]}",
                }
            )
        if len(cat_cols) >= 2:
            specs.append(
                {
                    "chart_type": "stacked_bar",
                    "x_column": cat_cols[0],
                    "y_column": metric_cols[0],
                    "group_by": cat_cols[1],
                    "aggregation": "sum",
                    "title": f"{metric_cols[0]} by {cat_cols[0]} & {cat_cols[1]}",
                }
            )
    elif cat_cols and not metric_cols:
        # Categorical-only dataset
        for c_col in cat_cols[:2]:
            specs.append(
                {
                    "chart_type": "bar",
                    "x_column": c_col,
                    "y_column": None,
                    "aggregation": "count",
                    "title": f"Record Count by {c_col}",
                }
            )
        if df[cat_cols[0]].dropna().nunique() <= 12:
            specs.append(
                {
                    "chart_type": "donut",
                    "x_column": cat_cols[0],
                    "y_column": None,
                    "aggregation": "count",
                    "title": f"Proportion of {cat_cols[0]}",
                }
            )
        if len(cat_cols) >= 2:
            specs.append(
                {
                    "chart_type": "heatmap",
                    "x_column": cat_cols[0],
                    "y_column": cat_cols[1],
                    "aggregation": "count",
                    "title": f"{cat_cols[0]} × {cat_cols[1]} Cross-Tab",
                }
            )

    if len(metric_cols) >= 2:
        specs.append(
            {
                "chart_type": "scatter",
                "x_column": metric_cols[0],
                "y_column": metric_cols[1],
                "aggregation": "none",
                "title": f"{metric_cols[1]} vs {metric_cols[0]}",
            }
        )
        specs.append(
            {
                "chart_type": "correlation",
                "x_column": None,
                "y_column": None,
                "aggregation": "none",
                "title": "Numeric Correlation Heatmap",
            }
        )

    if metric_cols:
        specs.append(
            {
                "chart_type": "histogram",
                "x_column": metric_cols[0],
                "y_column": None,
                "aggregation": "none",
                "title": f"Distribution of {metric_cols[0]}",
            }
        )
        if cat_cols:
            specs.append(
                {
                    "chart_type": "box",
                    "x_column": cat_cols[0],
                    "y_column": metric_cols[0],
                    "aggregation": "none",
                    "title": f"{metric_cols[0]} Spread by {cat_cols[0]}",
                }
            )

    charts: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str | None, str | None]] = set()
    for idx, sp in enumerate(specs):
        if len(charts) >= 6:
            break
        key = (sp["chart_type"], sp.get("x_column"), sp.get("y_column"))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        try:
            built = build_plotly_visualization(
                df=df,
                chart_type=sp["chart_type"],
                x_column=sp.get("x_column"),
                y_column=sp.get("y_column"),
                group_by=sp.get("group_by"),
                aggregation=sp.get("aggregation", "mean"),
                title=sp.get("title"),
            )
            if built.get("figure", {}).get("data"):
                built["id"] = f"auto-{idx}-{sp['chart_type']}"
                charts.append(built)
        except Exception as exc:
            logger.debug("Skipping auto-dashboard chart %s: %s", sp, exc)

    # 3. Data-driven insights
    insights: list[str] = []
    insights.append(
        f"Dataset '{dataset_name}' contains {row_count:,} records across {col_count} columns "
        f"({len(numeric_cols)} numeric, {len(cat_cols)} categorical, {len(date_cols)} datetime)."
    )

    if missing_total > 0:
        missing_by_col = df.isna().sum()
        top_miss = missing_by_col[missing_by_col > 0].sort_values(ascending=False).head(3)
        miss_desc = ", ".join(f"{c} ({int(v):,})" for c, v in top_miss.items())
        insights.append(f"Detected {missing_total:,} missing values ({100.0 - completeness:.1f}%). Most affected: {miss_desc}.")

    if metric_cols:
        primary = metric_cols[0]
        s = pd.to_numeric(df[primary], errors="coerce").dropna()
        if not s.empty:
            insights.append(
                f"{primary} ranges from {_format_kpi_number(float(s.min()))} to {_format_kpi_number(float(s.max()))} "
                f"with an average of {_format_kpi_number(float(s.mean()))} (median {_format_kpi_number(float(s.median()))})."
            )
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            iqr = q3 - q1
            if iqr > 0:
                outliers = int(((s < (q1 - 1.5 * iqr)) | (s > (q3 + 1.5 * iqr))).sum())
                if outliers > 0:
                    insights.append(f"Potential anomalies: {outliers:,} statistical outlier(s) detected in {primary} via IQR.")

    if cat_cols:
        c0 = cat_cols[0]
        if metric_cols:
            m0 = metric_cols[0]
            tmp = df[[c0, m0]].copy()
            tmp[m0] = pd.to_numeric(tmp[m0], errors="coerce")
            grp = tmp.dropna().groupby(c0)[m0].sum().sort_values(ascending=False)
            if len(grp) >= 2 and float(grp.sum()) != 0:
                top_share = (float(grp.iloc[0]) / float(grp.sum())) * 100.0
                insights.append(
                    f"Top {c0} segment is '{grp.index[0]}' ({_format_kpi_number(float(grp.iloc[0]))}, {top_share:.1f}% of total {m0}), "
                    f"while '{grp.index[-1]}' is lowest ({_format_kpi_number(float(grp.iloc[-1]))})."
                )
        else:
            vc = df[c0].dropna().astype(str).value_counts()
            if not vc.empty:
                insights.append(
                    f"Most frequent {c0} is '{vc.index[0]}' with {int(vc.iloc[0]):,} records "
                    f"({(int(vc.iloc[0]) / max(1, row_count)) * 100:.1f}%)."
                )

    if len(metric_cols) >= 2:
        corr = df[metric_cols[:8]].apply(pd.to_numeric, errors="coerce").corr().abs()
        corr_mat = corr.to_numpy(copy=True)
        np.fill_diagonal(corr_mat, 0.0)
        corr = pd.DataFrame(corr_mat, index=corr.index, columns=corr.columns)
        if not corr.empty:
            max_pair = corr.stack().idxmax()
            max_val = float(df[list(max_pair)].apply(pd.to_numeric, errors="coerce").corr().iloc[0, 1])
            if abs(max_val) >= 0.3:
                direction = "positive" if max_val > 0 else "negative"
                insights.append(
                    f"Strongest correlation: {max_pair[0]} and {max_pair[1]} show a {direction} correlation (r = {max_val:.2f})."
                )

    return {
        "dataset_name": dataset_name,
        "row_count": row_count,
        "column_count": col_count,
        "kpis": kpis,
        "charts": charts,
        "insights": insights,
        "column_summary": {
            "numeric": numeric_cols,
            "categorical": cat_cols,
            "datetime": date_cols,
            "geographic": geo_cols,
        },
    }
