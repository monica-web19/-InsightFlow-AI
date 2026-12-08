"""Professional PDF and formatted Excel (.xlsx) export builders for InsightFlow AI dashboards."""

import base64
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.data_processing.profiler import load_dataframe, profile_columns
from app.models.analytics import Analysis, Dataset, Project
from app.models.user import User


def _draw_dashboard_pdf_chrome(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(0.6 * inch, 0.42 * inch, "InsightFlow AI — Enterprise Analytics Dashboard Report")
    canvas.drawRightString(letter[0] - 0.6 * inch, 0.42 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _decode_png_data_url(data_url: str) -> bytes | None:
    if not data_url or not isinstance(data_url, str):
        return None
    if "," in data_url and data_url.startswith("data:image"):
        data_url = data_url.split(",", 1)[1]
    try:
        raw = base64.b64decode(data_url)
        return raw if len(raw) > 100 else None
    except Exception:
        return None


def _build_vector_fallback_drawing(chart: dict[str, Any]) -> Drawing | None:
    """Create a clean ReportLab bar drawing when browser PNG snapshot is not provided."""
    export_rows = chart.get("export_data") or []
    if not export_rows or not isinstance(export_rows, list):
        return None
    sample = export_rows[:10]
    keys = list(sample[0].keys())
    if len(keys) < 2:
        return None
    label_key = keys[0]
    val_key = None
    for k in keys[1:]:
        try:
            float(sample[0][k])
            val_key = k
            break
        except (TypeError, ValueError):
            continue
    if not val_key:
        return None

    labels = [str(r.get(label_key, ""))[:14] for r in sample]
    vals: list[float] = []
    for r in sample:
        try:
            vals.append(float(r.get(val_key, 0) or 0))
        except (TypeError, ValueError):
            vals.append(0.0)

    if not vals:
        return None

    drawing = Drawing(470, 160)
    bc = VerticalBarChart()
    bc.x = 45
    bc.y = 32
    bc.height = 110
    bc.width = 405
    bc.data = [vals]
    bc.categoryAxis.categoryNames = labels
    bc.categoryAxis.labels.boxAnchor = "ne"
    bc.categoryAxis.labels.angle = 20
    bc.categoryAxis.labels.fontSize = 7
    bc.valueAxis.labels.fontSize = 7
    bc.valueAxis.valueMin = min(0.0, min(vals))
    bc.bars[0].fillColor = colors.HexColor("#704477")
    drawing.add(bc)
    return drawing


def build_dashboard_pdf_bytes(
    dashboard: dict[str, Any],
    chart_images: dict[str, str] | None = None,
    title: str | None = None,
) -> bytes:
    """Render a complete, well-spaced Dashboard PDF containing KPIs, charts, and insights."""
    buf = io.BytesIO()
    dataset_name = str(dashboard.get("dataset_name") or "Dataset")
    report_title = (title or f"{dataset_name} — Analytics Dashboard").strip()

    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.65 * inch,
        title=report_title,
    )
    styles = getSampleStyleSheet()
    brand_style = ParagraphStyle(
        "DashBrand",
        parent=styles["Normal"],
        fontSize=9,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#704477"),
        spaceAfter=4,
    )
    title_style = ParagraphStyle(
        "DashTitle",
        parent=styles["Title"],
        fontSize=20,
        leading=25,
        textColor=colors.HexColor("#21152B"),
        alignment=0,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "DashMeta",
        parent=styles["BodyText"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "DashH2",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#21152B"),
        spaceBefore=12,
        spaceAfter=6,
    )
    chart_title_style = ParagraphStyle(
        "ChartTitle",
        parent=styles["Heading3"],
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#21152B"),
        spaceBefore=4,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "DashBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#29212D"),
    )

    story: list[Any] = []
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    row_count = int(dashboard.get("row_count") or 0)
    col_count = int(dashboard.get("column_count") or 0)

    # Header Block
    story.append(Paragraph("INSIGHTFLOW AI • EXECUTIVE ANALYTICS DASHBOARD", brand_style))
    story.append(Paragraph(escape(report_title), title_style))
    story.append(
        Paragraph(
            f"<b>Dataset:</b> {escape(dataset_name)} &nbsp;|&nbsp; "
            f"<b>Records:</b> {row_count:,} &nbsp;|&nbsp; "
            f"<b>Columns:</b> {col_count} &nbsp;|&nbsp; "
            f"<b>Generated:</b> {generated_at}",
            meta_style,
        )
    )

    # KPI Summary Table
    kpis = dashboard.get("kpis") or []
    if kpis:
        story.append(Paragraph("Key Performance Indicators", h2_style))
        kpi_rows = [["Metric", "Value", "Details"]]
        for k in kpis:
            kpi_rows.append(
                [
                    str(k.get("label") or ""),
                    str(k.get("value") or ""),
                    str(k.get("subtext") or ""),
                ]
            )
        kpi_table = Table(kpi_rows, colWidths=[2.2 * inch, 1.6 * inch, 3.4 * inch], repeatRows=1)
        kpi_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#21152B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (1, 1), (1, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F0E8")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(kpi_table)
        story.append(Spacer(1, 10))

    # Relevant Analytical Insights
    insights = dashboard.get("insights") or []
    if insights:
        story.append(Paragraph("Automated Dataset Insights", h2_style))
        for ins in insights:
            story.append(Paragraph(f"• {escape(str(ins))}", body_style))
            story.append(Spacer(1, 3))
        story.append(Spacer(1, 8))

    # Interactive Charts Section
    charts = dashboard.get("charts") or []
    if charts:
        story.append(Paragraph("Visual Analytics", h2_style))
        img_map = chart_images or {}
        max_w = 7.1 * inch
        max_h = 3.6 * inch

        for ch in charts:
            block: list[Any] = []
            ch_title = str(ch.get("title") or "Chart")
            ch_type = str(ch.get("chart_type") or "")
            block.append(Paragraph(f"{escape(ch_title)} <font size='8' color='#704477'>({escape(ch_type)})</font>", chart_title_style))

            raw_png = _decode_png_data_url(img_map.get(str(ch.get("id") or "")))
            if raw_png:
                img_reader = ImageReader(io.BytesIO(raw_png))
                iw, ih = img_reader.getSize()
                scale = min(max_w / max(1, iw), max_h / max(1, ih))
                block.append(RLImage(io.BytesIO(raw_png), width=iw * scale, height=ih * scale))
            else:
                drawing = _build_vector_fallback_drawing(ch)
                if drawing:
                    block.append(drawing)

            if ch.get("insight"):
                block.append(Spacer(1, 3))
                block.append(Paragraph(f"<i>Insight: {escape(str(ch['insight']))}</i>", body_style))
            block.append(Spacer(1, 12))
            story.append(KeepTogether(block))

    doc.build(story, onFirstPage=_draw_dashboard_pdf_chrome, onLaterPages=_draw_dashboard_pdf_chrome)
    return buf.getvalue()


def format_excel_worksheet(ws) -> None:
    """Apply Midnight Plum header styling, auto-fitted column widths, number/date formatting, and frozen header row."""
    header_fill = PatternFill(start_color="21152B", end_color="21152B", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, color="1E293B")
    thin_border = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="thin", color="E2E8F0"),
    )

    ws.freeze_panes = "A2"
    max_row = ws.max_row
    max_col = ws.max_column

    for col_idx in range(1, max_col + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        cell.border = thin_border

        col_letter = get_column_letter(col_idx)
        max_len = len(str(cell.value or ""))
        for row_idx in range(2, min(max_row, 250) + 1):
            c = ws.cell(row=row_idx, column=col_idx)
            c.font = body_font
            c.border = thin_border
            val = c.value
            if isinstance(val, float) and not val.is_integer():
                c.number_format = "#,##0.00"
            elif isinstance(val, int) and not isinstance(val, bool):
                c.number_format = "#,##0"
            elif isinstance(val, datetime):
                c.number_format = "yyyy-mm-dd"
            text_len = len(str(val or ""))
            if text_len > max_len:
                max_len = text_len
        ws.column_dimensions[col_letter].width = max(12, min(42, max_len + 4))


def build_dashboard_excel_bytes(
    db: Session,
    user: User,
    project: Project,
    dataset: Dataset,
    df: pd.DataFrame,
    dashboard: dict[str, Any],
) -> bytes:
    """Generate a multi-sheet formatted Excel workbook with original/cleaned data, KPIs, analysis, chart data, and insights."""
    buf = io.BytesIO()

    # Load cleaned version if available
    cleaned_df: pd.DataFrame | None = None
    if getattr(dataset, "cleaned_file_path", None):
        c_path = Path(dataset.cleaned_file_path)
        if c_path.exists():
            try:
                cleaned_df = load_dataframe(str(c_path), dataset.file_type)
            except Exception:
                cleaned_df = None

    profiles = profile_columns(df) if not df.empty else []
    stat_rows = []
    for p in profiles:
        st = p.get("stats") or {}
        stat_rows.append(
            {
                "Column": p.get("name"),
                "Semantic_Type": p.get("semantic_type"),
                "Missing_Count": p.get("null_count", 0),
                "Missing_Pct": p.get("null_pct", 0),
                "Unique_Count": p.get("unique_count", 0),
                "Mean": st.get("mean"),
                "Median": st.get("median"),
                "Std_Dev": st.get("std"),
                "Min": st.get("min"),
                "Max": st.get("max"),
            }
        )

    analyses = (
        db.query(Analysis)
        .filter(Analysis.project_id == project.id, Analysis.user_id == user.id)
        .order_by(Analysis.created_at.desc())
        .limit(10)
        .all()
    )
    ai_rows = [
        {
            "Title": a.title,
            "Mode": a.mode,
            "Summary": a.summary,
            "Created_At": a.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for a in analyses
    ]

    chart_data_rows: list[dict[str, Any]] = []
    for ch in dashboard.get("charts") or []:
        c_title = ch.get("title", "Chart")
        c_type = ch.get("chart_type", "")
        for row in (ch.get("export_data") or [])[:100]:
            if isinstance(row, dict):
                chart_data_rows.append({"Chart_Title": c_title, "Chart_Type": c_type, **row})

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        # 1. KPI Summary
        kpi_rows = [{"Metric": k.get("label"), "Value": k.get("value"), "Details": k.get("subtext")} for k in (dashboard.get("kpis") or [])]
        pd.DataFrame(kpi_rows or [{"Metric": "Dataset", "Value": dataset.name, "Details": ""}]).to_excel(
            writer, index=False, sheet_name="KPI_Summary"
        )

        # 2. Relevant Insights
        ins_rows = [{"Insight_Number": i + 1, "Finding": txt} for i, txt in enumerate(dashboard.get("insights") or [])]
        pd.DataFrame(ins_rows or [{"Insight_Number": 1, "Finding": "No insights available."}]).to_excel(
            writer, index=False, sheet_name="Relevant_Insights"
        )

        # 3. Analysis Results (Column Statistics + AI Findings)
        pd.DataFrame(stat_rows or [{"Notice": "No column statistics available"}]).to_excel(
            writer, index=False, sheet_name="Analysis_Results"
        )
        if ai_rows:
            pd.DataFrame(ai_rows).to_excel(writer, index=False, sheet_name="AI_Analysis")

        # 4. Chart Data
        pd.DataFrame(chart_data_rows or [{"Notice": "No chart tables generated"}]).to_excel(
            writer, index=False, sheet_name="Chart_Data"
        )

        # 5. Original Dataset (capped at 50k rows)
        df.head(50000).to_excel(writer, index=False, sheet_name="Original_Dataset")

        # 6. Cleaned Dataset (if available)
        if cleaned_df is not None and not cleaned_df.empty:
            cleaned_df.head(50000).to_excel(writer, index=False, sheet_name="Cleaned_Dataset")

        for ws in writer.book.worksheets:
            format_excel_worksheet(ws)

    return buf.getvalue()
