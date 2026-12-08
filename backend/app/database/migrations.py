"""Idempotent SQLite schema migration helper for InsightFlow AI."""

from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.database.session import Base
from app.models.analytics import Project, Workspace
from app.models.user import User


def _get_existing_columns(conn, table_name: str) -> set[str]:
    rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
    return {row[1] for row in rows}


def _add_column_if_missing(conn, table_name: str, column_name: str, ddl_type: str) -> None:
    cols = _get_existing_columns(conn, table_name)
    if cols and column_name not in cols:
        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl_type}"))


def run_schema_migrations(engine: Engine) -> None:
    """Create missing tables and add any new columns to existing SQLite tables."""
    Base.metadata.create_all(bind=engine)

    with engine.begin() as conn:
        # Users table extensions
        _add_column_if_missing(conn, "users", "token_version", "INTEGER NOT NULL DEFAULT 1")

        # Projects table extensions
        _add_column_if_missing(conn, "projects", "workspace_id", "INTEGER REFERENCES workspaces(id) ON DELETE CASCADE")
        _add_column_if_missing(conn, "projects", "last_accessed_at", "DATETIME")

        # Datasets table extensions
        _add_column_if_missing(conn, "datasets", "project_id", "INTEGER REFERENCES projects(id) ON DELETE CASCADE")
        _add_column_if_missing(conn, "datasets", "original_filename", "VARCHAR(255) NOT NULL DEFAULT ''")
        _add_column_if_missing(conn, "datasets", "file_size_bytes", "INTEGER NOT NULL DEFAULT 0")
        _add_column_if_missing(conn, "datasets", "original_file_path", "VARCHAR(512) NOT NULL DEFAULT ''")
        _add_column_if_missing(conn, "datasets", "cleaned_file_path", "VARCHAR(512)")
        _add_column_if_missing(conn, "datasets", "is_cleaned", "BOOLEAN NOT NULL DEFAULT 0")
        _add_column_if_missing(conn, "datasets", "parent_dataset_id", "INTEGER REFERENCES datasets(id) ON DELETE SET NULL")
        _add_column_if_missing(conn, "datasets", "columns_json", "TEXT NOT NULL DEFAULT '[]'")
        _add_column_if_missing(conn, "datasets", "quality_summary_json", "TEXT NOT NULL DEFAULT '{}'")
        _add_column_if_missing(conn, "datasets", "updated_at", "DATETIME")

        # Analyses table extensions
        _add_column_if_missing(conn, "analyses", "project_id", "INTEGER REFERENCES projects(id) ON DELETE CASCADE")
        _add_column_if_missing(conn, "analyses", "dataset_id", "INTEGER REFERENCES datasets(id) ON DELETE SET NULL")
        _add_column_if_missing(conn, "analyses", "summary", "TEXT NOT NULL DEFAULT ''")
        _add_column_if_missing(conn, "analyses", "results_json", "TEXT NOT NULL DEFAULT '{}'")

        # Visualizations table extensions
        _add_column_if_missing(conn, "visualizations", "project_id", "INTEGER REFERENCES projects(id) ON DELETE CASCADE")
        _add_column_if_missing(conn, "visualizations", "dataset_id", "INTEGER REFERENCES datasets(id) ON DELETE SET NULL")
        _add_column_if_missing(conn, "visualizations", "insight", "TEXT NOT NULL DEFAULT ''")
        _add_column_if_missing(conn, "visualizations", "figure_json", "TEXT NOT NULL DEFAULT '{}'")

        # Reports table extensions
        _add_column_if_missing(conn, "reports", "project_id", "INTEGER REFERENCES projects(id) ON DELETE CASCADE")
        _add_column_if_missing(conn, "reports", "content", "TEXT NOT NULL DEFAULT ''")
        _add_column_if_missing(conn, "reports", "file_path", "VARCHAR(512)")

        # ActivityLog extensions
        _add_column_if_missing(conn, "activity_logs", "project_id", "INTEGER REFERENCES projects(id) ON DELETE SET NULL")

        # Document extensions
        _add_column_if_missing(conn, "documents", "page_count", "INTEGER NOT NULL DEFAULT 0")
        _add_column_if_missing(conn, "documents", "error_message", "TEXT")

        # MLPrediction extensions
        _add_column_if_missing(conn, "ml_predictions", "charts_json", "TEXT NOT NULL DEFAULT '{}'")
        _add_column_if_missing(conn, "ml_predictions", "comparison_json", "TEXT NOT NULL DEFAULT '[]'")
        _add_column_if_missing(conn, "ml_predictions", "plain_summary", "TEXT NOT NULL DEFAULT ''")

    # Backfill workspaces for existing projects that lack workspace_id
    with Session(bind=engine) as db:
        now = datetime.now(timezone.utc)
        users_with_orphan_projects = (
            db.query(Project.user_id)
            .filter(Project.workspace_id.is_(None))
            .distinct()
            .all()
        )
        for (uid,) in users_with_orphan_projects:
            ws = db.query(Workspace).filter(Workspace.user_id == uid).order_by(Workspace.id.asc()).first()
            if not ws:
                ws = Workspace(
                    user_id=uid,
                    name="Primary Workspace",
                    description="Default analytics workspace for your projects.",
                    created_at=now,
                    updated_at=now,
                )
                db.add(ws)
                db.flush()
            orphan_projects = (
                db.query(Project)
                .filter(Project.user_id == uid, Project.workspace_id.is_(None))
                .all()
            )
            for proj in orphan_projects:
                proj.workspace_id = ws.id
                if proj.last_accessed_at is None:
                    proj.last_accessed_at = proj.updated_at or proj.created_at or now
        # Ensure all projects have last_accessed_at populated
        null_access = db.query(Project).filter(Project.last_accessed_at.is_(None)).all()
        for proj in null_access:
            proj.last_accessed_at = proj.updated_at or proj.created_at or now
        db.commit()
