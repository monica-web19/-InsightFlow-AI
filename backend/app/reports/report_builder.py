"""Automated professional PDF, Excel (XLSX), Markdown, HTML, and JSON report builder."""

from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any
import pandas as pd
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.models.analytics import (
    Analysis,
    CleaningRun,
    Dataset,
    Document,
    MLPrediction,
    Project,
    Visualization,
)
from app.models.user import User


def collect_project_report_data(
    db: Session,
    user: User,
    project: Project,
    title: str,
) -> dict[str, Any]:
    """Gather all verified project datasets, cleaning runs, stats, AI analyses, charts, and ML results."""
    datasets = (
        db.query(Dataset)
        .filter(Dataset.project_id == project.id, Dataset.user_id == user.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    cleaning_runs = (
        db.query(CleaningRun)
        .filter(CleaningRun.project_id == project.id, CleaningRun.user_id == user.id)
        .order_by(CleaningRun.created_at.desc())
        .all()
    )
    analyses = (
        db.query(Analysis)
        .filter(Analysis.project_id == project.id, Analysis.user_id == user.id)
        .order_by(Analysis.created_at.desc())
        .limit(15)
        .all()
    )
    visualizations = (
        db.query(Visualization)
        .filter(Visualization.project_id == project.id, Visualization.user_id == user.id)
        .order_by(Visualization.created_at.desc())
        .limit(15)
        .all()
    )
    predictions = (
        db.query(MLPrediction)
        .filter(MLPrediction.project_id == project.id, MLPrediction.user_id == user.id)
        .order_by(MLPrediction.created_at.desc())
        .limit(10)
        .all()
    )
    documents = (
        db.query(Document)
        .filter(Document.project_id == project.id, Document.user_id == user.id)
        .order_by(Document.created_at.desc())
        .all()
    )

    # Exploratory & Statistical findings from stored dataset profiles
    eda_rows: list[dict[str, Any]] = []
    stat_findings: list[str] = []
    quality_rows: list[dict[str, Any]] = []

    for ds in datasets:
        q = json.loads(ds.quality_summary_json or "{}")
        quality_rows.append(
            {
                "dataset": ds.name,
                "version": "Cleaned" if ds.is_cleaned else "Original",
                "quality_score": f"{q.get('quality_score', 'N/A')}/100",
                "missing_cells": q.get("missing_cells", 0),
                "duplicate_rows": q.get("duplicate_rows", 0),
                "issues": q.get("issue_count", 0),
            }
        )
        cols = json.loads(ds.columns_json or "[]")
        for c in cols[:15]:
            stats = c.get("stats") or {}
            eda_rows.append(
                {
                    "dataset": ds.name,
                    "column": c.get("name"),
                    "type": c.get("semantic_type"),
                    "missing": f"{c.get('null_count', 0)} ({c.get('null_pct', 0)}%)",
                    "unique": c.get("unique_count", 0),
                    "mean_or_top": stats.get("mean")
                    if stats
                    else (
                        c["top_values"][0]["value"]
                        if c.get("top_values")
                        else "—"
                    ),
                }
            )
            if stats and stats.get("mean") is not None:
                stat_findings.append(
                    f"{ds.name} -> {c['name']}: mean={stats.get('mean')}, median={stats.get('median')}, "
                    f"min={stats.get('min')}, max={stats.get('max')}, std={stats.get('std')}"
                )

    cleaning_rows: list[dict[str, Any]] = []
    for run in cleaning_runs:
        ops = json.loads(run.operations_json or "[]")
        cleaning_rows.append(
            {
                "rows": f"{run.original_rows} -> {run.cleaned_rows}",
                "missing": f"{run.missing_before} -> {run.missing_after}",
                "duplicates": f"{run.duplicates_before} -> {run.duplicates_after}",
                "operations": "; ".join(op.get("detail", op.get("operation", "")) for op in ops[:5]) or "Standardized",
                "date": run.created_at.strftime("%Y-%m-%d %H:%M"),
            }
        )

    # Verified Conclusions & Recommendations (strictly derived from actual data)
    conclusions: list[str] = []
    recommendations: list[str] = []

    if datasets:
        total_rows = sum(d.row_count for d in datasets)
        conclusions.append(
            f"The project contains {len(datasets)} dataset(s) totaling {total_rows:,} rows across "
            f"{sum(1 for d in datasets if d.is_cleaned)} cleaned and {sum(1 for d in datasets if not d.is_cleaned)} original version(s)."
        )
    else:
        conclusions.append("No datasets have been uploaded to this project yet.")
        recommendations.append("Upload CSV or Excel datasets to begin automated profiling and analysis.")

    if quality_rows:
        high_missing = [q["dataset"] for q in quality_rows if isinstance(q["missing_cells"], int) and q["missing_cells"] > 0]
        if high_missing and not cleaning_runs:
            recommendations.append(
                f"Run Automatic Data Cleaning on {', '.join(high_missing[:3])} to resolve missing values and quality issues."
            )
    if cleaning_runs:
        conclusions.append(
            f"{len(cleaning_runs)} automated cleaning run(s) preserved original files while producing cleaned datasets."
        )
    if analyses:
        conclusions.append(f"{len(analyses)} AI Analyst investigation(s) were executed using verified Pandas/NumPy tools.")
    else:
        recommendations.append("Use the Groq AI Analyst to extract natural-language statistical insights.")

    if visualizations:
        conclusions.append(f"{len(visualizations)} interactive Plotly visualization(s) were generated and saved.")
    else:
        recommendations.append("Generate interactive Plotly charts in Visualization Studio to inspect distributions and trends.")

    if predictions:
        best_pred = predictions[0]
        conclusions.append(
            f"Machine learning evaluation completed ({best_pred.algorithm}): {best_pred.plain_summary or best_pred.metrics_json}"
        )
    elif datasets:
        recommendations.append("Train and compare Scikit-learn models in ML Predictions to evaluate predictive signal.")

    if documents:
        conclusions.append(f"{len(documents)} document(s) are indexed in the Hybrid RAG knowledge base.")

    return {
        "title": title,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "author": user.full_name,
        "author_email": user.email,
        "project": {
            "id": project.id,
            "name": project.name,
            "description": project.description or "No description provided.",
            "category": project.category,
            "created_at": project.created_at.strftime("%Y-%m-%d"),
        },
        "datasets": [
            {
                "name": d.name,
                "format": d.file_type,
                "version": "Cleaned" if d.is_cleaned else "Original",
                "rows": d.row_count,
                "columns": d.column_count,
                "size": d.size_label,
                "uploaded": d.created_at.strftime("%Y-%m-%d"),
            }
            for d in datasets
        ],
        "quality_summary": quality_rows,
        "cleaning_operations": cleaning_rows,
        "eda_table": eda_rows[:25],
        "statistical_findings": stat_findings[:20],
        "ai_insights": [
            {
                "title": a.title,
                "mode": a.mode,
                "summary": a.summary,
                "date": a.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for a in analyses
        ],
        "visualizations": [
            {"title": v.title, "chart_type": v.chart_type, "insight": v.insight}
            for v in visualizations
        ],
        "ml_results": [
            {
                "title": m.title,
                "algorithm": m.algorithm,
                "task_type": m.task_type,
                "metrics": json.loads(m.metrics_json or "{}"),
                "plain_summary": m.plain_summary,
            }
            for m in predictions
        ],
        "documents": [
            {"name": doc.name, "type": doc.file_type, "pages": doc.page_count, "chunks": doc.chunk_count}
            for doc in documents
        ],
        "conclusions": conclusions,
        "recommendations": recommendations or ["Continue monitoring dataset quality and refreshing models as new data arrives."],
    }


def render_markdown_preview(data: dict[str, Any]) -> str:
    """Render all 12 sections into clean Markdown for preview and Markdown download."""
    p = data["project"]
    lines = [
        f"# {data['title']}",
        f"**Generated:** {data['generated_at']}  |  **Author:** {data['author']}",
        "",
        "## 1. Project Information",
        f"- **Project Name:** {p['name']}",
        f"- **Category:** {p['category']}",
        f"- **Created:** {p['created_at']}",
        f"- **Description:** {p['description']}",
        "",
        "## 2. Dataset Description",
    ]
    if data["datasets"]:
        for d in data["datasets"]:
            lines.append(
                f"- **{d['name']}** ({d['format']}, {d['version']}): {d['rows']:,} rows × {d['columns']} cols ({d['size']}, uploaded {d['uploaded']})"
            )
    else:
        lines.append("- No datasets uploaded.")

    lines.extend(["", "## 3. Data Quality Summary"])
    if data["quality_summary"]:
        for q in data["quality_summary"]:
            lines.append(
                f"- **{q['dataset']}** ({q['version']}): Quality {q['quality_score']} | Missing: {q['missing_cells']} | Duplicates: {q['duplicate_rows']} | Issues: {q['issues']}"
            )
    else:
        lines.append("- No quality inspection records.")

    lines.extend(["", "## 4. Data Cleaning Operations"])
    if data["cleaning_operations"]:
        for cl in data["cleaning_operations"]:
            lines.append(f"- [{cl['date']}] Rows {cl['rows']}, Missing {cl['missing']}, Duplicates {cl['duplicates']} — {cl['operations']}")
    else:
        lines.append("- No automated cleaning runs recorded.")

    lines.extend(["", "## 5. Exploratory Data Analysis & Statistical Findings"])
    if data["statistical_findings"]:
        for sf in data["statistical_findings"][:12]:
            lines.append(f"- {sf}")
    else:
        lines.append("- No numeric summary statistics available.")

    lines.extend(["", "## 6. AI-Generated Insights"])
    if data["ai_insights"]:
        for ai in data["ai_insights"]:
            lines.append(f"### {ai['title']} ({ai['mode']})")
            lines.append(ai["summary"] or "Completed.")
            lines.append("")
    else:
        lines.append("- No AI Analyst sessions recorded yet.")

    lines.extend(["", "## 7. Visualizations"])
    if data["visualizations"]:
        for v in data["visualizations"]:
            lines.append(f"- **{v['title']}** ({v['chart_type']}): {v['insight'] or 'Saved Plotly chart'}")
    else:
        lines.append("- No visualizations saved yet.")

    lines.extend(["", "## 8. Machine Learning Results"])
    if data["ml_results"]:
        for m in data["ml_results"]:
            lines.append(f"- **{m['title']}** ({m['algorithm']}): {m['plain_summary'] or m['metrics']}")
    else:
        lines.append("- No ML experiments recorded yet.")

    lines.extend(["", "## 9. Conclusions"])
    for c in data["conclusions"]:
        lines.append(f"- {c}")

    lines.extend(["", "## 10. Recommendations"])
    for r in data["recommendations"]:
        lines.append(f"- {r}")

    return "\n".join(lines)


def _draw_pdf_page_chrome(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(0.75 * inch, 0.5 * inch, "InsightFlow AI — Automated Analytics Intelligence Report")
    canvas.drawRightString(letter[0] - 0.75 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _styled_table(rows: list[list[str]], col_widths=None) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4C1D95")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def build_pdf_bytes(data: dict[str, Any]) -> bytes:
    """Generate a multi-page ReportLab PDF with cover page, tables, chart, and page numbers."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=data["title"],
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CoverTitle", parent=styles["Title"], fontSize=24, leading=30, textColor=colors.HexColor("#1E1B4B"), spaceAfter=14
    )
    h1_style = ParagraphStyle(
        "SectionH1", parent=styles["Heading1"], fontSize=14, leading=18, textColor=colors.HexColor("#4C1D95"), spaceBefore=14, spaceAfter=6
    )
    body_style = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=9.5, leading=14, textColor=colors.HexColor("#1E293B"))
    meta_style = ParagraphStyle("Meta", parent=styles["BodyText"], fontSize=10, leading=15, textColor=colors.HexColor("#475569"))

    story: list[Any] = []

    # Cover Page
    story.append(Spacer(1, 1.4 * inch))
    story.append(Paragraph("INSIGHTFLOW AI", ParagraphStyle("Brand", parent=styles["Normal"], fontSize=11, textColor=colors.HexColor("#7C3AED"), fontName="Helvetica-Bold", spaceAfter=10)))
    story.append(Paragraph(data["title"], title_style))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph(f"<b>Project:</b> {data['project']['name']}", meta_style))
    story.append(Paragraph(f"<b>Category:</b> {data['project']['category']}", meta_style))
    story.append(Paragraph(f"<b>Prepared For:</b> {data['author']} ({data['author_email']})", meta_style))
    story.append(Paragraph(f"<b>Generated At:</b> {data['generated_at']}", meta_style))
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph(data["project"]["description"], body_style))
    story.append(PageBreak())

    # 1. Project Information & Dataset Description
    story.append(Paragraph("1. Project Information & Datasets", h1_style))
    story.append(Paragraph(f"Project <b>{data['project']['name']}</b> (created {data['project']['created_at']}): {data['project']['description']}", body_style))
    story.append(Spacer(1, 8))
    if data["datasets"]:
        ds_table = [["Dataset", "Format", "Version", "Rows", "Cols", "Size"]]
        for d in data["datasets"]:
            ds_table.append([d["name"][:32], d["format"], d["version"], f"{d['rows']:,}", str(d["columns"]), d["size"]])
        story.append(_styled_table(ds_table, [2.1 * inch, 0.7 * inch, 0.8 * inch, 0.8 * inch, 0.6 * inch, 0.8 * inch]))
    else:
        story.append(Paragraph("No datasets uploaded yet.", body_style))

    # 2. Data Quality & Cleaning Operations
    story.append(Paragraph("2. Data Quality Summary & Cleaning Operations", h1_style))
    if data["quality_summary"]:
        q_table = [["Dataset", "Version", "Score", "Missing", "Duplicates", "Issues"]]
        for q in data["quality_summary"]:
            q_table.append([q["dataset"][:30], q["version"], str(q["quality_score"]), str(q["missing_cells"]), str(q["duplicate_rows"]), str(q["issues"])])
        story.append(_styled_table(q_table, [2.2 * inch, 0.8 * inch, 0.8 * inch, 0.8 * inch, 0.9 * inch, 0.7 * inch]))
        story.append(Spacer(1, 8))
    if data["cleaning_operations"]:
        for cl in data["cleaning_operations"]:
            story.append(Paragraph(f"• <b>[{cl['date']}]</b> Rows {cl['rows']}, Missing {cl['missing']}, Duplicates {cl['duplicates']} — {cl['operations']}", body_style))
    else:
        story.append(Paragraph("No automated cleaning runs recorded.", body_style))

    # 3. Exploratory Data Analysis & Statistical Findings
    story.append(Paragraph("3. Exploratory Data Analysis & Statistical Findings", h1_style))
    if data["eda_table"]:
        eda_rows = [["Dataset", "Column", "Type", "Missing", "Unique", "Mean / Top"]]
        for r in data["eda_table"][:14]:
            eda_rows.append([str(r["dataset"])[:18], str(r["column"])[:18], str(r["type"]), str(r["missing"]), str(r["unique"]), str(r["mean_or_top"])[:16]])
        story.append(_styled_table(eda_rows, [1.3 * inch, 1.3 * inch, 0.9 * inch, 1.0 * inch, 0.6 * inch, 1.1 * inch]))
        story.append(Spacer(1, 8))
    for sf in data["statistical_findings"][:10]:
        story.append(Paragraph(f"• {sf}", body_style))

    # Optional Bar Chart of Dataset Row Counts when datasets exist
    if data["datasets"]:
        story.append(Spacer(1, 10))
        drawing = Drawing(420, 140)
        bc = VerticalBarChart()
        bc.x = 40
        bc.y = 25
        bc.height = 95
        bc.width = 350
        bc.data = [[d["rows"] for d in data["datasets"][:6]]]
        bc.categoryAxis.categoryNames = [d["name"][:12] for d in data["datasets"][:6]]
        bc.bars[0].fillColor = colors.HexColor("#7C3AED")
        bc.valueAxis.valueMin = 0
        drawing.add(bc)
        story.append(drawing)

    # 4. AI-Generated Insights
    story.append(Paragraph("4. AI-Generated Insights", h1_style))
    if data["ai_insights"]:
        for ai in data["ai_insights"][:6]:
            story.append(Paragraph(f"<b>{ai['title']}</b> ({ai['mode']}, {ai['date']})", body_style))
            story.append(Paragraph((ai["summary"] or "")[:700].replace("\n", "<br/>"), body_style))
            story.append(Spacer(1, 6))
    else:
        story.append(Paragraph("No AI Analyst sessions recorded yet.", body_style))

    # 5. Visualizations
    story.append(Paragraph("5. Visualizations", h1_style))
    if data["visualizations"]:
        for v in data["visualizations"]:
            story.append(Paragraph(f"• <b>{v['title']}</b> ({v['chart_type']}): {v['insight']}", body_style))
    else:
        story.append(Paragraph("No saved visualizations.", body_style))

    # 6. Machine Learning Results
    story.append(Paragraph("6. Machine Learning Results", h1_style))
    if data["ml_results"]:
        for m in data["ml_results"]:
            story.append(Paragraph(f"• <b>{m['title']}</b> ({m['algorithm']}): {m['plain_summary'] or json.dumps(m['metrics'])}", body_style))
    else:
        story.append(Paragraph("No ML experiments recorded.", body_style))

    # 7. Conclusions & Recommendations
    story.append(Paragraph("7. Conclusions", h1_style))
    for c in data["conclusions"]:
        story.append(Paragraph(f"• {c}", body_style))

    story.append(Paragraph("8. Recommendations", h1_style))
    for r in data["recommendations"]:
        story.append(Paragraph(f"• {r}", body_style))

    doc.build(story, onFirstPage=_draw_pdf_page_chrome, onLaterPages=_draw_pdf_page_chrome)
    return buf.getvalue()


def build_excel_bytes(data: dict[str, Any]) -> bytes:
    """Generate a multi-sheet Excel (.xlsx) workbook from verified project records."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame(
            [
                {"Field": "Report Title", "Value": data["title"]},
                {"Field": "Project", "Value": data["project"]["name"]},
                {"Field": "Category", "Value": data["project"]["category"]},
                {"Field": "Author", "Value": data["author"]},
                {"Field": "Generated At", "Value": data["generated_at"]},
            ]
        ).to_excel(writer, index=False, sheet_name="Overview")

        pd.DataFrame(data["datasets"] or [{"Notice": "No datasets"}]).to_excel(writer, index=False, sheet_name="Datasets")
        pd.DataFrame(data["quality_summary"] or [{"Notice": "No quality records"}]).to_excel(
            writer, index=False, sheet_name="Quality_Summary"
        )
        pd.DataFrame(data["cleaning_operations"] or [{"Notice": "No cleaning runs"}]).to_excel(
            writer, index=False, sheet_name="Cleaning_Ops"
        )
        pd.DataFrame(data["eda_table"] or [{"Notice": "No EDA stats"}]).to_excel(writer, index=False, sheet_name="EDA_Stats")
        pd.DataFrame(data["ai_insights"] or [{"Notice": "No AI insights"}]).to_excel(
            writer, index=False, sheet_name="AI_Insights"
        )
        pd.DataFrame(
            [
                {"Title": m["title"], "Algorithm": m["algorithm"], "Summary": m["plain_summary"], "Metrics": json.dumps(m["metrics"])}
                for m in data["ml_results"]
            ]
            or [{"Notice": "No ML results"}]
        ).to_excel(writer, index=False, sheet_name="ML_Results")
        pd.DataFrame(
            [{"Type": "Conclusion", "Text": c} for c in data["conclusions"]]
            + [{"Type": "Recommendation", "Text": r} for r in data["recommendations"]]
        ).to_excel(writer, index=False, sheet_name="Conclusions_Recs")

        from app.reports.dashboard_export import format_excel_worksheet

        for ws in writer.book.worksheets:
            format_excel_worksheet(ws)
    return buf.getvalue()


def generate_report_artifact(
    db: Session,
    user: User,
    project: Project,
    title: str,
    fmt: str,
    reports_dir: Path,
) -> tuple[str, bytes, str, str]:
    """Build report in PDF, XLSX, Markdown, HTML, or JSON and return (preview_text, file_bytes, ext, saved_path)."""
    data = collect_project_report_data(db, user, project, title)
    preview_md = render_markdown_preview(data)
    ts = int(datetime.now(timezone.utc).timestamp())

    fmt_upper = fmt.upper()
    if fmt_upper == "PDF":
        raw_bytes = build_pdf_bytes(data)
        ext = ".pdf"
    elif fmt_upper == "XLSX":
        raw_bytes = build_excel_bytes(data)
        ext = ".xlsx"
    elif fmt_upper == "JSON":
        raw_bytes = json.dumps(data, indent=2).encode("utf-8")
        ext = ".json"
        preview_md = raw_bytes.decode("utf-8")
    elif fmt_upper == "HTML":
        escaped = preview_md.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        html = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<title>{title}</title>"
            "<style>body{font-family:Inter,system-ui,sans-serif;max-width:900px;margin:40px auto;padding:0 24px;line-height:1.6;color:#0f172a}"
            "pre{white-space:pre-wrap;background:#f8fafc;padding:24px;border-radius:12px;border:1px solid #e2e8f0}</style>"
            f"</head><body><h1>{title}</h1><pre>{escaped}</pre></body></html>"
        )
        raw_bytes = html.encode("utf-8")
        ext = ".html"
        preview_md = html
    else:
        raw_bytes = preview_md.encode("utf-8")
        ext = ".md"

    out_path = reports_dir / f"report_{ts}{ext}"
    out_path.write_bytes(raw_bytes)
    return preview_md, raw_bytes, ext, str(out_path)
