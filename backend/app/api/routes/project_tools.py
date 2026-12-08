from datetime import datetime, timezone
import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.groq_client import GroqClientWrapper, GroqServiceError
from app.api.dependencies import get_current_user
from app.api.routes.datasets import get_owned_dataset
from app.api.routes.workspaces import get_owned_project
from app.config import get_settings
from app.data_processing.ml_engine import compare_ml_models, get_available_algorithms, run_ml_task
from app.data_processing.profiler import load_dataframe
from app.data_processing.viz_engine import (
    build_plotly_visualization,
    generate_auto_dashboard,
    recommend_visualizations,
)
from app.database.session import get_db
from app.models.analytics import (
    ActivityLog,
    Analysis,
    Dataset,
    Document,
    DocumentChunk,
    MLPrediction,
    Report,
    Visualization,
)
from app.models.user import User
from app.rag.hybrid_retriever import (
    SUPPORTED_DOC_EXTENSIONS,
    HybridRAGRetriever,
    chunk_document_pages,
    extract_document_pages,
)
from app.reports.report_builder import generate_report_artifact
from app.utils.notifications import create_notification
from app.utils.storage import format_size_label, get_reports_dir, remove_file_if_exists, save_document_bytes

router = APIRouter(tags=["Project Intelligence Tools"])
settings = get_settings()
rag_retriever = HybridRAGRetriever()
groq_client = GroqClientWrapper()


# ---------------------------------------------------------------------------
# Document Knowledge Base (Hybrid RAG)
# ---------------------------------------------------------------------------

class DocumentSearchRequest(BaseModel):
    project_id: int
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=15)
    document_ids: list[int] | None = None


class DocumentAskRequest(BaseModel):
    project_id: int
    question: str = Field(..., min_length=2, max_length=1500)
    top_k: int = Field(default=6, ge=1, le=15)
    document_ids: list[int] | None = None


@router.get("/documents")
def list_documents(
    project_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document).filter(Document.user_id == current_user.id)
    if project_id is not None:
        get_owned_project(db, current_user.id, project_id)
        query = query.filter(Document.project_id == project_id)
    docs = query.order_by(Document.created_at.desc()).all()
    return {
        "configuration": rag_retriever.get_configuration(),
        "documents": [
            {
                "id": d.id,
                "project_id": d.project_id,
                "name": d.name,
                "original_filename": d.original_filename,
                "file_type": d.file_type,
                "size_label": d.size_label,
                "page_count": d.page_count,
                "chunk_count": d.chunk_count,
                "status": d.status,
                "error_message": d.error_message,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ],
    }


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    project_id: int = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(db, current_user.id, project_id)
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Document filename missing.")

    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_DOC_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported document format '{ext}'. Please upload a PDF (or DOCX/TXT/MD).",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded document is empty.")
    if len(content) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Document exceeds upload size limit.")

    file_type = ext.lstrip(".").upper()
    saved_path = save_document_bytes(current_user.id, project.id, file.filename, content)

    try:
        pages = extract_document_pages(saved_path, file_type)
        chunks = chunk_document_pages(pages)
        if not chunks:
            raise ValueError("No extractable text found in the document (scanned image PDFs without OCR are not readable).")
    except Exception as exc:
        remove_file_if_exists(str(saved_path))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Failed to process document: {exc}") from exc

    now = datetime.now(timezone.utc)
    doc = Document(
        user_id=current_user.id,
        project_id=project.id,
        name=Path(file.filename).name,
        original_filename=Path(file.filename).name,
        file_type=file_type,
        file_size_bytes=len(content),
        size_label=format_size_label(len(content)),
        file_path=str(saved_path),
        page_count=len(pages),
        chunk_count=len(chunks),
        status="indexing",
        created_at=now,
    )
    db.add(doc)
    db.flush()

    chunk_models = [
        DocumentChunk(
            user_id=current_user.id,
            project_id=project.id,
            document_id=doc.id,
            chunk_index=c["chunk_index"],
            page_number=c["page_number"],
            content=c["content"],
        )
        for c in chunks
    ]
    db.add_all(chunk_models)
    db.flush()

    try:
        rag_retriever.index_document_chunks(
            user_id=current_user.id,
            project_id=project.id,
            document=doc,
            chunks=chunk_models,
        )
        doc.status = "indexed"
    except Exception as exc:
        doc.status = "error"
        doc.error_message = f"ChromaDB indexing warning: {exc}"

    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Indexed document for Hybrid RAG: {doc.name}",
            category="rag",
            detail=f"{doc.page_count} page(s) • {len(chunks)} chunks ({doc.file_type}, {doc.size_label})",
            created_at=now,
        )
    )
    create_notification(
        db,
        current_user.id,
        title=f"Document Indexed: {doc.name}",
        message=f"{doc.page_count} page(s) and {len(chunks)} chunks indexed into ChromaDB + BM25.",
        category="rag",
        project_id=project.id,
    )
    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "project_id": doc.project_id,
        "name": doc.name,
        "file_type": doc.file_type,
        "size_label": doc.size_label,
        "page_count": doc.page_count,
        "chunk_count": doc.chunk_count,
        "status": doc.status,
        "error_message": doc.error_message,
        "created_at": doc.created_at.isoformat(),
    }


@router.post("/documents/search")
def search_documents(
    payload: DocumentSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(db, current_user.id, payload.project_id)
    hits = rag_retriever.search_project_documents(
        db=db,
        user_id=current_user.id,
        project_id=payload.project_id,
        query=payload.query,
        top_k=payload.top_k,
        document_ids=payload.document_ids,
    )
    return {"query": payload.query, "results": hits}


@router.post("/documents/ask")
def ask_documents(
    payload: DocumentAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Answer natural-language questions grounded strictly in uploaded project PDFs via Hybrid RAG + Groq."""
    project = get_owned_project(db, current_user.id, payload.project_id)
    hits = rag_retriever.search_project_documents(
        db=db,
        user_id=current_user.id,
        project_id=project.id,
        query=payload.question,
        top_k=payload.top_k,
        document_ids=payload.document_ids,
    )

    if not hits:
        return {
            "question": payload.question,
            "found_in_documents": False,
            "answer": (
                "No relevant passages were found in the uploaded documents for this project. "
                "Please upload a PDF or broaden your question."
            ),
            "citations": [],
        }

    context_blocks = [
        {
            "document_name": h["document_name"],
            "page_number": h["page_number"],
            "chunk_index": h["chunk_index"],
            "excerpt": h["excerpt"],
        }
        for h in hits
    ]

    sys_prompt = (
        "You are InsightFlow AI's Document Intelligence Assistant.\n"
        "Answer the user's question using ONLY the retrieved document excerpts below.\n"
        "RULES:\n"
        "1. Do NOT fabricate facts, numbers, or claims not present in the excerpts.\n"
        "2. Cite document names and page numbers inline, e.g., [contract.pdf, p.3].\n"
        "3. If the excerpts do NOT contain enough information to answer, set found_in_documents=false and state clearly what is missing.\n"
        "Return strictly valid JSON: {\"found_in_documents\": bool, \"answer\": string}"
    )

    try:
        res = groq_client.complete_json(
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": f"Question: {payload.question}\n\nRetrieved Passages:\n{json.dumps(context_blocks)}"},
            ],
            temperature=0.1,
            max_tokens=1400,
        )
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Document RAG Q&A: {payload.question[:110]}",
            category="rag",
            detail=f"Retrieved {len(hits)} hybrid passages",
        )
    )
    db.commit()

    return {
        "question": payload.question,
        "found_in_documents": bool(res.get("found_in_documents", True)),
        "answer": res.get("answer", ""),
        "citations": hits,
    }


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    path = doc.file_path
    name = doc.name
    pid = doc.project_id
    rag_retriever.delete_document_vectors(current_user.id, pid, doc.id)
    db.delete(doc)
    db.add(ActivityLog(user_id=current_user.id, project_id=pid, action=f"Deleted document: {name}", category="rag"))
    db.commit()
    remove_file_if_exists(path)
    return {"message": f"Document '{name}' deleted."}


# ---------------------------------------------------------------------------
# Interactive Data Visualization Studio (10 Chart Types)
# ---------------------------------------------------------------------------

class GenerateVisualizationRequest(BaseModel):
    project_id: int
    dataset_id: int
    chart_type: str = Field(
        default="bar",
        pattern="^(bar|stacked_bar|line|area|pie|donut|scatter|bubble|histogram|box|heatmap|correlation|treemap|waterfall|funnel|combo|geo)$",
    )
    x_column: str | None = None
    y_column: str | None = None
    group_by: str | None = None
    aggregation: str = Field(default="mean", pattern="^(sum|mean|median|count|min|max|none)$")
    title: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    filter_column: str | None = None
    filter_operator: str = Field(default="eq", pattern="^(eq|contains|gt|gte|lt|lte)$")
    filter_value: str | None = None


@router.get("/visualizations/auto-dashboard")
def get_auto_dashboard(
    project_id: int = Query(...),
    dataset_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Automatically compute KPIs, multiple Plotly charts, and insights for a dataset."""
    project = get_owned_project(db, current_user.id, project_id)
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    if ds.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to selected project.")
    try:
        df = load_dataframe(ds.original_file_path, ds.file_type)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to read dataset file: {exc}") from exc
    dashboard = generate_auto_dashboard(df, dataset_name=ds.name)
    dashboard["dataset_id"] = ds.id
    dashboard["project_id"] = project.id
    return dashboard


class ExportDashboardPdfRequest(BaseModel):
    project_id: int
    dataset_id: int
    title: str | None = None
    chart_images: dict[str, str] = Field(default_factory=dict)


@router.post("/visualizations/export-pdf")
def export_dashboard_pdf(
    payload: ExportDashboardPdfRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export the complete dataset analytics dashboard (KPIs, charts, insights) as a PDF."""
    from app.reports.dashboard_export import build_dashboard_pdf_bytes

    project = get_owned_project(db, current_user.id, payload.project_id)
    ds = get_owned_dataset(db, current_user.id, payload.dataset_id)
    if ds.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to selected project.")
    try:
        df = load_dataframe(ds.original_file_path, ds.file_type)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to read dataset file: {exc}") from exc

    dashboard = generate_auto_dashboard(df, dataset_name=ds.name)
    pdf_bytes = build_dashboard_pdf_bytes(dashboard, chart_images=payload.chart_images, title=payload.title)
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in ds.name).strip("_") or "dashboard"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_dashboard.pdf"'},
    )


@router.get("/visualizations/export-excel")
def export_dashboard_excel(
    project_id: int = Query(...),
    dataset_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export formatted Excel workbook containing Original/Cleaned data, KPIs, analysis, chart data, and insights."""
    from app.reports.dashboard_export import build_dashboard_excel_bytes

    project = get_owned_project(db, current_user.id, project_id)
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    if ds.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to selected project.")
    try:
        df = load_dataframe(ds.original_file_path, ds.file_type)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to read dataset file: {exc}") from exc

    dashboard = generate_auto_dashboard(df, dataset_name=ds.name)
    xlsx_bytes = build_dashboard_excel_bytes(db=db, user=current_user, project=project, dataset=ds, df=df, dashboard=dashboard)
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in ds.name).strip("_") or "dashboard"
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_workbook.xlsx"'},
    )


@router.get("/visualizations/recommendations")
def get_visualization_recommendations(
    project_id: int = Query(...),
    dataset_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(db, current_user.id, project_id)
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    if ds.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to selected project.")
    df = load_dataframe(ds.original_file_path, ds.file_type)
    return {"dataset_id": ds.id, "recommendations": recommend_visualizations(df)}


@router.get("/visualizations")
def list_visualizations(
    project_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Visualization).filter(Visualization.user_id == current_user.id)
    if project_id is not None:
        get_owned_project(db, current_user.id, project_id)
        query = query.filter(Visualization.project_id == project_id)
    items = query.order_by(Visualization.created_at.desc()).all()
    return [
        {
            "id": v.id,
            "project_id": v.project_id,
            "dataset_id": v.dataset_id,
            "title": v.title,
            "chart_type": v.chart_type,
            "insight": v.insight,
            "figure": json.loads(v.figure_json or "{}"),
            "created_at": v.created_at.isoformat(),
        }
        for v in items
    ]


@router.post("/visualizations/generate", status_code=status.HTTP_201_CREATED)
def generate_visualization(
    payload: GenerateVisualizationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    ds = get_owned_dataset(db, current_user.id, payload.dataset_id)
    if ds.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to the selected project.")

    df = load_dataframe(ds.original_file_path, ds.file_type)
    try:
        built = build_plotly_visualization(
            df=df,
            chart_type=payload.chart_type,
            x_column=payload.x_column,
            y_column=payload.y_column,
            group_by=payload.group_by,
            aggregation=payload.aggregation,
            title=payload.title,
            x_label=payload.x_label,
            y_label=payload.y_label,
            filter_column=payload.filter_column,
            filter_operator=payload.filter_operator,
            filter_value=payload.filter_value,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    viz = Visualization(
        user_id=current_user.id,
        project_id=project.id,
        dataset_id=ds.id,
        title=built["title"][:180],
        chart_type=built["chart_type"],
        insight=built["insight"],
        figure_json=json.dumps(built["figure"]),
    )
    db.add(viz)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Generated {built['chart_type']} visualization: {built['title']}",
            category="visualization",
            detail=built["insight"][:250],
        )
    )
    db.commit()
    db.refresh(viz)
    return {
        "id": viz.id,
        "project_id": viz.project_id,
        "dataset_id": viz.dataset_id,
        "title": viz.title,
        "chart_type": viz.chart_type,
        "insight": viz.insight,
        "figure": built["figure"],
        "export_data": built["export_data"],
        "created_at": viz.created_at.isoformat(),
    }


@router.delete("/visualizations/{viz_id}")
def delete_visualization(
    viz_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    viz = db.query(Visualization).filter(Visualization.id == viz_id, Visualization.user_id == current_user.id).first()
    if not viz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visualization not found.")
    db.delete(viz)
    db.commit()
    return {"message": "Visualization deleted."}


# ---------------------------------------------------------------------------
# Machine Learning Predictions & Model Comparison
# ---------------------------------------------------------------------------

class RunMLRequest(BaseModel):
    project_id: int
    dataset_id: int
    task_type: str = Field(..., pattern="^(regression|classification|clustering)$")
    algorithm: str | None = None
    target_column: str | None = None
    feature_columns: list[str] = Field(default_factory=list)
    n_clusters: int = Field(default=3, ge=2, le=8)
    test_size: float = Field(default=0.25, ge=0.15, le=0.4)
    title: str | None = None


class CompareMLRequest(BaseModel):
    project_id: int
    dataset_id: int
    task_type: str = Field(..., pattern="^(regression|classification)$")
    target_column: str
    feature_columns: list[str] = Field(default_factory=list)
    test_size: float = Field(default=0.25, ge=0.15, le=0.4)


@router.get("/predictions/algorithms")
def list_ml_algorithms():
    """Return supported ML algorithms grouped by task type."""
    return get_available_algorithms()


@router.get("/predictions")
def list_predictions(
    project_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(MLPrediction).filter(MLPrediction.user_id == current_user.id)
    if project_id is not None:
        get_owned_project(db, current_user.id, project_id)
        query = query.filter(MLPrediction.project_id == project_id)
    items = query.order_by(MLPrediction.created_at.desc()).all()
    return [
        {
            "id": m.id,
            "project_id": m.project_id,
            "dataset_id": m.dataset_id,
            "title": m.title,
            "task_type": m.task_type,
            "target_column": m.target_column,
            "feature_columns": json.loads(m.feature_columns_json or "[]"),
            "algorithm": m.algorithm,
            "metrics": json.loads(m.metrics_json or "{}"),
            "predictions_preview": json.loads(m.predictions_preview_json or "[]"),
            "feature_importance": json.loads(m.feature_importance_json or "[]"),
            "charts": json.loads(m.charts_json or "{}"),
            "comparison": json.loads(m.comparison_json or "[]"),
            "plain_summary": m.plain_summary,
            "created_at": m.created_at.isoformat(),
        }
        for m in items
    ]


@router.post("/predictions/run", status_code=status.HTTP_201_CREATED)
def execute_ml_prediction(
    payload: RunMLRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    ds = get_owned_dataset(db, current_user.id, payload.dataset_id)
    if ds.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to the selected project.")

    df = load_dataframe(ds.original_file_path, ds.file_type)
    try:
        result = run_ml_task(
            df=df,
            task_type=payload.task_type,
            algorithm=payload.algorithm,
            target_column=payload.target_column,
            feature_columns=payload.feature_columns or None,
            n_clusters=payload.n_clusters,
            test_size=payload.test_size,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    title = payload.title or f"{result['task_type'].title()}: {payload.target_column or ds.name} ({result['algorithm']})"
    pred = MLPrediction(
        user_id=current_user.id,
        project_id=project.id,
        dataset_id=ds.id,
        title=title,
        task_type=result["task_type"],
        target_column=result["target_column"],
        feature_columns_json=json.dumps(result["feature_columns"]),
        algorithm=result["algorithm"],
        metrics_json=json.dumps(result["metrics"]),
        predictions_preview_json=json.dumps(result["predictions_preview"]),
        feature_importance_json=json.dumps(result["feature_importance"]),
        charts_json=json.dumps(result.get("charts") or {}),
        comparison_json="[]",
        plain_summary=result.get("plain_summary", ""),
    )
    db.add(pred)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Trained ML model: {title}",
            category="ml",
            detail=result.get("plain_summary", "")[:250],
        )
    )
    create_notification(
        db,
        current_user.id,
        title=f"ML Model Trained: {result['algorithm']}",
        message=result.get("plain_summary", "")[:240],
        category="ml",
        project_id=project.id,
    )
    db.commit()
    db.refresh(pred)
    return {
        "id": pred.id,
        "project_id": pred.project_id,
        "dataset_id": pred.dataset_id,
        "title": pred.title,
        **result,
        "comparison": [],
        "created_at": pred.created_at.isoformat(),
    }


@router.post("/predictions/compare", status_code=status.HTTP_201_CREATED)
def compare_ml_prediction_models(
    payload: CompareMLRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    ds = get_owned_dataset(db, current_user.id, payload.dataset_id)
    if ds.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to the selected project.")

    df = load_dataframe(ds.original_file_path, ds.file_type)
    try:
        comp = compare_ml_models(
            df=df,
            task_type=payload.task_type,
            target_column=payload.target_column,
            feature_columns=payload.feature_columns or None,
            test_size=payload.test_size,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    best = comp["best_run"]
    charts = {**(best.get("charts") or {}), "comparison": comp["comparison_chart"]}
    title = f"Model Comparison ({best['task_type'].title()}): {payload.target_column} — Best: {best['algorithm']}"

    pred = MLPrediction(
        user_id=current_user.id,
        project_id=project.id,
        dataset_id=ds.id,
        title=title,
        task_type=best["task_type"],
        target_column=best["target_column"],
        feature_columns_json=json.dumps(best["feature_columns"]),
        algorithm=best["algorithm"],
        metrics_json=json.dumps(best["metrics"]),
        predictions_preview_json=json.dumps(best["predictions_preview"]),
        feature_importance_json=json.dumps(best["feature_importance"]),
        charts_json=json.dumps(charts),
        comparison_json=json.dumps(comp["comparison"]),
        plain_summary=best.get("plain_summary", ""),
    )
    db.add(pred)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Compared {len(comp['comparison'])} ML models for {payload.target_column}",
            category="ml",
            detail=f"Best model: {best['algorithm']}",
        )
    )
    db.commit()
    db.refresh(pred)
    return {
        "id": pred.id,
        "project_id": pred.project_id,
        "dataset_id": pred.dataset_id,
        "title": pred.title,
        **best,
        "charts": charts,
        "comparison": comp["comparison"],
        "created_at": pred.created_at.isoformat(),
    }


@router.get("/predictions/{pred_id}/export")
def export_prediction_csv(
    pred_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download prediction results as a CSV file."""
    import io
    import pandas as pd

    pred = db.query(MLPrediction).filter(MLPrediction.id == pred_id, MLPrediction.user_id == current_user.id).first()
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction record not found.")
    rows = json.loads(pred.predictions_preview_json or "[]")
    if not rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No prediction rows available to export.")
    csv_text = pd.DataFrame(rows).to_csv(index=False)
    filename = f"predictions_{pred.id}_{pred.task_type}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/predictions/{pred_id}")
def delete_prediction(
    pred_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pred = db.query(MLPrediction).filter(MLPrediction.id == pred_id, MLPrediction.user_id == current_user.id).first()
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction record not found.")
    db.delete(pred)
    db.commit()
    return {"message": "Prediction deleted."}


# ---------------------------------------------------------------------------
# Project Reports
# ---------------------------------------------------------------------------

class GenerateReportRequest(BaseModel):
    project_id: int
    title: str | None = None
    format: str = Field(default="PDF", pattern="^(PDF|XLSX|Markdown|HTML|JSON)$")


@router.get("/reports")
def list_reports(
    project_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Report).filter(Report.user_id == current_user.id)
    if project_id is not None:
        get_owned_project(db, current_user.id, project_id)
        query = query.filter(Report.project_id == project_id)
    items = query.order_by(Report.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "project_id": r.project_id,
            "title": r.title,
            "format": r.format,
            "content": r.content,
            "created_at": r.created_at.isoformat(),
        }
        for r in items
    ]


@router.post("/reports/generate", status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: GenerateReportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    title = (payload.title or f"{project.name} — Intelligence Report").strip()
    reports_dir = get_reports_dir(current_user.id, project.id)
    preview_md, _, _, file_path = generate_report_artifact(
        db=db,
        user=current_user,
        project=project,
        title=title,
        fmt=payload.format,
        reports_dir=reports_dir,
    )

    report = Report(
        user_id=current_user.id,
        project_id=project.id,
        title=title,
        format=payload.format,
        content=preview_md,
        file_path=file_path,
    )
    db.add(report)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Generated {payload.format} report: {title}",
            category="report",
            detail=f"Saved for project '{project.name}'",
        )
    )
    create_notification(
        db,
        current_user.id,
        title=f"Report Generated ({payload.format})",
        message=f"'{title}' is ready for preview and download.",
        category="report",
        project_id=project.id,
    )
    db.commit()
    db.refresh(report)
    return {
        "id": report.id,
        "project_id": report.project_id,
        "title": report.title,
        "format": report.format,
        "content": report.content,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    ext_map = {"PDF": ".pdf", "XLSX": ".xlsx", "JSON": ".json", "HTML": ".html", "Markdown": ".md"}
    media_map = {
        "PDF": "application/pdf",
        "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "JSON": "application/json",
        "HTML": "text/html",
        "Markdown": "text/markdown",
    }
    ext = ext_map.get(report.format, ".md")
    media = media_map.get(report.format, "text/markdown")
    filename = f"{report.title.replace(' ', '_')}{ext}"
    if report.file_path and Path(report.file_path).exists():
        return FileResponse(path=report.file_path, filename=filename, media_type=media)
    return Response(
        content=report.content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/reports/{report_id}")
def delete_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    path = report.file_path
    db.delete(report)
    db.commit()
    remove_file_if_exists(path)
    return {"message": "Report deleted."}
