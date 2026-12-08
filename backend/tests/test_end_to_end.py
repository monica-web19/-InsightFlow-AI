"""End-to-end integration tests for Prompts 04-08 (Workspaces, Datasets, Cleaning, RAG/ML/Reports, Multi-Agent)."""

import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

import pandas as pd
import fitz  # PyMuPDF

# Point DB & Storage to isolated temporary directory before importing app
TMP_DIR = Path(tempfile.mkdtemp(prefix="insightflow_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(TMP_DIR / 'test.db').as_posix()}"
os.environ["STORAGE_DIRECTORY"] = (TMP_DIR / "storage").as_posix()
os.environ["CHROMA_PERSIST_DIRECTORY"] = (TMP_DIR / "chroma_db").as_posix()
os.environ["GROQ_API_KEY"] = "gsk_test_dummy_key_for_mocked_integration_123456"

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.database.migrations import run_schema_migrations  # noqa: E402
from app.database.session import engine  # noqa: E402
from app.main import app  # noqa: E402


def run_all_tests() -> None:
    run_schema_migrations(engine)

    with TestClient(app) as client:
        # 1. Sign up two isolated users
        r1 = client.post(
            "/api/auth/signup",
            json={
                "full_name": "Alice Analyst",
                "email": "alice@example.com",
                "password": "Password123!",
                "confirm_password": "Password123!",
                "accepted_terms": True,
            },
        )
        assert r1.status_code == 201, r1.text
        token_a = r1.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        r2 = client.post(
            "/api/auth/signup",
            json={
                "full_name": "Bob Analyst",
                "email": "bob@example.com",
                "password": "Password123!",
                "confirm_password": "Password123!",
                "accepted_terms": True,
            },
        )
        assert r2.status_code == 201, r2.text
        headers_b = {"Authorization": f"Bearer {r2.json()['access_token']}"}

        # 2. Prompt 04: Workspaces & Projects CRUD + Isolation
        ws_res = client.post(
            "/api/workspaces",
            json={"name": "Revenue Analytics", "description": "Q4 sales and churn"},
            headers=headers_a,
        )
        assert ws_res.status_code == 201, ws_res.text
        ws_id = ws_res.json()["id"]

        proj_res = client.post(
            "/api/projects",
            json={
                "workspace_id": ws_id,
                "name": "Regional Sales Study",
                "description": "Analyze revenue by region",
                "category": "Hybrid RAG",
            },
            headers=headers_a,
        )
        assert proj_res.status_code == 201, proj_res.text
        proj_id = proj_res.json()["id"]

        # Rename project
        ren = client.patch(
            f"/api/projects/{proj_id}",
            json={"name": "Regional Sales Study v2"},
            headers=headers_a,
        )
        assert ren.status_code == 200 and ren.json()["name"] == "Regional Sales Study v2"

        # User B cannot access User A's project
        iso_check = client.get(f"/api/projects/{proj_id}", headers=headers_b)
        assert iso_check.status_code == 404

        # 3. Prompt 05: Upload CSV & XLSX, Preview (search/sort/paginate), Rename, Download
        dirty_csv = (
            "OrderDate,Region,Product,Sales,Units,EmptyCol\n"
            "2026-01-05,  north ,Widget A,\"$1,200.50\",10,\n"
            "2026/01/10,NORTH,Widget B,850,5,\n"
            "2026-01-15,South,Widget A,920,7,\n"
            "2026-01-15,South,Widget A,920,7,\n"
            "2026-01-20,East,Widget C,N/A,4,\n"
            "2026-01-25,West,Widget B,1100,8,\n"
            "2026-02-01,North,Widget A,1300,11,\n"
            "2026-02-05,East,Widget C,950,6,\n"
            "2026-02-10,West,Widget A,1050,9,\n"
            "2026-02-15,South,Widget B,890,5,\n"
            "2026-02-20,North,Widget C,1250,10,\n"
            "2026-02-25,East,Widget A,99000,12,\n"
        ).encode("utf-8")

        up_csv = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id), "name": "sales_dirty.csv"},
            files={"file": ("sales_dirty.csv", dirty_csv, "text/csv")},
            headers=headers_a,
        )
        assert up_csv.status_code == 201, up_csv.text
        ds_id = up_csv.json()["id"]
        assert up_csv.json()["row_count"] == 12
        assert up_csv.json()["column_count"] == 6

        # Upload XLSX as well
        df_xlsx = pd.DataFrame(
            {
                "Region": ["North", "South", "East", "West"] * 4,
                "Revenue": [100, 200, 150, 300] * 4,
                "Cost": [60, 110, 80, 150] * 4,
            }
        )
        xlsx_buf = io.BytesIO()
        df_xlsx.to_excel(xlsx_buf, index=False, engine="openpyxl")
        up_xlsx = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("regional_summary.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=headers_a,
        )
        assert up_xlsx.status_code == 201, up_xlsx.text
        xlsx_id = up_xlsx.json()["id"]

        # Preview with search, sort, pagination
        prev = client.get(
            f"/api/datasets/{ds_id}/preview?search=South&sort_by=OrderDate&sort_dir=desc&page=1&page_size=5",
            headers=headers_a,
        )
        assert prev.status_code == 200, prev.text
        assert prev.json()["filtered_rows"] == 3

        # Download original
        dl_orig = client.get(f"/api/datasets/{ds_id}/download?version=original", headers=headers_a)
        assert dl_orig.status_code == 200
        assert dl_orig.content == dirty_csv

        # 4. Prompt 06: Quality Inspection & Automatic Cleaning (never overwrites original)
        qual = client.get(f"/api/datasets/{ds_id}/quality", headers=headers_a)
        assert qual.status_code == 200, qual.text
        issue_types = {i["issue_type"] for i in qual.json()["quality"]["issues"]}
        assert "duplicate_rows" in issue_types
        assert "empty_columns" in issue_types
        assert "inconsistent_categorical" in issue_types

        clean_res = client.post(
            f"/api/datasets/{ds_id}/clean",
            json={
                "cleaned_name": "sales_cleaned.csv",
                "drop_empty_columns": True,
                "trim_whitespace": True,
                "remove_duplicates": True,
                "auto_convert_types": True,
                "auto_standardize_dates": True,
                "auto_normalize_categories": True,
                "missing_strategy": "smart",
                "outlier_strategy": "clip_iqr",
                "output_format": "CSV",
            },
            headers=headers_a,
        )
        assert clean_res.status_code == 201, clean_res.text
        clean_data = clean_res.json()
        cleaned_ds_id = clean_data["cleaned_dataset"]["id"]
        assert cleaned_ds_id != ds_id
        assert clean_data["after_summary"]["rows"] == 11  # 1 duplicate removed
        assert clean_data["after_summary"]["columns"] == 5  # EmptyCol dropped
        assert clean_data["after_summary"]["missing_cells"] == 0

        # Verify original file was preserved untouched
        dl_orig_after = client.get(f"/api/datasets/{ds_id}/download?version=original", headers=headers_a)
        assert dl_orig_after.content == dirty_csv

        # Download cleaned CSV
        dl_clean = client.get(f"/api/datasets/{ds_id}/download?version=cleaned", headers=headers_a)
        assert dl_clean.status_code == 200

        # 5. Document RAG (PDF + ChromaDB + BM25 + RRF + Q&A), Visualizations (10 types), ML Predictions & Comparison, Reports
        pdf_doc = fitz.open()
        p1 = pdf_doc.new_page()
        p1.insert_text((72, 72), "Widget A carries a 20% Q1 promotional rebate in the North region.")
        p2 = pdf_doc.new_page()
        p2.insert_text((72, 72), "Enterprise SLA penalty applies if uptime drops below 99.9%.")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()

        doc_up = client.post(
            "/api/documents/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("policy.pdf", pdf_bytes, "application/pdf")},
            headers=headers_a,
        )
        assert doc_up.status_code == 201, doc_up.text
        assert doc_up.json()["page_count"] == 2

        doc_search = client.post(
            "/api/documents/search",
            json={"project_id": proj_id, "query": "promotional rebate North region"},
            headers=headers_a,
        )
        assert doc_search.status_code == 200 and len(doc_search.json()["results"]) >= 1
        assert doc_search.json()["results"][0]["page_number"] == 1

        with patch(
            "app.agents.groq_client.GroqClientWrapper.complete_json",
            return_value={"found_in_documents": True, "answer": "Widget A has a 20% Q1 promotional rebate in the North region [policy.pdf, p.1]."},
        ):
            doc_ask = client.post(
                "/api/documents/ask",
                json={"project_id": proj_id, "question": "What rebate applies to Widget A?"},
                headers=headers_a,
            )
            assert doc_ask.status_code == 200, doc_ask.text
            assert doc_ask.json()["found_in_documents"] is True
            assert len(doc_ask.json()["citations"]) >= 1

        # Visualization recommendations + 10-chart builder (donut, correlation, heatmap, area)
        recs = client.get(f"/api/visualizations/recommendations?project_id={proj_id}&dataset_id={cleaned_ds_id}", headers=headers_a)
        assert recs.status_code == 200 and len(recs.json()["recommendations"]) >= 1

        for ctype, xcol, ycol in [
            ("bar", "Region", "Sales"),
            ("donut", "Region", "Sales"),
            ("area", "OrderDate", "Sales"),
            ("correlation", None, None),
            ("heatmap", "Region", "Product"),
        ]:
            viz_res = client.post(
                "/api/visualizations/generate",
                json={
                    "project_id": proj_id,
                    "dataset_id": cleaned_ds_id,
                    "chart_type": ctype,
                    "x_column": xcol,
                    "y_column": ycol,
                    "aggregation": "sum",
                },
                headers=headers_a,
            )
            assert viz_res.status_code == 201, viz_res.text
            assert len(viz_res.json()["export_data"]) >= 1

        # ML Predictions (Regression comparison + Classification + Clustering)
        comp_reg = client.post(
            "/api/predictions/compare",
            json={
                "project_id": proj_id,
                "dataset_id": xlsx_id,
                "task_type": "regression",
                "target_column": "Revenue",
            },
            headers=headers_a,
        )
        assert comp_reg.status_code == 201, comp_reg.text
        assert len(comp_reg.json()["comparison"]) >= 4

        comp_clf = client.post(
            "/api/predictions/compare",
            json={
                "project_id": proj_id,
                "dataset_id": xlsx_id,
                "task_type": "classification",
                "target_column": "Region",
            },
            headers=headers_a,
        )
        assert comp_clf.status_code == 201, comp_clf.text
        assert len(comp_clf.json()["comparison"]) >= 5

        clust_res = client.post(
            "/api/predictions/run",
            json={
                "project_id": proj_id,
                "dataset_id": xlsx_id,
                "task_type": "clustering",
                "n_clusters": 3,
            },
            headers=headers_a,
        )
        assert clust_res.status_code == 201, clust_res.text
        assert "silhouette_score" in clust_res.json()["metrics"]

        # Prompt 12: PDF and XLSX Report Generation & Download
        rep_pdf = client.post(
            "/api/reports/generate",
            json={"project_id": proj_id, "title": "Executive PDF Audit", "format": "PDF"},
            headers=headers_a,
        )
        assert rep_pdf.status_code == 201, rep_pdf.text
        pdf_dl = client.get(f"/api/reports/{rep_pdf.json()['id']}/download", headers=headers_a)
        assert pdf_dl.status_code == 200 and pdf_dl.content.startswith(b"%PDF")

        rep_xlsx = client.post(
            "/api/reports/generate",
            json={"project_id": proj_id, "title": "Executive Excel Audit", "format": "XLSX"},
            headers=headers_a,
        )
        assert rep_xlsx.status_code == 201, rep_xlsx.text
        xlsx_dl = client.get(f"/api/reports/{rep_xlsx.json()['id']}/download", headers=headers_a)
        assert xlsx_dl.status_code == 200 and xlsx_dl.content.startswith(b"PK")

        rep_res = client.post(
            "/api/reports/generate",
            json={"project_id": proj_id, "format": "Markdown"},
            headers=headers_a,
        )
        assert rep_res.status_code == 201, rep_res.text

        # 6. Prompts 07 & 08: Multi-Agent Orchestrator with mocked Groq JSON calls (real Pandas/RAG/Plotly/Report tools!)
        mock_responses = [
            # 1. Orchestrator planning
            {
                "intent": "Regional sales breakdown and rebate policy check",
                "plan_steps": ["Aggregate Sales by Region", "Search RAG docs", "Generate chart", "Generate report"],
                "use_data_analysis": True,
                "use_rag": True,
                "use_visualization": True,
                "use_report": True,
            },
            # 2. DataAnalysisAgent tool selection
            {
                "reasoning": "Group Sales by Region and compute overall summary",
                "tool_calls": [
                    {"tool": "aggregate_groupby", "args": {"group_by": "Region", "metric_column": "Sales", "agg": "sum", "sort_dir": "desc", "limit": 10}},
                    {"tool": "summary_statistics", "args": {"columns": ["Sales", "Units"]}},
                ],
            },
            # 3. VisualizationAgent chart planning
            {
                "charts": [
                    {"chart_type": "bar", "x_column": "Region", "y_column": "Sales", "aggregation": "sum", "title": "Total Sales by Region"}
                ]
            },
            # 4. Final synthesis
            {
                "explanation": "Regional sales analysis completed with verified Pandas aggregations and policy RAG citations.",
                "observations": [
                    "Verified regional totals computed directly from the cleaned dataset.",
                    "North region promotional rebate documented in policy.txt.",
                ],
                "suggested_questions": [
                    "Which product has the highest average sales?",
                    "Are there outliers in Units?",
                    "Compare monthly revenue trends.",
                ],
                "visualization_recommendations": [
                    {"chart_type": "Bar", "title": "Total Sales by Region", "reason": "Highlights top-performing regions."}
                ],
            },
        ]

        with patch("app.agents.groq_client.GroqClientWrapper.complete_json", side_effect=mock_responses):
            chat_res = client.post(
                "/api/analyst/chat",
                json={
                    "project_id": proj_id,
                    "dataset_id": cleaned_ds_id,
                    "question": "Compare total sales by region, check any North rebate policy, chart it, and generate a report.",
                },
                headers=headers_a,
            )
            assert chat_res.status_code == 200, chat_res.text
            chat_data = chat_res.json()
            meta = chat_data["assistant_message"]["metadata"]
            assert "DataAnalysisAgent" in meta["agents_used"]
            assert "RAGAgent" in meta["agents_used"]
            assert "VisualizationAgent" in meta["agents_used"]
            assert "ReportAgent" in meta["agents_used"]
            assert "ValidationLayer" in meta["agents_used"]
            assert len(meta["calculated_results"]) == 2
            assert len(meta["charts"]) >= 1
            assert len(meta["citations"]) >= 1
            assert meta["generated_report"] is not None
            assert meta["validation"]["status"] == "passed"

        # Verify project detail reflects all persisted resources
        proj_detail = client.get(f"/api/projects/{proj_id}", headers=headers_a)
        assert proj_detail.status_code == 200
        pd_json = proj_detail.json()
        assert len(pd_json["datasets"]) == 3  # dirty csv, xlsx, cleaned csv
        assert len(pd_json["conversations"]) == 1
        assert len(pd_json["documents"]) == 1
        assert len(pd_json["visualizations"]) >= 5
        assert len(pd_json["predictions"]) == 3
        assert len(pd_json["reports"]) >= 2

        # Prompt 14: Chat History Rename & Search + Notifications
        sess_id = pd_json["conversations"][0]["id"]
        ren_sess = client.patch(
            f"/api/analyst/sessions/{sess_id}",
            json={"title": "Q1 Regional Rebate Deep Dive"},
            headers=headers_a,
        )
        assert ren_sess.status_code == 200 and ren_sess.json()["title"] == "Q1 Regional Rebate Deep Dive"
        search_sess = client.get(f"/api/analyst/sessions?project_id={proj_id}&search=Rebate", headers=headers_a)
        assert search_sess.status_code == 200 and len(search_sess.json()) == 1

        notifs = client.get("/api/notifications", headers=headers_a)
        assert notifs.status_code == 200 and notifs.json()["unread_count"] >= 4
        first_nid = notifs.json()["notifications"][0]["id"]
        assert client.patch(f"/api/notifications/{first_nid}/read", headers=headers_a).status_code == 200
        assert client.post("/api/notifications/read-all", headers=headers_a).status_code == 200
        assert client.get("/api/notifications", headers=headers_a).json()["unread_count"] == 0

        # Prompt 15: Help & Support Ticket Submission
        sup_post = client.post(
            "/api/support",
            json={
                "category": "feedback",
                "subject": "Great PDF Export",
                "message": "The automated PDF report cover page and tables look clean.",
                "page_context": "/reports",
            },
            headers=headers_a,
        )
        assert sup_post.status_code == 201, sup_post.text
        sup_list = client.get("/api/support", headers=headers_a)
        assert sup_list.status_code == 200 and len(sup_list.json()) == 1

        # Prompt 13: User Settings, AI Preferences, Password Change, Session Revocation
        prefs_put = client.put(
            "/api/settings/preferences",
            json={
                "full_name": "Alice Updated",
                "theme_preference": "light",
                "response_style": "executive",
                "explanation_detail": "detailed",
                "rag_top_k": 8,
            },
            headers=headers_a,
        )
        assert prefs_put.status_code == 200 and prefs_put.json()["preferences"]["response_style"] == "executive"

        pw_chg = client.post(
            "/api/settings/password",
            json={"current_password": "Password123!", "new_password": "NewPassword456!"},
            headers=headers_a,
        )
        assert pw_chg.status_code == 200

        # Security & Validation Checks (Prompt 18)
        health = client.get("/health")
        assert health.status_code == 200 and health.json()["status"] == "ok"
        assert health.headers.get("x-content-type-options") == "nosniff"
        assert health.headers.get("x-frame-options") == "DENY"

        # Unauthenticated access blocked
        assert client.get("/api/projects").status_code == 401

        # Sign in with Alice's updated password
        login_res = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.com", "password": "NewPassword456!", "remember_me": False},
        )
        assert login_res.status_code == 200, login_res.text
        fresh_headers_a = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        # Invalid file upload rejected
        bad_up = client.post(
            "/api/datasets/upload",
            data={"project_id": str(proj_id)},
            files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
            headers=fresh_headers_a,
        )
        assert bad_up.status_code == 400

        # Cross-user dataset isolation
        assert client.get(f"/api/datasets/{ds_id}", headers=headers_b).status_code == 404

        # Delete dataset & delete project
        del_ds = client.delete(f"/api/datasets/{xlsx_id}", headers=fresh_headers_a)
        assert del_ds.status_code == 200
        del_proj = client.delete(f"/api/projects/{proj_id}", headers=fresh_headers_a)
        assert del_proj.status_code == 200

        # Revoke all sessions -> old token_a must return 401
        rev = client.post("/api/settings/sessions/revoke-all", headers=fresh_headers_a)
        assert rev.status_code == 200
        after_rev = client.get("/api/settings/preferences", headers=fresh_headers_a)
        assert after_rev.status_code == 401

    print("ALL END-TO-END TESTS PASSED!")


if __name__ == "__main__":
    try:
        run_all_tests()
    finally:
        shutil.rmtree(TMP_DIR, ignore_errors=True)
