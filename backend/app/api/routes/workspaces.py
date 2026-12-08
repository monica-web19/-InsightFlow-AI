from datetime import datetime, timezone
import json
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.analytics import (
    ActivityLog,
    ConversationSession,
    Dataset,
    Document,
    MLPrediction,
    Project,
    Report,
    Visualization,
    Workspace,
)
from app.models.user import User
from app.schemas.workspace import (
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectSummaryItem,
    ProjectUpdateRequest,
    WorkspaceCreateRequest,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from app.utils.storage import remove_project_storage

router = APIRouter(tags=["Workspaces & Projects"])


def get_owned_workspace(db: Session, user_id: int, workspace_id: int) -> Workspace:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id, Workspace.user_id == user_id).first()
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
    return ws


def get_owned_project(db: Session, user_id: int, project_id: int) -> Project:
    proj = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return proj


def _serialize_project_summary(db: Session, project: Project, workspace_name: str = "") -> ProjectSummaryItem:
    dataset_count = db.query(func.count(Dataset.id)).filter(Dataset.project_id == project.id).scalar() or 0
    conversation_count = (
        db.query(func.count(ConversationSession.id))
        .filter(ConversationSession.project_id == project.id)
        .scalar()
        or 0
    )
    document_count = db.query(func.count(Document.id)).filter(Document.project_id == project.id).scalar() or 0
    visualization_count = (
        db.query(func.count(Visualization.id)).filter(Visualization.project_id == project.id).scalar() or 0
    )
    prediction_count = (
        db.query(func.count(MLPrediction.id)).filter(MLPrediction.project_id == project.id).scalar() or 0
    )
    report_count = db.query(func.count(Report.id)).filter(Report.project_id == project.id).scalar() or 0

    return ProjectSummaryItem(
        id=project.id,
        workspace_id=project.workspace_id,
        workspace_name=workspace_name or (project.workspace.name if project.workspace else ""),
        name=project.name,
        description=project.description,
        status=project.status,
        category=project.category,
        dataset_count=dataset_count,
        conversation_count=conversation_count,
        document_count=document_count,
        visualization_count=visualization_count,
        prediction_count=prediction_count,
        report_count=report_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
        last_accessed_at=project.last_accessed_at or project.updated_at,
    )


@router.get("/workspaces", response_model=list[WorkspaceResponse])
def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all workspaces owned by the authenticated user."""
    workspaces = (
        db.query(Workspace)
        .filter(Workspace.user_id == current_user.id)
        .order_by(Workspace.updated_at.desc())
        .all()
    )
    counts = dict(
        db.query(Project.workspace_id, func.count(Project.id))
        .filter(Project.user_id == current_user.id)
        .group_by(Project.workspace_id)
        .all()
    )
    return [
        WorkspaceResponse(
            id=ws.id,
            name=ws.name,
            description=ws.description,
            project_count=counts.get(ws.id, 0),
            created_at=ws.created_at,
            updated_at=ws.updated_at,
        )
        for ws in workspaces
    ]


@router.post("/workspaces", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new top-level workspace for the user."""
    now = datetime.now(timezone.utc)
    ws = Workspace(
        user_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        created_at=now,
        updated_at=now,
    )
    db.add(ws)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action=f"Created workspace: {ws.name}",
            category="workspace",
            detail=ws.description[:240] or "New analytics workspace",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(ws)
    return WorkspaceResponse(
        id=ws.id,
        name=ws.name,
        description=ws.description,
        project_count=0,
        created_at=ws.created_at,
        updated_at=ws.updated_at,
    )


@router.patch("/workspaces/{workspace_id}", response_model=WorkspaceResponse)
def update_workspace(
    workspace_id: int,
    payload: WorkspaceUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Rename or update a workspace owned by the user."""
    ws = get_owned_workspace(db, current_user.id, workspace_id)
    now = datetime.now(timezone.utc)
    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.description is not None:
        ws.description = payload.description.strip()
    ws.updated_at = now
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action=f"Updated workspace: {ws.name}",
            category="workspace",
            detail="Workspace metadata updated",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(ws)
    project_count = db.query(func.count(Project.id)).filter(Project.workspace_id == ws.id).scalar() or 0
    return WorkspaceResponse(
        id=ws.id,
        name=ws.name,
        description=ws.description,
        project_count=project_count,
        created_at=ws.created_at,
        updated_at=ws.updated_at,
    )


@router.delete("/workspaces/{workspace_id}", status_code=status.HTTP_200_OK)
def delete_workspace(
    workspace_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a workspace, all its projects, and project storage directories."""
    ws = get_owned_workspace(db, current_user.id, workspace_id)
    project_ids = [p.id for p in db.query(Project.id).filter(Project.workspace_id == ws.id).all()]
    ws_name = ws.name
    db.delete(ws)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action=f"Deleted workspace: {ws_name}",
            category="workspace",
            detail=f"Removed workspace and {len(project_ids)} project(s)",
        )
    )
    db.commit()
    for pid in project_ids:
        remove_project_storage(current_user.id, pid)
    return {"message": f"Workspace '{ws_name}' deleted.", "deleted_projects": len(project_ids)}


@router.get("/projects", response_model=list[ProjectSummaryItem])
def list_projects(
    workspace_id: int | None = Query(default=None),
    sort_by: str = Query(default="recent", pattern="^(recent|created|name)$"),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List projects owned by the user, optionally filtered by workspace or search query."""
    query = db.query(Project).filter(Project.user_id == current_user.id)
    if workspace_id is not None:
        get_owned_workspace(db, current_user.id, workspace_id)
        query = query.filter(Project.workspace_id == workspace_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter((Project.name.ilike(term)) | (Project.description.ilike(term)))

    if sort_by == "created":
        query = query.order_by(Project.created_at.desc())
    elif sort_by == "name":
        query = query.order_by(Project.name.asc())
    else:
        query = query.order_by(Project.last_accessed_at.desc(), Project.updated_at.desc())

    projects = query.all()
    ws_names = dict(db.query(Workspace.id, Workspace.name).filter(Workspace.user_id == current_user.id).all())
    return [_serialize_project_summary(db, p, ws_names.get(p.workspace_id, "")) for p in projects]


@router.post("/projects", response_model=ProjectSummaryItem, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new project inside a user-owned workspace."""
    ws = get_owned_workspace(db, current_user.id, payload.workspace_id)
    now = datetime.now(timezone.utc)
    proj = Project(
        user_id=current_user.id,
        workspace_id=ws.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        category=payload.category.strip() or "General Analytics",
        status="active",
        created_at=now,
        updated_at=now,
        last_accessed_at=now,
    )
    ws.updated_at = now
    db.add(proj)
    db.flush()
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=proj.id,
            action=f"Created project: {proj.name}",
            category="project",
            detail=f"Workspace: {ws.name}",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(proj)
    return _serialize_project_summary(db, proj, ws.name)


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse)
def get_project_detail(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Open a project, mark it recently accessed, and return all project-scoped resources."""
    proj = get_owned_project(db, current_user.id, project_id)
    now = datetime.now(timezone.utc)
    proj.last_accessed_at = now
    db.commit()
    db.refresh(proj)

    datasets = (
        db.query(Dataset)
        .filter(Dataset.user_id == current_user.id, Dataset.project_id == proj.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    conversations = (
        db.query(ConversationSession)
        .filter(ConversationSession.user_id == current_user.id, ConversationSession.project_id == proj.id)
        .order_by(ConversationSession.updated_at.desc())
        .all()
    )
    documents = (
        db.query(Document)
        .filter(Document.user_id == current_user.id, Document.project_id == proj.id)
        .order_by(Document.created_at.desc())
        .all()
    )
    visualizations = (
        db.query(Visualization)
        .filter(Visualization.user_id == current_user.id, Visualization.project_id == proj.id)
        .order_by(Visualization.created_at.desc())
        .all()
    )
    predictions = (
        db.query(MLPrediction)
        .filter(MLPrediction.user_id == current_user.id, MLPrediction.project_id == proj.id)
        .order_by(MLPrediction.created_at.desc())
        .all()
    )
    reports = (
        db.query(Report)
        .filter(Report.user_id == current_user.id, Report.project_id == proj.id)
        .order_by(Report.created_at.desc())
        .all()
    )
    activities = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == current_user.id, ActivityLog.project_id == proj.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(20)
        .all()
    )

    return ProjectDetailResponse(
        project=_serialize_project_summary(db, proj),
        datasets=[
            {
                "id": d.id,
                "project_id": d.project_id,
                "name": d.name,
                "original_filename": d.original_filename,
                "file_type": d.file_type,
                "row_count": d.row_count,
                "column_count": d.column_count,
                "file_size_bytes": d.file_size_bytes,
                "size_label": d.size_label,
                "status": d.status,
                "is_cleaned": d.is_cleaned,
                "parent_dataset_id": d.parent_dataset_id,
                "columns": json.loads(d.columns_json or "[]"),
                "created_at": d.created_at.isoformat(),
            }
            for d in datasets
        ],
        conversations=[
            {
                "id": c.id,
                "project_id": c.project_id,
                "dataset_id": c.dataset_id,
                "title": c.title,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in conversations
        ],
        documents=[
            {
                "id": doc.id,
                "project_id": doc.project_id,
                "name": doc.name,
                "file_type": doc.file_type,
                "size_label": doc.size_label,
                "chunk_count": doc.chunk_count,
                "status": doc.status,
                "created_at": doc.created_at.isoformat(),
            }
            for doc in documents
        ],
        visualizations=[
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
            for v in visualizations
        ],
        predictions=[
            {
                "id": m.id,
                "project_id": m.project_id,
                "dataset_id": m.dataset_id,
                "title": m.title,
                "task_type": m.task_type,
                "target_column": m.target_column,
                "algorithm": m.algorithm,
                "metrics": json.loads(m.metrics_json or "{}"),
                "created_at": m.created_at.isoformat(),
            }
            for m in predictions
        ],
        reports=[
            {
                "id": r.id,
                "project_id": r.project_id,
                "title": r.title,
                "format": r.format,
                "content": r.content,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
        recent_activity=[
            {
                "id": a.id,
                "action": a.action,
                "category": a.category,
                "detail": a.detail,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
    )


@router.patch("/projects/{project_id}", response_model=ProjectSummaryItem)
def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Rename or update a project's metadata."""
    proj = get_owned_project(db, current_user.id, project_id)
    now = datetime.now(timezone.utc)
    if payload.workspace_id is not None:
        get_owned_workspace(db, current_user.id, payload.workspace_id)
        proj.workspace_id = payload.workspace_id
    if payload.name is not None:
        proj.name = payload.name.strip()
    if payload.description is not None:
        proj.description = payload.description.strip()
    if payload.category is not None:
        proj.category = payload.category.strip()
    if payload.status is not None:
        proj.status = payload.status.strip()
    proj.updated_at = now
    proj.last_accessed_at = now
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=proj.id,
            action=f"Renamed/updated project: {proj.name}",
            category="project",
            detail=f"Category: {proj.category}",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(proj)
    return _serialize_project_summary(db, proj)


@router.delete("/projects/{project_id}", status_code=status.HTTP_200_OK)
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a project, all associated records, and its filesystem directory."""
    proj = get_owned_project(db, current_user.id, project_id)
    proj_name = proj.name
    db.delete(proj)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action=f"Deleted project: {proj_name}",
            category="project",
            detail="Removed project and all isolated datasets, chats, charts, and reports",
        )
    )
    db.commit()
    remove_project_storage(current_user.id, project_id)
    return {"message": f"Project '{proj_name}' deleted."}
