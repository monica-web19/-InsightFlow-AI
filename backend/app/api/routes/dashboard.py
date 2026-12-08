from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.analytics import (
    ActivityLog,
    AgentExecutionLog,
    Analysis,
    Dataset,
    MLPrediction,
    Project,
    Report,
    Visualization,
    Workspace,
)
from app.models.user import User
from app.schemas.dashboard import (
    ActivityItem,
    CreateProjectRequest,
    DashboardKPIs,
    DashboardOverviewResponse,
    DatasetItem,
    ProjectItem,
    RetrievalMixItem,
    TrendSeries,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return SQLite-backed KPI metrics, recent records, and real telemetry series for the user."""
    total_workspaces = (
        db.query(func.count(Workspace.id)).filter(Workspace.user_id == current_user.id).scalar() or 0
    )
    total_projects = (
        db.query(func.count(Project.id)).filter(Project.user_id == current_user.id).scalar() or 0
    )
    total_datasets = (
        db.query(func.count(Dataset.id)).filter(Dataset.user_id == current_user.id).scalar() or 0
    )
    total_analyses = (
        db.query(func.count(Analysis.id)).filter(Analysis.user_id == current_user.id).scalar() or 0
    )
    visualizations_created = (
        db.query(func.count(Visualization.id))
        .filter(Visualization.user_id == current_user.id)
        .scalar()
        or 0
    )
    reports_generated = (
        db.query(func.count(Report.id)).filter(Report.user_id == current_user.id).scalar() or 0
    )

    recent_projects = (
        db.query(Project)
        .filter(Project.user_id == current_user.id)
        .order_by(Project.last_accessed_at.desc(), Project.updated_at.desc())
        .limit(4)
        .all()
    )
    recent_datasets = (
        db.query(Dataset)
        .filter(Dataset.user_id == current_user.id)
        .order_by(Dataset.created_at.desc())
        .limit(4)
        .all()
    )
    recent_activity = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(6)
        .all()
    )

    # Real 7-day breakdown from database tables
    now = datetime.now(timezone.utc)
    days = [(now - timedelta(days=i)).date() for i in range(6, -1, -1)]
    labels = [d.strftime("%a") for d in days]
    start_dt = datetime.combine(days[0], datetime.min.time(), tzinfo=timezone.utc)

    agent_logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.user_id == current_user.id, AgentExecutionLog.created_at >= start_dt)
        .all()
    )
    ml_runs = (
        db.query(MLPrediction)
        .filter(MLPrediction.user_id == current_user.id, MLPrediction.created_at >= start_dt)
        .all()
    )
    rag_activities = (
        db.query(ActivityLog)
        .filter(
            ActivityLog.user_id == current_user.id,
            ActivityLog.category == "rag",
            ActivityLog.created_at >= start_dt,
        )
        .all()
    )

    sql_counts = {d: 0 for d in days}
    rag_counts = {d: 0 for d in days}
    ml_counts = {d: 0 for d in days}

    for log in agent_logs:
        day = log.created_at.date()
        if day in sql_counts:
            sql_counts[day] += 1
        if "rag" in (log.agents_used_json or "").lower() and day in rag_counts:
            rag_counts[day] += 1

    for act in rag_activities:
        day = act.created_at.date()
        if day in rag_counts:
            rag_counts[day] += 1

    for run in ml_runs:
        day = run.created_at.date()
        if day in ml_counts:
            ml_counts[day] += 1

    activity_trend = TrendSeries(
        labels=labels,
        sql_agent_runs=[sql_counts[d] for d in days],
        rag_queries=[rag_counts[d] for d in days],
        ml_predictions=[ml_counts[d] for d in days],
    )

    # Real retrieval / workload mix from user's recorded runs
    total_agent_runs = sum(sql_counts.values())
    total_rag_runs = sum(rag_counts.values())
    total_ml_runs = sum(ml_counts.values())
    total_mix = total_agent_runs + total_rag_runs + total_ml_runs

    if total_mix > 0:
        retrieval_mix = [
            RetrievalMixItem(
                channel="Data Analysis Agent",
                share=round((total_agent_runs / total_mix) * 100),
            ),
            RetrievalMixItem(
                channel="Hybrid RAG Retrieval",
                share=round((total_rag_runs / total_mix) * 100),
            ),
            RetrievalMixItem(
                channel="ML Predictions",
                share=max(0, 100 - round((total_agent_runs / total_mix) * 100) - round((total_rag_runs / total_mix) * 100)),
            ),
        ]
    else:
        retrieval_mix = [
            RetrievalMixItem(channel="Data Analysis Agent", share=0),
            RetrievalMixItem(channel="Hybrid RAG Retrieval", share=0),
            RetrievalMixItem(channel="ML Predictions", share=0),
        ]

    return DashboardOverviewResponse(
        kpis=DashboardKPIs(
            total_workspaces=total_workspaces,
            total_projects=total_projects,
            total_datasets=total_datasets,
            total_analyses=total_analyses,
            visualizations_created=visualizations_created,
            reports_generated=reports_generated,
        ),
        recent_projects=[ProjectItem.model_validate(p) for p in recent_projects],
        recent_datasets=[DatasetItem.model_validate(d) for d in recent_datasets],
        recent_activity=[ActivityItem.model_validate(a) for a in recent_activity],
        activity_trend=activity_trend,
        retrieval_mix=retrieval_mix,
    )


@router.get("/workspaces", response_model=list[ProjectItem])
def list_legacy_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all analytics projects owned by the user (compatibility endpoint)."""
    items = (
        db.query(Project)
        .filter(Project.user_id == current_user.id)
        .order_by(Project.last_accessed_at.desc(), Project.updated_at.desc())
        .all()
    )
    return [ProjectItem.model_validate(p) for p in items]


@router.post("/workspaces", response_model=ProjectItem, status_code=status.HTTP_201_CREATED)
def create_legacy_project(
    payload: CreateProjectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new analytics project (binds to specified workspace or user's primary workspace)."""
    now = datetime.now(timezone.utc)
    ws = None
    if payload.workspace_id:
        ws = (
            db.query(Workspace)
            .filter(Workspace.id == payload.workspace_id, Workspace.user_id == current_user.id)
            .first()
        )
    if not ws:
        ws = (
            db.query(Workspace)
            .filter(Workspace.user_id == current_user.id)
            .order_by(Workspace.id.asc())
            .first()
        )
    if not ws:
        ws = Workspace(
            user_id=current_user.id,
            name="My Analytics Workspace",
            description="Default workspace",
            created_at=now,
            updated_at=now,
        )
        db.add(ws)
        db.flush()

    project = Project(
        user_id=current_user.id,
        workspace_id=ws.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        category=payload.category.strip(),
        status="active",
        created_at=now,
        updated_at=now,
        last_accessed_at=now,
    )
    db.add(project)
    db.flush()
    db.add(
        ActivityLog(
            user_id=current_user.id,
            project_id=project.id,
            action=f"Created project: {project.name}",
            category="project",
            detail=f"Workspace: {ws.name} • Category: {project.category}",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(project)
    return ProjectItem.model_validate(project)


@router.get("/datasets", response_model=list[DatasetItem])
def list_datasets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all datasets belonging to the user."""
    items = (
        db.query(Dataset)
        .filter(Dataset.user_id == current_user.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    return [DatasetItem.model_validate(d) for d in items]


@router.get("/history", response_model=list[ActivityItem])
def list_activity_history(
    project_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return activity history for the current user, optionally scoped to a project."""
    query = db.query(ActivityLog).filter(ActivityLog.user_id == current_user.id)
    if project_id is not None:
        query = query.filter(ActivityLog.project_id == project_id)
    items = query.order_by(ActivityLog.created_at.desc()).limit(100).all()
    return [ActivityItem.model_validate(a) for a in items]
