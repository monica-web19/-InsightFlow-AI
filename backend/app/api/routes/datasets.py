from datetime import datetime, timezone
import io
import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
import pandas as pd
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.routes.workspaces import get_owned_project
from app.config import get_settings
from app.data_processing.cleaner import apply_cleaning_pipeline, inspect_data_quality
from app.data_processing.profiler import (
    SUPPORTED_EXTENSIONS,
    load_dataframe,
    preview_dataframe,
    profile_columns,
)
from app.database.session import get_db
from app.models.analytics import ActivityLog, CleaningRun, Dataset
from app.models.user import User
from app.schemas.dataset import DatasetCleanRequest, DatasetDetailResponse, DatasetRenameRequest
from app.utils.notifications import create_notification
from app.utils.storage import (
    format_size_label,
    remove_file_if_exists,
    save_dataset_bytes,
)

router = APIRouter(prefix="/datasets", tags=["Datasets & Cleaning"])
settings = get_settings()


def get_owned_dataset(db: Session, user_id: int, dataset_id: int) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.user_id == user_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    return ds


def _serialize_dataset(db: Session, ds: Dataset, include_runs: bool = False) -> dict:
    child_cleaned = (
        db.query(Dataset)
        .filter(Dataset.parent_dataset_id == ds.id, Dataset.user_id == ds.user_id)
        .order_by(Dataset.created_at.desc())
        .first()
    )
    runs_list = []
    if include_runs:
        runs = (
            db.query(CleaningRun)
            .filter(
                (CleaningRun.source_dataset_id == ds.id) | (CleaningRun.cleaned_dataset_id == ds.id),
                CleaningRun.user_id == ds.user_id,
            )
            .order_by(CleaningRun.created_at.desc())
            .all()
        )
        runs_list = [
            {
                "id": r.id,
                "source_dataset_id": r.source_dataset_id,
                "cleaned_dataset_id": r.cleaned_dataset_id,
                "original_rows": r.original_rows,
                "cleaned_rows": r.cleaned_rows,
                "original_columns": r.original_columns,
                "cleaned_columns": r.cleaned_columns,
                "missing_before": r.missing_before,
                "missing_after": r.missing_after,
                "duplicates_before": r.duplicates_before,
                "duplicates_after": r.duplicates_after,
                "issues": json.loads(r.issues_json or "[]"),
                "operations": json.loads(r.operations_json or "[]"),
                "before_summary": json.loads(r.before_summary_json or "{}"),
                "after_summary": json.loads(r.after_summary_json or "{}"),
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ]

    return {
        "id": ds.id,
        "project_id": ds.project_id,
        "name": ds.name,
        "original_filename": ds.original_filename or ds.name,
        "file_type": ds.file_type,
        "row_count": ds.row_count,
        "column_count": ds.column_count,
        "file_size_bytes": ds.file_size_bytes,
        "size_label": ds.size_label,
        "status": ds.status,
        "is_cleaned": ds.is_cleaned,
        "parent_dataset_id": ds.parent_dataset_id,
        "has_cleaned_version": bool(child_cleaned or ds.cleaned_file_path),
        "cleaned_dataset_id": child_cleaned.id if child_cleaned else (ds.id if ds.is_cleaned else None),
        "columns": json.loads(ds.columns_json or "[]"),
        "quality_summary": json.loads(ds.quality_summary_json or "{}"),
        "cleaning_runs": runs_list,
        "created_at": ds.created_at,
        "updated_at": ds.updated_at or ds.created_at,
    }


@router.get("")
def list_datasets(
    project_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List datasets owned by the current user, optionally scoped to a project."""
    query = db.query(Dataset).filter(Dataset.user_id == current_user.id)
    if project_id is not None:
        get_owned_project(db, current_user.id, project_id)
        query = query.filter(Dataset.project_id == project_id)
    if search and search.strip():
        query = query.filter(Dataset.name.ilike(f"%{search.strip()}%"))
    items = query.order_by(Dataset.created_at.desc()).all()
    return [_serialize_dataset(db, d, include_runs=False) for d in items]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    project_id: int = Form(...),
    name: str | None = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a CSV, XLSX, or XLS dataset into a project, profile it, and inspect quality."""
    project = get_owned_project(db, current_user.id, project_id)

    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file must have a filename.")

    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext or 'unknown'}'. Please upload a CSV, XLSX, or XLS file.",
        )

    content = await file.read()
    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {settings.max_upload_size_mb} MB upload limit.",
        )

    file_type = ext.lstrip(".").upper()
    saved_path = save_dataset_bytes(
        user_id=current_user.id,
        project_id=project.id,
        filename=file.filename,
        content=content,
        subdir="original",
    )

    try:
        df = load_dataframe(saved_path, file_type)
        if df.empty and len(df.columns) == 0:
            raise ValueError("The uploaded file contains no columns or data.")
        col_profiles = profile_columns(df)
        quality = inspect_data_quality(df)
        preview = preview_dataframe(df, page=1, page_size=25)
    except Exception as exc:
        remove_file_if_exists(str(saved_path))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse {file_type} dataset: {exc}",
        ) from exc

    now = datetime.now(timezone.utc)
    display_name = (name or Path(file.filename).name).strip()
    dataset = Dataset(
        user_id=current_user.id,
        project_id=project.id,
        name=display_name,
        original_filename=Path(file.filename).name,
        file_type=file_type,
        row_count=int(df.shape[0]),
        column_count=int(df.shape[1]),
        file_size_bytes=size_bytes,
        size_label=format_size_label(size_bytes),
        status="ready",
        original_file_path=str(saved_path),
        is_cleaned=False,
        columns_json=json.dumps(col_profiles),
        quality_summary_json=json.dumps(quality),
        created_at=now,
        updated_at=now,
    )
    project.updated_at = now
    project.last_accessed_at = now
    db.add(dataset)
    db.flush()
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Uploaded dataset: {dataset.name}",
            category="dataset",
            detail=f"{dataset.row_count:,} rows × {dataset.column_count} cols ({dataset.file_type}, {dataset.size_label})",
            created_at=now,
        )
    )
    create_notification(
        db,
        current_user.id,
        title=f"Dataset Uploaded: {dataset.name}",
        message=f"{dataset.row_count:,} rows × {dataset.column_count} cols ({dataset.file_type}) ready for analysis.",
        category="dataset",
        project_id=project.id,
    )
    db.commit()
    db.refresh(dataset)

    result = _serialize_dataset(db, dataset, include_runs=False)
    result["preview"] = preview
    return result


@router.get("/{dataset_id}", response_model=DatasetDetailResponse)
def get_dataset_detail(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return full dataset metadata, schema, quality inspection, and cleaning history."""
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    return _serialize_dataset(db, ds, include_runs=True)


@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: str = Query(default=""),
    sort_by: str = Query(default=""),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return paginated, searchable, and sortable preview rows from the dataset file."""
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    target_path = ds.original_file_path
    if not target_path or not Path(target_path).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file is unavailable on disk.",
        )

    try:
        df = load_dataframe(target_path, ds.file_type)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error reading dataset: {exc}") from exc

    preview = preview_dataframe(df, search=search, sort_by=sort_by, sort_dir=sort_dir, page=page, page_size=page_size)
    return {
        "dataset_id": ds.id,
        "name": ds.name,
        "file_type": ds.file_type,
        "columns_meta": json.loads(ds.columns_json or "[]"),
        **preview,
    }


@router.patch("/{dataset_id}")
def rename_dataset(
    dataset_id: int,
    payload: DatasetRenameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Rename a dataset owned by the user."""
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    old_name = ds.name
    ds.name = payload.name.strip()
    ds.updated_at = datetime.now(timezone.utc)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=ds.project_id,
            action=f"Renamed dataset: {old_name} → {ds.name}",
            category="dataset",
            detail=f"Dataset ID #{ds.id}",
        )
    )
    db.commit()
    db.refresh(ds)
    return _serialize_dataset(db, ds, include_runs=False)


@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a dataset record and its stored files from disk."""
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    ds_name = ds.name
    proj_id = ds.project_id
    orig_path = ds.original_file_path
    clean_path = ds.cleaned_file_path

    db.delete(ds)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=proj_id,
            action=f"Deleted dataset: {ds_name}",
            category="dataset",
            detail="Removed metadata and stored dataset files",
        )
    )
    db.commit()
    remove_file_if_exists(orig_path)
    remove_file_if_exists(clean_path)
    return {"message": f"Dataset '{ds_name}' deleted."}


@router.get("/{dataset_id}/download")
def download_dataset(
    dataset_id: int,
    version: str = Query(default="original", pattern="^(original|cleaned)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download the original preserved file or the cleaned dataset file."""
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    if version == "cleaned":
        if ds.is_cleaned:
            file_path = ds.original_file_path
        elif ds.cleaned_file_path:
            file_path = ds.cleaned_file_path
        else:
            child = (
                db.query(Dataset)
                .filter(Dataset.parent_dataset_id == ds.id, Dataset.user_id == current_user.id)
                .order_by(Dataset.created_at.desc())
                .first()
            )
            file_path = child.original_file_path if child else None
        if not file_path or not Path(file_path).exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No cleaned dataset version found yet. Run automatic cleaning first.",
            )
        download_name = f"cleaned_{Path(ds.original_filename or ds.name).stem}{Path(file_path).suffix}"
        return FileResponse(path=file_path, filename=download_name, media_type="application/octet-stream")

    if not ds.original_file_path or not Path(ds.original_file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original dataset file not found on disk.")
    download_name = ds.original_filename or ds.name
    return FileResponse(path=ds.original_file_path, filename=download_name, media_type="application/octet-stream")


@router.get("/{dataset_id}/quality")
def inspect_dataset_quality(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Inspect dataset quality issues and return actionable cleaning suggestions."""
    ds = get_owned_dataset(db, current_user.id, dataset_id)
    if not ds.original_file_path or not Path(ds.original_file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset file not found on disk.")

    df = load_dataframe(ds.original_file_path, ds.file_type)
    quality = inspect_data_quality(df)
    ds.quality_summary_json = json.dumps(quality)
    db.commit()

    runs = (
        db.query(CleaningRun)
        .filter(
            (CleaningRun.source_dataset_id == ds.id) | (CleaningRun.cleaned_dataset_id == ds.id),
            CleaningRun.user_id == current_user.id,
        )
        .order_by(CleaningRun.created_at.desc())
        .all()
    )

    return {
        "dataset_id": ds.id,
        "dataset_name": ds.name,
        "is_cleaned": ds.is_cleaned,
        "columns": json.loads(ds.columns_json or "[]"),
        "quality": quality,
        "cleaning_runs": [
            {
                "id": r.id,
                "source_dataset_id": r.source_dataset_id,
                "cleaned_dataset_id": r.cleaned_dataset_id,
                "original_rows": r.original_rows,
                "cleaned_rows": r.cleaned_rows,
                "missing_before": r.missing_before,
                "missing_after": r.missing_after,
                "duplicates_before": r.duplicates_before,
                "duplicates_after": r.duplicates_after,
                "operations": json.loads(r.operations_json or "[]"),
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ],
    }


@router.post("/{dataset_id}/clean", status_code=status.HTTP_201_CREATED)
def clean_dataset(
    dataset_id: int,
    payload: DatasetCleanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Apply cleaning operations to create a separate cleaned dataset without overwriting the original."""
    source = get_owned_dataset(db, current_user.id, dataset_id)
    if not source.original_file_path or not Path(source.original_file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original dataset file not found.")
    if not source.project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset is not associated with a project.")

    df = load_dataframe(source.original_file_path, source.file_type)
    before_quality = inspect_data_quality(df)

    try:
        result = apply_cleaning_pipeline(df, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    cleaned_df: pd.DataFrame = result["cleaned_df"]
    after_quality = inspect_data_quality(cleaned_df)
    after_profiles = profile_columns(cleaned_df)

    # Serialize cleaned dataset to bytes (CSV or XLSX)
    out_fmt = payload.output_format.upper()
    base_stem = Path(source.original_filename or source.name).stem
    if out_fmt == "XLSX":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            cleaned_df.to_excel(writer, index=False, sheet_name="CleanedData")
        out_bytes = buf.getvalue()
        out_filename = f"{base_stem}_cleaned.xlsx"
    else:
        out_bytes = cleaned_df.to_csv(index=False).encode("utf-8")
        out_filename = f"{base_stem}_cleaned.csv"

    cleaned_path = save_dataset_bytes(
        user_id=current_user.id,
        project_id=source.project_id,
        filename=out_filename,
        content=out_bytes,
        subdir="cleaned",
    )

    now = datetime.now(timezone.utc)
    cleaned_display_name = (
        payload.cleaned_name.strip()
        if payload.cleaned_name and payload.cleaned_name.strip()
        else f"{Path(source.name).stem} (Cleaned).{out_fmt.lower()}"
    )

    cleaned_ds = Dataset(
        user_id=current_user.id,
        project_id=source.project_id,
        name=cleaned_display_name,
        original_filename=out_filename,
        file_type=out_fmt,
        row_count=int(cleaned_df.shape[0]),
        column_count=int(cleaned_df.shape[1]),
        file_size_bytes=len(out_bytes),
        size_label=format_size_label(len(out_bytes)),
        status="cleaned",
        original_file_path=str(cleaned_path),
        cleaned_file_path=str(cleaned_path),
        is_cleaned=True,
        parent_dataset_id=source.id,
        columns_json=json.dumps(after_profiles),
        quality_summary_json=json.dumps(after_quality),
        created_at=now,
        updated_at=now,
    )
    source.cleaned_file_path = str(cleaned_path)
    source.updated_at = now
    db.add(cleaned_ds)
    db.flush()

    run = CleaningRun(
        user_id=current_user.id,
        project_id=source.project_id,
        source_dataset_id=source.id,
        cleaned_dataset_id=cleaned_ds.id,
        original_rows=result["before_summary"]["rows"],
        cleaned_rows=result["after_summary"]["rows"],
        original_columns=result["before_summary"]["columns"],
        cleaned_columns=result["after_summary"]["columns"],
        missing_before=result["before_summary"]["missing_cells"],
        missing_after=result["after_summary"]["missing_cells"],
        duplicates_before=result["before_summary"]["duplicate_rows"],
        duplicates_after=result["after_summary"]["duplicate_rows"],
        issues_json=json.dumps(before_quality["issues"]),
        operations_json=json.dumps(result["operations_performed"]),
        before_summary_json=json.dumps(result["before_summary"]),
        after_summary_json=json.dumps(result["after_summary"]),
        created_at=now,
    )
    db.add(run)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=source.project_id,
            action=f"Cleaned dataset: {source.name} → {cleaned_ds.name}",
            category="cleaning",
            detail=(
                f"{run.original_rows:,}→{run.cleaned_rows:,} rows | "
                f"Missing: {run.missing_before}→{run.missing_after} | "
                f"Duplicates: {run.duplicates_before}→{run.duplicates_after}"
            ),
            created_at=now,
        )
    )
    create_notification(
        db,
        current_user.id,
        title=f"Dataset Cleaning Completed: {cleaned_ds.name}",
        message=f"Rows: {run.original_rows:,}→{run.cleaned_rows:,}, Missing: {run.missing_before}→{run.missing_after}.",
        category="cleaning",
        project_id=source.project_id,
    )
    db.commit()
    db.refresh(cleaned_ds)

    return {
        "cleaning_run_id": run.id,
        "source_dataset_id": source.id,
        "cleaned_dataset": _serialize_dataset(db, cleaned_ds, include_runs=False),
        "before_summary": result["before_summary"],
        "after_summary": result["after_summary"],
        "before_quality": before_quality,
        "after_quality": after_quality,
        "operations_performed": result["operations_performed"],
        "before_preview": result["before_preview"],
        "after_preview": result["after_preview"],
    }
