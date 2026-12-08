"""Integration tests for AI Analyst Visualization Agent across 6 prompts and 10 chart types."""

import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

import pandas as pd

TMP_DIR = Path(tempfile.mkdtemp(prefix="insightflow_viz_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(TMP_DIR / 'viz_test.db').as_posix()}"
os.environ["STORAGE_DIRECTORY"] = (TMP_DIR / "storage").as_posix()
os.environ["GROQ_API_KEY"] = "gsk_test_dummy_key_for_viz_integration_123456"

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.agents.visualization_agent import VisualizationAgent  # noqa: E402
from app.database.migrations import run_schema_migrations  # noqa: E402
from app.database.session import engine  # noqa: E402
from app.main import app  # noqa: E402


def run_visualization_tests() -> None:
    run_schema_migrations(engine)

    csv_bytes = (
        "OrderDate,Category,Product,Region,Sales,Profit,Units\n"
        "2026-01-05,Electronics,Laptop Pro,North,2400,620,2\n"
        "2026-01-18,Furniture,Ergo Chair,South,900,210,3\n"
        "2026-02-04,Electronics,Tablet Air,East,1500,380,3\n"
        "2026-02-21,Office,Standing Desk,West,1800,450,2\n"
        "2026-03-08,Electronics,Laptop Pro,South,3600,910,3\n"
        "2026-03-22,Furniture,Ergo Chair,North,1200,290,4\n"
        "2026-04-11,Office,Standing Desk,East,2700,690,3\n"
        "2026-04-25,Electronics,Tablet Air,West,2000,520,4\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        signup = client.post(
            "/api/auth/signup",
            json={
                "full_name": "Viz Tester",
                "email": "viztester@example.com",
                "password": "Password123!",
                "confirm_password": "Password123!",
                "accepted_terms": True,
            },
        )
        assert signup.status_code == 201, signup.text
        headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

        ws = client.post("/api/workspaces", json={"name": "Viz WS", "description": "Test"}, headers=headers)
        assert ws.status_code == 201
        proj = client.post(
            "/api/projects",
            json={"workspace_id": ws.json()["id"], "name": "Sales Viz Project", "description": "Charts"},
            headers=headers,
        )
        assert proj.status_code == 201
        proj_id = proj.json()["id"]

        up = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("sales_profit.csv", csv_bytes, "text/csv")},
            headers=headers,
        )
        assert up.status_code == 201, up.text
        ds_id = up.json()["id"]

        # 6 Prompt Cases:
        # Each call to /api/analyst/chat triggers up to 4 Groq JSON calls:
        #   1. Orchestrator plan
        #   2. DataAnalysisAgent tool selection
        #   3. VisualizationAgent chart spec planning
        #   4. Final synthesis
        test_cases = [
            (
                "Create a bar chart showing total sales by product.",
                "Bar",
                {"intent": "Bar chart of sales by product", "use_data_analysis": True, "use_rag": False, "use_visualization": True, "use_report": False},
                {"reasoning": "Sum sales by product", "tool_calls": [{"tool": "aggregate_groupby", "args": {"group_by": "Product", "metric_column": "Sales", "agg": "sum"}}]},
                {"charts": [{"chart_type": "bar", "x_column": "Product", "y_column": "Sales", "aggregation": "sum", "title": "Total Sales by Product"}]},
                {"explanation": "Here is the bar chart of total sales by product.", "observations": ["Laptop Pro leads total sales."], "suggested_questions": [], "visualization_recommendations": []},
            ),
            (
                "Show monthly sales trends using a line chart.",
                "Line",
                {"intent": "Monthly sales trend line chart", "use_data_analysis": True, "use_rag": False, "use_visualization": True, "use_report": False},
                {"reasoning": "Analyze monthly sales trend", "tool_calls": [{"tool": "analyze_trends", "args": {"date_column": "OrderDate", "metric_column": "Sales", "freq": "M", "agg": "sum"}}]},
                {"charts": [{"chart_type": "line", "x_column": "OrderDate", "y_column": "Sales", "aggregation": "sum", "title": "Monthly Sales Trend"}]},
                {"explanation": "Monthly sales trend plotted as a line chart.", "observations": ["Sales show upward movement through April."], "suggested_questions": [], "visualization_recommendations": []},
            ),
            (
                "Create a pie chart showing the percentage contribution of each category.",
                "Pie",
                {"intent": "Category contribution pie chart", "use_data_analysis": True, "use_rag": False, "use_visualization": True, "use_report": False},
                {"reasoning": "Aggregate sales by category", "tool_calls": [{"tool": "aggregate_groupby", "args": {"group_by": "Category", "metric_column": "Sales", "agg": "sum"}}]},
                {"charts": [{"chart_type": "pie", "x_column": "Category", "y_column": "Sales", "aggregation": "sum", "title": "Sales Contribution by Category"}]},
                {"explanation": "Pie chart displaying category contribution.", "observations": ["Electronics holds the largest share."], "suggested_questions": [], "visualization_recommendations": []},
            ),
            (
                "Compare sales and profit using a chart.",
                "Scatter",
                {"intent": "Compare sales and profit", "use_data_analysis": True, "use_rag": False, "use_visualization": True, "use_report": False},
                {"reasoning": "Compute correlation between Sales and Profit", "tool_calls": [{"tool": "compute_correlation", "args": {"col_a": "Sales", "col_b": "Profit"}}]},
                {"charts": [{"chart_type": "scatter", "x_column": "Sales", "y_column": "Profit", "aggregation": "none", "title": "Sales vs Profit"}]},
                {"explanation": "Scatter plot comparing Sales and Profit.", "observations": ["Sales and Profit are strongly positively correlated."], "suggested_questions": [], "visualization_recommendations": []},
            ),
            (
                "Generate a correlation heatmap.",
                "Correlation",
                {"intent": "Correlation heatmap", "use_data_analysis": True, "use_rag": False, "use_visualization": True, "use_report": False},
                {"reasoning": "Compute numeric correlation matrix", "tool_calls": [{"tool": "compute_correlation", "args": {}}]},
                {"charts": [{"chart_type": "correlation", "x_column": None, "y_column": None, "aggregation": "none", "title": "Correlation Heatmap"}]},
                {"explanation": "Correlation heatmap across numeric columns.", "observations": ["Sales, Profit, and Units show strong correlation."], "suggested_questions": [], "visualization_recommendations": []},
            ),
            (
                "Show a histogram of the profit distribution.",
                "Histogram",
                {"intent": "Profit histogram", "use_data_analysis": True, "use_rag": False, "use_visualization": True, "use_report": False},
                {"reasoning": "Summary stats for Profit", "tool_calls": [{"tool": "summary_statistics", "args": {"columns": ["Profit"]}}]},
                {"charts": [{"chart_type": "histogram", "x_column": "Profit", "y_column": None, "aggregation": "none", "title": "Profit Distribution"}]},
                {"explanation": "Histogram of the Profit distribution.", "observations": ["Profit ranges from 210 to 910."], "suggested_questions": [], "visualization_recommendations": []},
            ),
        ]

        for idx, (prompt, expected_type, plan_r, da_r, viz_r, synth_r) in enumerate(test_cases, start=1):
            with patch("app.agents.groq_client.GroqClientWrapper.complete_json", side_effect=[plan_r, da_r, viz_r, synth_r]):
                res = client.post(
                    "/api/analyst/chat",
                    json={"project_id": proj_id, "dataset_id": ds_id, "question": prompt},
                    headers=headers,
                )
            assert res.status_code == 200, f"Prompt {idx} failed: {res.text}"
            body = res.json()
            assert len(body["charts"]) >= 1, f"Prompt {idx} returned no top-level charts"
            chart = body["charts"][0]
            assert chart["chart_type"].lower() == expected_type.lower(), (
                f"Prompt {idx} expected {expected_type}, got {chart['chart_type']}"
            )
            assert chart["figure"]["data"], f"Prompt {idx} missing Plotly figure.data"
            assert chart["config"]["responsive"] is True
            print(f"PASS Prompt {idx}: '{prompt}' -> {chart['chart_type']} ({chart['title']})")

    # Verify all 10 chart types directly via VisualizationAgent + fallback path
    df = pd.read_csv(pd.io.common.BytesIO(csv_bytes))
    agent = VisualizationAgent()
    for ctype, xcol, ycol in [
        ("bar", "Product", "Sales"),
        ("line", "OrderDate", "Sales"),
        ("area", "OrderDate", "Sales"),
        ("pie", "Category", "Sales"),
        ("donut", "Category", "Sales"),
        ("scatter", "Sales", "Profit"),
        ("histogram", "Profit", None),
        ("box", "Category", "Profit"),
        ("heatmap", "Region", "Category"),
        ("correlation", None, None),
        ("stacked_bar", "Category", "Sales"),
        ("bubble", "Sales", "Profit"),
        ("treemap", "Category", "Sales"),
        ("waterfall", "Product", "Profit"),
        ("funnel", "Category", "Sales"),
        ("combo", "OrderDate", "Sales"),
    ]:
        class _StubGroq:
            is_configured = True
            def complete_json(self, **kwargs):
                return {"charts": [{"chart_type": ctype, "x_column": xcol, "y_column": ycol, "aggregation": "sum", "title": f"Test {ctype}"}]}

        out = agent.run(question=f"Generate a {ctype} chart", df=df, analysis_results=[], groq=_StubGroq())
        assert len(out["charts"]) == 1, f"Failed chart type {ctype}"
        assert out["charts"][0]["figure"]["data"], f"Empty figure.data for {ctype}"

    print("ALL 6 VISUALIZATION PROMPTS & ALL 16 CHART TYPES PASSED!")

    # Regression test: 15 categorical feedback rows -> bar chart counting Feedback per Subject
    feedback_csv = (
        "Student_ID,Subject,Feedback\n"
        "S01,Mathematics,Clear explanations\n"
        "S02,Mathematics,Helpful practice problems\n"
        "S03,Mathematics,Fast pacing\n"
        "S04,Mathematics,Great examples\n"
        "S05,Mathematics,Well structured\n"
        "S06,Physics,Lab sessions are engaging\n"
        "S07,Physics,Needs more derivations\n"
        "S08,Physics,Good visuals\n"
        "S09,Physics,Challenging quizzes\n"
        "S10,Chemistry,Clear lab instructions\n"
        "S11,Chemistry,Enjoyed organic unit\n"
        "S12,Chemistry,Helpful review sheets\n"
        "S13,Biology,Detailed diagrams\n"
        "S14,Biology,Interesting case studies\n"
        "S15,History,Great primary sources\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        # Reuse existing user/project from earlier login or sign in
        login_res = client.post("/api/auth/signin", json={"email": "viztester@example.com", "password": "Password123!"})
        assert login_res.status_code == 200, login_res.text
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
        projs = client.get("/api/projects", headers=headers).json()
        proj_id = projs[0]["id"]

        fb_up = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("student_feedback.csv", feedback_csv, "text/csv")},
            headers=headers,
        )
        assert fb_up.status_code in (200, 201), fb_up.text
        fb_ds_id = fb_up.json()["id"]

        fb_plan = {"intent": "Feedback count per subject", "use_data_analysis": True, "use_rag": False, "use_visualization": True, "use_report": False}
        fb_da = {"reasoning": "Count feedback per subject", "tool_calls": [{"tool": "group_aggregation", "args": {"group_by": "Subject", "agg": "count"}}]}
        fb_viz = {"charts": [{"chart_type": "bar", "x_column": "Subject", "y_column": "Feedback", "aggregation": "count", "title": "Feedback Entries per Subject"}]}
        fb_synth = {"explanation": "Bar chart of feedback counts per Subject.", "observations": ["Mathematics has 5 entries."], "suggested_questions": [], "visualization_recommendations": []}

        with patch("app.agents.groq_client.GroqClientWrapper.complete_json", side_effect=[fb_plan, fb_da, fb_viz, fb_synth]):
            fb_res = client.post(
                "/api/analyst/chat",
                json={"project_id": proj_id, "dataset_id": fb_ds_id, "question": "Create a bar chart showing the number of feedback entries for each Subject"},
                headers=headers,
            )
        assert fb_res.status_code == 200, fb_res.text
        fb_body = fb_res.json()
        assert len(fb_body["charts"]) >= 1
        fb_chart = fb_body["charts"][0]
        assert fb_chart["chart_type"].lower() == "bar"
        traces = fb_chart["figure"]["data"]
        assert len(traces) >= 1 and traces[0]["type"] == "bar"
        x_vals = traces[0]["x"]
        y_vals = traces[0]["y"]
        assert len(x_vals) == 5 and len(x_vals) == len(y_vals)
        counts = dict(zip(x_vals, y_vals))
        assert counts == {"Mathematics": 5, "Physics": 4, "Chemistry": 3, "Biology": 2, "History": 1}, f"Unexpected counts: {counts}"
        assert sum(y_vals) == 15
        print("PASS Categorical Feedback Bar Chart Regression Test (15 rows -> exact subject counts)!")

        # ML workflow test: algorithms list, train KNN, compare models, export CSV
        alg_res = client.get("/api/predictions/algorithms", headers=headers)
        assert alg_res.status_code == 200, alg_res.text
        alg_body = alg_res.json()
        reg_ids = {a["id"] for a in alg_body["regression"]}
        cls_ids = {a["id"] for a in alg_body["classification"]}
        clu_ids = {a["id"] for a in alg_body["clustering"]}
        assert {"linear_regression", "decision_tree", "random_forest", "knn"}.issubset(reg_ids)
        assert {"logistic_regression", "decision_tree", "random_forest", "knn", "svm"}.issubset(cls_ids)
        assert "kmeans" in clu_ids

        ml_rows = ["Sales,Units,Profit"] + [f"{100 + i * 50},{1 + (i % 5)},{25 + i * 12}" for i in range(20)]
        ml_up = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("ml_training.csv", "\n".join(ml_rows).encode("utf-8"), "text/csv")},
            headers=headers,
        )
        assert ml_up.status_code in (200, 201), ml_up.text
        sales_ds_id = ml_up.json()["id"]
        single_ml = client.post(
            "/api/predictions/run",
            json={
                "project_id": proj_id,
                "dataset_id": sales_ds_id,
                "target_column": "Profit",
                "task_type": "regression",
                "algorithm": "knn",
                "feature_columns": ["Sales", "Units"],
            },
            headers=headers,
        )
        assert single_ml.status_code in (200, 201), single_ml.text
        single_body = single_ml.json()
        assert "k-nearest" in single_body["algorithm"].lower() or single_body["algorithm"] == "knn"

        comp_res = client.post(
            "/api/predictions/compare",
            json={
                "project_id": proj_id,
                "dataset_id": sales_ds_id,
                "target_column": "Profit",
                "task_type": "regression",
            },
            headers=headers,
        )
        assert comp_res.status_code in (200, 201), comp_res.text
        comp_body = comp_res.json()
        assert comp_body["algorithm"]
        assert len(comp_body["comparison"]) >= 4

        export_res = client.get(f"/api/predictions/{single_body['id']}/export", headers=headers)
        assert export_res.status_code == 200, export_res.text
        assert "text/csv" in export_res.headers.get("content-type", "")
        assert "actual" in export_res.text and "predicted" in export_res.text
        print("PASS ML Algorithms, Training, Comparison & CSV Export Test!")


def run_groq_recovery_test() -> None:
    import httpx
    from groq import BadRequestError
    from app.agents.groq_client import GroqClientWrapper

    wrapper = GroqClientWrapper()

    class _FakeResp:
        def __init__(self, text: str):
            class _Msg:
                content = text
            class _Choice:
                message = _Msg()
            self.choices = [_Choice()]

    call_count = {"n": 0}

    def _fake_create(**kwargs):
        call_count["n"] += 1
        if call_count["n"] == 1:
            assert "response_format" in kwargs
            req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
            resp = httpx.Response(400, request=req)
            raise BadRequestError(
                "Error code: 400 - {'error': {'message': 'Failed to generate JSON', 'code': 'json_validate_failed'}}",
                response=resp,
                body={"error": {"message": "Failed to generate JSON", "code": "json_validate_failed"}},
            )
        assert "response_format" not in kwargs
        return _FakeResp('Here is the structured output:\n```json\n{"status": "recovered", "charts": []}\n```')

    class _FakeCompletions:
        create = staticmethod(_fake_create)

    class _FakeChat:
        completions = _FakeCompletions()

    class _FakeClient:
        chat = _FakeChat()

    with patch.object(wrapper, "_get_client", return_value=_FakeClient()):
        result = wrapper.complete_json(
            messages=[
                {"role": "system", "content": "Analyze dataset"},
                {"role": "user", "content": "Return summary"},
            ]
        )
    assert result == {"status": "recovered", "charts": []}, f"Unexpected recovery output: {result}"
    assert call_count["n"] == 2
    print("PASS Groq json_validate_failed (400) Automatic Recovery Test!")


def run_auto_dashboard_tests() -> None:
    import io
    from app.data_processing.viz_engine import generate_auto_dashboard

    with TestClient(app) as client:
        login_res = client.post("/api/auth/signin", json={"email": "viztester@example.com", "password": "Password123!"})
        assert login_res.status_code == 200, login_res.text
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
        proj_id = client.get("/api/projects", headers=headers).json()[0]["id"]

        # 1. CSV upload -> Auto Dashboard
        csv_data = (
            "OrderDate,Country,Category,Sales,Profit\n"
            "2026-01-01,USA,Electronics,1200,320\n"
            "2026-01-10,Canada,Furniture,850,190\n"
            "2026-02-05,Germany,Electronics,1500,410\n"
            "2026-02-20,USA,Office,640,150\n"
            "2026-03-01,UK,Furniture,920,\n"
        ).encode("utf-8")
        csv_up = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("geo_sales.csv", csv_data, "text/csv")},
            headers=headers,
        )
        assert csv_up.status_code in (200, 201), csv_up.text
        csv_ds_id = csv_up.json()["id"]

        dash_csv = client.get("/api/visualizations/auto-dashboard", params={"project_id": proj_id, "dataset_id": csv_ds_id}, headers=headers)
        assert dash_csv.status_code == 200, dash_csv.text
        d1 = dash_csv.json()
        assert d1["row_count"] == 5
        assert len(d1["kpis"]) >= 4
        assert any("Sales" in k["label"] for k in d1["kpis"])
        assert len(d1["charts"]) >= 4
        assert all(c["figure"]["data"] for c in d1["charts"])
        assert any("missing" in ins.lower() for ins in d1["insights"])
        print("PASS Auto-Dashboard CSV + Geo + Missing Values Test!")

        # 2. XLSX upload -> Auto Dashboard & dataset switching
        df_xlsx = pd.DataFrame(
            {
                "Month": ["2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01"],
                "Segment": ["Enterprise", "SMB", "Enterprise", "Startup"],
                "Revenue": [5000, 2100, 6200, 1400],
                "Cost": [3000, 1200, 3500, 900],
            }
        )
        xlsx_buf = io.BytesIO()
        df_xlsx.to_excel(xlsx_buf, index=False)
        xlsx_up = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("revenue_q1.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=headers,
        )
        assert xlsx_up.status_code in (200, 201), xlsx_up.text
        xlsx_ds_id = xlsx_up.json()["id"]

        dash_xlsx = client.get("/api/visualizations/auto-dashboard", params={"project_id": proj_id, "dataset_id": xlsx_ds_id}, headers=headers)
        assert dash_xlsx.status_code == 200, dash_xlsx.text
        d2 = dash_xlsx.json()
        assert d2["row_count"] == 4
        assert d2["dataset_name"] != d1["dataset_name"]
        assert len(d2["charts"]) >= 4
        print("PASS Auto-Dashboard XLSX + Dataset Switching Test!")

        # 3. Interactive chart generation across types (including geo)
        for ctype, xcol, ycol, agg in [
            ("bar", "Segment", "Revenue", "sum"),
            ("line", "Month", "Revenue", "sum"),
            ("donut", "Segment", "Revenue", "sum"),
            ("histogram", "Revenue", None, "none"),
            ("scatter", "Cost", "Revenue", "none"),
            ("heatmap", "Segment", "Month", "count"),
        ]:
            gen = client.post(
                "/api/visualizations/generate",
                json={
                    "project_id": proj_id,
                    "dataset_id": xlsx_ds_id,
                    "chart_type": ctype,
                    "x_column": xcol,
                    "y_column": ycol,
                    "aggregation": agg,
                },
                headers=headers,
            )
            assert gen.status_code in (200, 201), f"{ctype} failed: {gen.text}"
            assert gen.json()["figure"]["data"]

        geo_gen = client.post(
            "/api/visualizations/generate",
            json={
                "project_id": proj_id,
                "dataset_id": csv_ds_id,
                "chart_type": "geo",
                "x_column": "Country",
                "y_column": "Sales",
                "aggregation": "sum",
            },
            headers=headers,
        )
        assert geo_gen.status_code in (200, 201), geo_gen.text
        assert geo_gen.json()["figure"]["data"][0]["type"] == "choropleth"
        print("PASS Interactive Chart Generation (Bar, Line, Donut, Histogram, Scatter, Heatmap, Geo)!")

    # 4. Edge-case DataFrames: numeric-only, categorical-only, empty
    num_only = pd.DataFrame({"MetricA": [10, 20, 30, 40, 50], "MetricB": [15, 25, 35, 45, 55]})
    d_num = generate_auto_dashboard(num_only, "numeric_only.csv")
    assert len(d_num["charts"]) >= 3
    assert all(c["figure"]["data"] for c in d_num["charts"])

    cat_only = pd.DataFrame({"Dept": ["Eng", "Sales", "Eng", "HR", "Sales"], "Location": ["NY", "SF", "NY", "LA", "SF"]})
    d_cat = generate_auto_dashboard(cat_only, "categorical_only.csv")
    assert len(d_cat["charts"]) >= 3
    assert all(c["figure"]["data"] for c in d_cat["charts"])

    empty_df = pd.DataFrame({"ColA": [], "ColB": []})
    d_empty = generate_auto_dashboard(empty_df, "empty.csv")
    assert d_empty["row_count"] == 0
    assert d_empty["charts"] == []
    assert len(d_empty["insights"]) >= 1
    print("PASS Edge-Case Auto-Dashboard Tests (Numeric-Only, Categorical-Only, Empty)!")


def run_download_export_tests() -> None:
    import io
    import fitz
    import openpyxl

    # Valid minimal 1x1 PNG base64 for testing embedded browser chart image path
    png_1x1_b64 = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )

    with TestClient(app) as client:
        login_res = client.post("/api/auth/signin", json={"email": "viztester@example.com", "password": "Password123!"})
        assert login_res.status_code == 200, login_res.text
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
        proj_id = client.get("/api/projects", headers=headers).json()[0]["id"]
        ds_list = client.get("/api/datasets", params={"project_id": proj_id}, headers=headers).json()
        ds_id = ds_list[0]["id"]

        dash = client.get("/api/visualizations/auto-dashboard", params={"project_id": proj_id, "dataset_id": ds_id}, headers=headers).json()
        chart_images = {dash["charts"][0]["id"]: png_1x1_b64} if dash.get("charts") else {}

        # 1. Dashboard PDF Export (with embedded image + vector fallback for remaining charts)
        pdf_res = client.post(
            "/api/visualizations/export-pdf",
            json={"project_id": proj_id, "dataset_id": ds_id, "chart_images": chart_images},
            headers=headers,
        )
        assert pdf_res.status_code == 200, pdf_res.text
        assert "application/pdf" in pdf_res.headers.get("content-type", "")
        assert ".pdf" in pdf_res.headers.get("content-disposition", "")
        assert pdf_res.content[:4] == b"%PDF"

        doc = fitz.open(stream=pdf_res.content, filetype="pdf")
        assert len(doc) >= 1
        pdf_text = "\n".join(page.get_text() for page in doc)
        assert "Key Performance Indicators" in pdf_text
        assert "Automated Dataset Insights" in pdf_text
        doc.close()

        # 2. Dashboard Excel Workbook Export
        xlsx_res = client.get(
            "/api/visualizations/export-excel",
            params={"project_id": proj_id, "dataset_id": ds_id},
            headers=headers,
        )
        assert xlsx_res.status_code == 200, xlsx_res.text
        assert "spreadsheetml" in xlsx_res.headers.get("content-type", "")
        assert ".xlsx" in xlsx_res.headers.get("content-disposition", "")

        wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.content))
        for required_sheet in ("KPI_Summary", "Relevant_Insights", "Analysis_Results", "Chart_Data", "Original_Dataset"):
            assert required_sheet in wb.sheetnames, f"Missing worksheet {required_sheet}"
            assert wb[required_sheet].freeze_panes == "A2"
        assert wb["Original_Dataset"].max_row >= 2

        # 3. Cross-user ownership check
        other_up = client.post(
            "/api/auth/signup",
            json={
                "full_name": "Other User",
                "email": "otherexport@example.com",
                "password": "Password123!",
                "confirm_password": "Password123!",
                "accepted_terms": True,
            },
        )
        assert other_up.status_code == 201
        other_headers = {"Authorization": f"Bearer {other_up.json()['access_token']}"}
        forbid_pdf = client.post(
            "/api/visualizations/export-pdf",
            json={"project_id": proj_id, "dataset_id": ds_id},
            headers=other_headers,
        )
        assert forbid_pdf.status_code in (403, 404)
        print("PASS Dashboard PDF & Formatted Excel Export Inspection + Ownership Tests!")


if __name__ == "__main__":
    try:
        run_visualization_tests()
        run_groq_recovery_test()
        run_auto_dashboard_tests()
        run_download_export_tests()
    finally:
        shutil.rmtree(TMP_DIR, ignore_errors=True)
