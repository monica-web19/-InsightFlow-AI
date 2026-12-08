"""Scikit-learn machine learning engine supporting Classification, Regression, Clustering, and Model Comparison."""

from typing import Any
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

try:
    from xgboost import XGBClassifier, XGBRegressor  # type: ignore
    XGBOOST_AVAILABLE = True
except Exception:
    XGBOOST_AVAILABLE = False

CLASSIFICATION_ALGORITHMS = {
    "logistic_regression": ("Logistic Regression", lambda: LogisticRegression(max_iter=1000, random_state=42)),
    "decision_tree": ("Decision Tree", lambda: DecisionTreeClassifier(max_depth=10, random_state=42)),
    "random_forest": ("Random Forest", lambda: RandomForestClassifier(n_estimators=80, max_depth=12, random_state=42, n_jobs=-1)),
    "knn": ("K-Nearest Neighbors", lambda: KNeighborsClassifier(n_neighbors=5)),
    "svm": ("Support Vector Machine", lambda: SVC(kernel="rbf", C=1.0, random_state=42)),
}

REGRESSION_ALGORITHMS = {
    "linear_regression": ("Linear Regression", lambda: LinearRegression()),
    "decision_tree": ("Decision Tree Regressor", lambda: DecisionTreeRegressor(max_depth=10, random_state=42)),
    "random_forest": ("Random Forest Regressor", lambda: RandomForestRegressor(n_estimators=80, max_depth=12, random_state=42, n_jobs=-1)),
    "knn": ("K-Nearest Neighbors Regressor", lambda: KNeighborsRegressor(n_neighbors=5)),
}

if XGBOOST_AVAILABLE:
    CLASSIFICATION_ALGORITHMS["xgboost"] = (
        "XGBoost Classifier",
        lambda: XGBClassifier(n_estimators=80, max_depth=6, learning_rate=0.1, random_state=42, eval_metric="logloss"),
    )
    REGRESSION_ALGORITHMS["xgboost"] = (
        "XGBoost Regressor",
        lambda: XGBRegressor(n_estimators=80, max_depth=6, learning_rate=0.1, random_state=42),
    )


def get_available_algorithms() -> dict[str, list[dict[str, str]]]:
    """Return task-appropriate ML algorithms supported in the current environment."""
    return {
        "regression": [{"id": k, "label": v[0]} for k, v in REGRESSION_ALGORITHMS.items()],
        "classification": [{"id": k, "label": v[0]} for k, v in CLASSIFICATION_ALGORITHMS.items()],
        "clustering": [{"id": "kmeans", "label": "K-Means Clustering"}],
        "xgboost_available": XGBOOST_AVAILABLE,
    }


def _build_preprocessor(X: pd.DataFrame) -> tuple[ColumnTransformer, list[str], list[str]]:
    num_cols = [c for c in X.columns if pd.api.types.is_numeric_dtype(X[c]) and not pd.api.types.is_bool_dtype(X[c])]
    cat_cols = [c for c in X.columns if c not in num_cols]
    transformers = []
    if num_cols:
        transformers.append(
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]), num_cols)
        )
    if cat_cols:
        transformers.append(
            (
                "cat",
                Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]),
                cat_cols,
            )
        )
    return ColumnTransformer(transformers=transformers, remainder="drop"), num_cols, cat_cols


def _extract_feature_importance(pipe: Pipeline) -> list[dict[str, Any]]:
    try:
        feature_names = pipe.named_steps["prep"].get_feature_names_out()
        model = pipe.named_steps["model"]
        if hasattr(model, "feature_importances_"):
            raw = model.feature_importances_
        elif hasattr(model, "coef_"):
            coef = np.asarray(model.coef_)
            raw = np.mean(np.abs(coef), axis=0) if coef.ndim > 1 else np.abs(coef)
        else:
            return []
        pairs = [
            {"feature": str(n).replace("num__", "").replace("cat__", ""), "importance": round(float(v), 4)}
            for n, v in zip(feature_names, raw)
        ]
        pairs.sort(key=lambda x: x["importance"], reverse=True)
        return pairs[:12]
    except Exception:
        return []


def _prepare_supervised_data(
    df: pd.DataFrame,
    task: str,
    target_column: str | None,
    feature_columns: list[str] | None,
    test_size: float = 0.25,
):
    if df.empty or len(df) < 15:
        raise ValueError("Dataset must contain at least 15 rows for reliable train/test evaluation.")
    if not target_column or target_column not in df.columns:
        raise ValueError("Please select a valid target column.")

    working = df.dropna(subset=[target_column]).reset_index(drop=True)
    if len(working) < 15:
        raise ValueError("At least 15 rows with non-missing target values are required.")

    candidates = (
        [c for c in feature_columns if c in working.columns and c != target_column]
        if feature_columns
        else [c for c in working.columns if c != target_column]
    )
    usable = []
    for col in candidates:
        if pd.api.types.is_numeric_dtype(working[col]) or pd.api.types.is_bool_dtype(working[col]):
            if working[col].notna().sum() >= 5:
                usable.append(col)
        elif 1 < working[col].nunique(dropna=True) <= 40:
            usable.append(col)

    if not usable:
        raise ValueError("No suitable numeric or low-cardinality categorical feature columns found.")

    X = working[usable]
    y = working[target_column]
    test_size = max(0.15, min(float(test_size), 0.4))

    if task == "regression":
        y_num = pd.to_numeric(y, errors="coerce")
        valid_mask = y_num.notna()
        X, y_num = X[valid_mask], y_num[valid_mask]
        if len(y_num) < 15:
            raise ValueError(f"Target '{target_column}' requires at least 15 numeric values for regression.")
        if y_num.nunique() < 2:
            raise ValueError(f"Target '{target_column}' has constant values; cannot train regression.")
        X_train, X_test, y_train, y_test = train_test_split(X, y_num, test_size=test_size, random_state=42)
        return X_train, X_test, y_train, y_test, usable

    # Classification
    y_str = y.astype(str).str.strip()
    n_classes = int(y_str.nunique())
    if n_classes < 2:
        raise ValueError(f"Target '{target_column}' must have at least 2 distinct classes.")
    if n_classes > 25:
        raise ValueError(
            f"Target '{target_column}' has {n_classes} unique classes (too many for classification; try Regression instead)."
        )
    stratify = y_str if y_str.value_counts().min() >= 2 and len(y_str) >= 20 else None
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_str, test_size=test_size, random_state=42, stratify=stratify
    )
    return X_train, X_test, y_train, y_test, usable


def run_ml_task(
    df: pd.DataFrame,
    task_type: str,
    algorithm: str | None = None,
    target_column: str | None = None,
    feature_columns: list[str] | None = None,
    n_clusters: int = 3,
    test_size: float = 0.25,
) -> dict[str, Any]:
    """Train and evaluate a Scikit-learn model with leakage-free preprocessing and Plotly diagnostics."""
    task = task_type.lower().strip()
    if task not in ("regression", "classification", "clustering"):
        raise ValueError("task_type must be 'regression', 'classification', or 'clustering'.")

    if task == "clustering":
        if df.empty or len(df) < 10:
            raise ValueError("Clustering requires at least 10 rows.")
        num_cols = (
            [c for c in feature_columns if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
            if feature_columns
            else [str(c) for c in df.select_dtypes(include=[np.number]).columns]
        )
        if len(num_cols) < 2:
            raise ValueError("Clustering requires at least 2 numeric columns.")

        X_num = df[num_cols].copy()
        prep = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())])
        X_scaled = prep.fit_transform(X_num)

        k = max(2, min(int(n_clusters), 8, len(df) - 1))
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X_scaled)
        sil = float(silhouette_score(X_scaled, labels)) if len(set(labels)) > 1 and len(df) > k else 0.0

        counts = pd.Series(labels).value_counts().sort_index()
        cluster_summary = [{"cluster": f"Cluster {int(cid)}", "count": int(cnt)} for cid, cnt in counts.items()]

        preview = []
        for idx in range(min(20, len(df))):
            row_dict = {
                col: (round(float(df[col].iloc[idx]), 4) if pd.notna(df[col].iloc[idx]) else None)
                for col in num_cols[:4]
            }
            row_dict["cluster"] = f"Cluster {int(labels[idx])}"
            preview.append(row_dict)

        # Plotly 2D Cluster Scatter + Cluster Size Bar
        scatter_traces = []
        c1, c2 = num_cols[0], num_cols[1]
        palette = ["#7C3AED", "#38BDF8", "#10B981", "#F59E0B", "#EC4899", "#6366F1", "#14B8A6", "#F97316"]
        for cid in sorted(set(labels)):
            mask = labels == cid
            scatter_traces.append(
                {
                    "x": pd.to_numeric(df.loc[mask, c1], errors="coerce").head(500).tolist(),
                    "y": pd.to_numeric(df.loc[mask, c2], errors="coerce").head(500).tolist(),
                    "type": "scatter",
                    "mode": "markers",
                    "name": f"Cluster {int(cid)}",
                    "marker": {"color": palette[int(cid) % len(palette)], "size": 7, "opacity": 0.78},
                }
            )

        charts = {
            "primary": {
                "title": f"K-Means Clusters ({c1} vs {c2})",
                "data": scatter_traces,
                "layout": {"title": f"K-Means Clusters ({c1} vs {c2})", "xaxis": {"title": c1}, "yaxis": {"title": c2}},
            },
            "secondary": {
                "title": "Cluster Size Distribution",
                "data": [{"x": [c["cluster"] for c in cluster_summary], "y": [c["count"] for c in cluster_summary], "type": "bar", "marker": {"color": "#38BDF8"}}],
                "layout": {"title": "Cluster Size Distribution", "xaxis": {"title": "Cluster"}, "yaxis": {"title": "Rows"}},
            },
        }
        plain = (
            f"Grouped {len(df):,} rows into {k} clusters using {len(num_cols)} numeric features. "
            f"Silhouette score is {sil:.3f} (values closer to 1.0 indicate well-separated clusters)."
        )
        return {
            "task_type": "clustering",
            "algorithm": f"K-Means (k={k})",
            "target_column": None,
            "feature_columns": num_cols,
            "metrics": {
                "n_clusters": k,
                "silhouette_score": round(sil, 4),
                "inertia": round(float(kmeans.inertia_), 2),
                "rows_clustered": int(len(df)),
            },
            "feature_importance": cluster_summary,
            "predictions_preview": preview,
            "charts": charts,
            "plain_summary": plain,
        }

    # Supervised Classification or Regression
    X_train, X_test, y_train, y_test, usable = _prepare_supervised_data(
        df=df, task=task, target_column=target_column, feature_columns=feature_columns, test_size=test_size
    )
    preprocessor, num_cols, cat_cols = _build_preprocessor(X_train)

    if task == "regression":
        algo_key = (algorithm or "random_forest").lower().strip()
        if algo_key not in REGRESSION_ALGORITHMS:
            algo_key = "random_forest"
        algo_label, builder = REGRESSION_ALGORITHMS[algo_key]
        pipe = Pipeline([("prep", preprocessor), ("model", builder())])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)

        mae = float(mean_absolute_error(y_test, preds))
        mse = float(mean_squared_error(y_test, preds))
        rmse = float(np.sqrt(mse))
        r2 = float(r2_score(y_test, preds))

        metrics = {
            "r2_score": round(r2, 4),
            "mae": round(mae, 4),
            "mse": round(mse, 4),
            "rmse": round(rmse, 4),
            "train_rows": int(len(X_train)),
            "test_rows": int(len(X_test)),
        }
        preview = [
            {"actual": round(float(a), 4), "predicted": round(float(p), 4), "error": round(float(a - p), 4)}
            for a, p in list(zip(y_test.tolist(), preds.tolist()))[:20]
        ]
        feat_imp = _extract_feature_importance(pipe)

        actual_vals = [float(v) for v in y_test.tolist()[:400]]
        pred_vals = [float(v) for v in preds.tolist()[:400]]
        min_v, max_v = min(actual_vals + pred_vals), max(actual_vals + pred_vals)
        charts = {
            "primary": {
                "title": f"Actual vs Predicted ({algo_label})",
                "data": [
                    {"x": actual_vals, "y": pred_vals, "type": "scatter", "mode": "markers", "name": "Test Samples", "marker": {"color": "#38BDF8", "size": 7, "opacity": 0.75}},
                    {"x": [min_v, max_v], "y": [min_v, max_v], "type": "scatter", "mode": "lines", "name": "Ideal Fit", "line": {"color": "#7C3AED", "dash": "dash"}},
                ],
                "layout": {"title": f"Actual vs Predicted ({algo_label})", "xaxis": {"title": f"Actual {target_column}"}, "yaxis": {"title": f"Predicted {target_column}"}},
            },
            "secondary": {
                "title": "Top Feature Importances",
                "data": [{"x": [f["feature"] for f in feat_imp[:8]], "y": [f["importance"] for f in feat_imp[:8]], "type": "bar", "marker": {"color": "#7C3AED"}}],
                "layout": {"title": "Top Feature Importances", "xaxis": {"title": "Feature"}, "yaxis": {"title": "Importance"}},
            } if feat_imp else None,
        }
        plain = (
            f"Trained {algo_label} on {len(X_train):,} training rows and evaluated on {len(X_test):,} held-out test rows. "
            f"R² = {r2:.3f} (explains {max(0, round(r2 * 100, 1))}% of variance in '{target_column}'), "
            f"with an average prediction error (MAE) of {mae:.2f} and RMSE of {rmse:.2f}."
        )
    else:
        algo_key = (algorithm or "random_forest").lower().strip()
        if algo_key not in CLASSIFICATION_ALGORITHMS:
            algo_key = "random_forest"
        algo_label, builder = CLASSIFICATION_ALGORITHMS[algo_key]
        # Cap SVM training rows for responsiveness on huge files
        X_tr, y_tr = X_train, y_train
        if algo_key == "svm" and len(X_tr) > 3000:
            X_tr, y_tr = X_tr.iloc[:3000], y_tr.iloc[:3000]

        if algo_key == "xgboost":
            from sklearn.preprocessing import LabelEncoder
            le = LabelEncoder()
            y_tr_enc = le.fit_transform(y_tr)
            pipe = Pipeline([("prep", preprocessor), ("model", builder())])
            pipe.fit(X_tr, y_tr_enc)
            preds = le.inverse_transform(pipe.predict(X_test))
        else:
            pipe = Pipeline([("prep", preprocessor), ("model", builder())])
            pipe.fit(X_tr, y_tr)
            preds = pipe.predict(X_test)

        acc = float(accuracy_score(y_test, preds))
        prec = float(precision_score(y_test, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_test, preds, average="weighted", zero_division=0))
        f1 = float(f1_score(y_test, preds, average="weighted", zero_division=0))
        labels = sorted(list(set(y_test.tolist()) | set(preds.tolist())))
        cm = confusion_matrix(y_test, preds, labels=labels).tolist()

        metrics = {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "classes": len(labels),
            "train_rows": int(len(X_tr)),
            "test_rows": int(len(X_test)),
        }
        preview = [
            {"actual": str(a), "predicted": str(p), "correct": str(a) == str(p)}
            for a, p in list(zip(y_test.tolist(), preds.tolist()))[:20]
        ]
        feat_imp = _extract_feature_importance(pipe)
        charts = {
            "primary": {
                "title": f"Confusion Matrix ({algo_label})",
                "data": [
                    {
                        "z": cm,
                        "x": [f"Pred: {l}" for l in labels],
                        "y": [f"True: {l}" for l in labels],
                        "type": "heatmap",
                        "colorscale": "Purples",
                        "text": cm,
                        "texttemplate": "%{text}",
                    }
                ],
                "layout": {"title": f"Confusion Matrix ({algo_label})"},
            },
            "secondary": {
                "title": "Top Feature Importances",
                "data": [{"x": [f["feature"] for f in feat_imp[:8]], "y": [f["importance"] for f in feat_imp[:8]], "type": "bar", "marker": {"color": "#38BDF8"}}],
                "layout": {"title": "Top Feature Importances", "xaxis": {"title": "Feature"}, "yaxis": {"title": "Importance"}},
            } if feat_imp else None,
        }
        plain = (
            f"Trained {algo_label} to predict '{target_column}' across {len(labels)} classes. "
            f"On {len(X_test):,} held-out test rows, it achieved {round(acc * 100, 1)}% accuracy "
            f"(Precision: {prec:.3f}, Recall: {rec:.3f}, F1: {f1:.3f})."
        )

    return {
        "task_type": task,
        "algorithm": algo_label,
        "algorithm_key": algo_key,
        "target_column": target_column,
        "feature_columns": usable,
        "numeric_features": num_cols,
        "categorical_features": cat_cols,
        "metrics": metrics,
        "feature_importance": feat_imp,
        "predictions_preview": preview,
        "charts": charts,
        "plain_summary": plain,
    }


def compare_ml_models(
    df: pd.DataFrame,
    task_type: str,
    target_column: str,
    feature_columns: list[str] | None = None,
    test_size: float = 0.25,
) -> dict[str, Any]:
    """Train and compare all supported algorithms for regression or classification on the same split."""
    task = task_type.lower().strip()
    if task not in ("regression", "classification"):
        raise ValueError("Model comparison supports 'regression' or 'classification'.")

    algo_map = REGRESSION_ALGORITHMS if task == "regression" else CLASSIFICATION_ALGORITHMS
    runs = []
    for algo_key in algo_map:
        res = run_ml_task(
            df=df,
            task_type=task,
            algorithm=algo_key,
            target_column=target_column,
            feature_columns=feature_columns,
            test_size=test_size,
        )
        runs.append(res)

    primary_metric = "r2_score" if task == "regression" else "f1_score"
    runs.sort(key=lambda r: r["metrics"].get(primary_metric, -999), reverse=True)
    best = runs[0]

    comparison_rows = [
        {"algorithm": r["algorithm"], "algorithm_key": r["algorithm_key"], **r["metrics"]}
        for r in runs
    ]
    comparison_chart = {
        "title": f"Model Comparison ({'R² Score' if task == 'regression' else 'Accuracy & F1'})",
        "data": (
            [
                {
                    "x": [r["algorithm"] for r in runs],
                    "y": [r["metrics"]["r2_score"] for r in runs],
                    "type": "bar",
                    "name": "R² Score",
                    "marker": {"color": "#7C3AED"},
                }
            ]
            if task == "regression"
            else [
                {
                    "x": [r["algorithm"] for r in runs],
                    "y": [r["metrics"]["accuracy"] for r in runs],
                    "type": "bar",
                    "name": "Accuracy",
                    "marker": {"color": "#7C3AED"},
                },
                {
                    "x": [r["algorithm"] for r in runs],
                    "y": [r["metrics"]["f1_score"] for r in runs],
                    "type": "bar",
                    "name": "F1 Score",
                    "marker": {"color": "#38BDF8"},
                },
            ]
        ),
        "layout": {"title": "Model Comparison", "barmode": "group"},
    }

    return {
        "best_run": best,
        "comparison": comparison_rows,
        "comparison_chart": comparison_chart,
    }
