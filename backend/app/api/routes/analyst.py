from datetime import datetime, timezone
import json
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.groq_client import GroqServiceError
from app.agents.orchestrator import AnalystOrchestrator
from app.api.dependencies import get_current_user
from app.api.routes.datasets import get_owned_dataset
from app.api.routes.workspaces import get_owned_project
from app.config import get_settings
from app.database.session import get_db
from app.models.analytics import (
    AgentExecutionLog,
    ConversationMessage,
    ConversationSession,
    Dataset,
    UserPreferences,
)
from app.models.user import User
from app.utils.notifications import create_notification
from app.utils.rate_limit import ai_rate_limiter

router = APIRouter(prefix="/analyst", tags=["AI Analyst & Multi-Agent"])
settings = get_settings()
orchestrator = AnalystOrchestrator()


class CreateSessionRequest(BaseModel):
    project_id: int
    dataset_id: int | None = None
    title: str | None = Field(default=None, max_length=200)


class RenameSessionRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class ChatQueryRequest(BaseModel):
    project_id: int
    session_id: int | None = None
    dataset_id: int | None = None
    question: str = Field(..., min_length=2, max_length=2000)


@router.get("/status")
def get_analyst_status():
    """Return Groq configuration readiness without exposing any API secret."""
    return {
        "groq_configured": settings.is_groq_configured,
        "model": settings.groq_model,
        "agents": [
            "DataAnalysisAgent",
            "RAGAgent",
            "VisualizationAgent",
            "ReportAgent",
            "ValidationLayer",
        ],
    }


@router.get("/sessions")
def list_sessions(
    project_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ConversationSession).filter(ConversationSession.user_id == current_user.id)
    if project_id is not None:
        get_owned_project(db, current_user.id, project_id)
        query = query.filter(ConversationSession.project_id == project_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        matching_msg_sids = (
            db.query(ConversationMessage.session_id)
            .filter(ConversationMessage.content.ilike(term))
            .distinct()
        )
        query = query.filter(
            (ConversationSession.title.ilike(term)) | (ConversationSession.id.in_(matching_msg_sids))
        )
    sessions = query.order_by(ConversationSession.updated_at.desc()).all()
    return [
        {
            "id": s.id,
            "project_id": s.project_id,
            "dataset_id": s.dataset_id,
            "title": s.title,
            "created_at": s.created_at.isoformat(),
            "updated_at": s.updated_at.isoformat(),
        }
        for s in sessions
    ]


@router.patch("/sessions/{session_id}")
def rename_session(
    session_id: int,
    payload: RenameSessionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.id == session_id, ConversationSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation session not found.")
    session.title = payload.title.strip()
    session.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)
    return {
        "id": session.id,
        "project_id": session.project_id,
        "dataset_id": session.dataset_id,
        "title": session.title,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
    }


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CreateSessionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    if payload.dataset_id is not None:
        ds = get_owned_dataset(db, current_user.id, payload.dataset_id)
        if ds.project_id != project.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset does not belong to selected project.")

    now = datetime.now(timezone.utc)
    session = ConversationSession(
        user_id=current_user.id,
        project_id=project.id,
        dataset_id=payload.dataset_id,
        title=(payload.title or "New Analysis Session").strip(),
        created_at=now,
        updated_at=now,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return {
        "id": session.id,
        "project_id": session.project_id,
        "dataset_id": session.dataset_id,
        "title": session.title,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
        "messages": [],
    }


@router.get("/sessions/{session_id}")
def get_session_detail(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.id == session_id, ConversationSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation session not found.")

    return {
        "id": session.id,
        "project_id": session.project_id,
        "dataset_id": session.dataset_id,
        "title": session.title,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "metadata": json.loads(m.metadata_json or "{}"),
                "created_at": m.created_at.isoformat(),
            }
            for m in session.messages
        ],
    }


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.id == session_id, ConversationSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation session not found.")
    db.delete(session)
    db.commit()
    return {"message": "Conversation deleted."}


@router.post("/chat", dependencies=[Depends(ai_rate_limiter)])
def run_analyst_chat(
    payload: ChatQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run the multi-agent orchestrator on a natural-language question and persist conversation."""
    project = get_owned_project(db, current_user.id, payload.project_id)

    dataset: Dataset | None = None
    if payload.dataset_id is not None:
        dataset = get_owned_dataset(db, current_user.id, payload.dataset_id)
        if dataset.project_id != project.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected dataset does not belong to the active project.",
            )

    now = datetime.now(timezone.utc)
    if payload.session_id:
        session = (
            db.query(ConversationSession)
            .filter(
                ConversationSession.id == payload.session_id,
                ConversationSession.user_id == current_user.id,
                ConversationSession.project_id == project.id,
            )
            .first()
        )
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation session not found.")
        if payload.dataset_id is not None and session.dataset_id != payload.dataset_id:
            session.dataset_id = payload.dataset_id
    else:
        session = ConversationSession(
            user_id=current_user.id,
            project_id=project.id,
            dataset_id=dataset.id if dataset else None,
            title=payload.question.strip()[:80],
            created_at=now,
            updated_at=now,
        )
        db.add(session)
        db.flush()

    # Load prior conversation context
    prior_messages = [
        {"role": m.role, "content": m.content}
        for m in session.messages[-8:]
    ]

    user_msg = ConversationMessage(
        session_id=session.id,
        role="user",
        content=payload.question.strip(),
        metadata_json=json.dumps({"dataset_id": dataset.id if dataset else None}),
        created_at=now,
    )
    db.add(user_msg)
    session.updated_at = now
    project.last_accessed_at = now
    db.commit()

    try:
        result = orchestrator.run_query(
            db=db,
            user_id=current_user.id,
            project_id=project.id,
            question=payload.question.strip(),
            dataset=dataset,
            session_id=session.id,
            history=prior_messages,
        )
    except GroqServiceError as exc:
        db.add(
            AgentExecutionLog(
                user_id=current_user.id,
                project_id=project.id,
                session_id=session.id,
                user_query=payload.question.strip(),
                status="failed",
                validation_status="error",
                error_message=exc.message,
            )
        )
        create_notification(
            db,
            current_user.id,
            title="AI Analysis Error",
            message=exc.message,
            category="error",
            project_id=project.id,
        )
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:
        db.add(
            AgentExecutionLog(
                user_id=current_user.id,
                project_id=project.id,
                session_id=session.id,
                user_query=payload.question.strip(),
                status="failed",
                validation_status="error",
                error_message=str(exc),
            )
        )
        create_notification(
            db,
            current_user.id,
            title="AI Analysis Error",
            message=str(exc),
            category="error",
            project_id=project.id,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Multi-agent execution error: {exc}",
        ) from exc

    assistant_meta = {
        "calculated_results": result["calculated_results"],
        "observations": result["observations"],
        "suggested_questions": result["suggested_questions"],
        "visualization_recommendations": result["visualization_recommendations"],
        "charts": result["charts"],
        "citations": result["citations"],
        "generated_report": result["generated_report"],
        "validation": result["validation"],
        "agents_used": result["agents_used"],
        "workflow_steps": result["workflow_steps"],
        "execution_logs": result["execution_logs"],
        "duration_ms": result["duration_ms"],
    }
    assistant_msg = ConversationMessage(
        session_id=session.id,
        role="assistant",
        content=result["explanation"],
        metadata_json=json.dumps(assistant_meta, default=str),
        created_at=datetime.now(timezone.utc),
    )
    db.add(assistant_msg)
    session.updated_at = datetime.now(timezone.utc)
    create_notification(
        db,
        current_user.id,
        title="AI Analysis Completed",
        message=f"Analyzed: {payload.question.strip()[:100]}",
        category="analysis",
        project_id=project.id,
    )
    db.commit()
    db.refresh(assistant_msg)

    return {
        "session_id": session.id,
        "session_title": session.title,
        "explanation": result["explanation"],
        "charts": result["charts"],
        "user_message": {
            "id": user_msg.id,
            "role": user_msg.role,
            "content": user_msg.content,
            "created_at": user_msg.created_at.isoformat(),
        },
        "assistant_message": {
            "id": assistant_msg.id,
            "role": assistant_msg.role,
            "content": assistant_msg.content,
            "metadata": assistant_meta,
            "created_at": assistant_msg.created_at.isoformat(),
        },
    }


@router.get("/logs")
def list_execution_logs(
    project_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AgentExecutionLog).filter(AgentExecutionLog.user_id == current_user.id)
    if project_id is not None:
        get_owned_project(db, current_user.id, project_id)
        query = query.filter(AgentExecutionLog.project_id == project_id)
    logs = query.order_by(AgentExecutionLog.created_at.desc()).limit(30).all()
    return [
        {
            "id": log.id,
            "project_id": log.project_id,
            "session_id": log.session_id,
            "user_query": log.user_query,
            "plan": json.loads(log.plan_json or "{}"),
            "agents_used": json.loads(log.agents_used_json or "[]"),
            "tools_called": json.loads(log.tools_called_json or "[]"),
            "validation_status": log.validation_status,
            "duration_ms": log.duration_ms,
            "status": log.status,
            "error_message": log.error_message,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
