from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models.analytics import ActivityLog, Project, Workspace
from app.models.user import User


def seed_starter_workspace(db: Session, user: User) -> None:
    """Provision an initial empty Workspace and starter Project for a newly registered user."""
    now = datetime.now(timezone.utc)

    workspace = Workspace(
        user_id=user.id,
        name="My Analytics Workspace",
        description="Default workspace for organizing your data analytics projects.",
        created_at=now,
        updated_at=now,
    )
    db.add(workspace)
    db.flush()

    project = Project(
        user_id=user.id,
        workspace_id=workspace.id,
        name="Getting Started Project",
        description="Upload CSV or Excel datasets, run automatic cleaning, and query with the Groq AI Analyst.",
        status="active",
        category="General Analytics",
        created_at=now,
        updated_at=now,
        last_accessed_at=now,
    )
    db.add(project)

    db.add(
        ActivityLog(
            user_id=user.id,
            action="Workspace initialized for InsightFlow AI",
            category="system",
            detail="Created default workspace and Getting Started Project",
            created_at=now,
        )
    )
    db.commit()
