"""Report Agent: compiles verified analysis, charts, and citations into downloadable project reports."""

from datetime import datetime, timezone
import time
from typing import Any
from sqlalchemy.orm import Session

from app.models.analytics import ActivityLog, Project, Report
from app.models.user import User
from app.reports.report_builder import generate_report_artifact
from app.utils.storage import get_reports_dir


class ReportAgent:
    """Generates structured downloadable PDF/Markdown reports from verified project & agent outputs."""

    def run(
        self,
        db: Session,
        user_id: int,
        project_id: int,
        question: str,
        explanation: str,
        observations: list[str],
        calculated_results: list[dict[str, Any]],
        citations: list[dict[str, Any]],
        charts: list[dict[str, Any]],
    ) -> dict[str, Any]:
        started = time.perf_counter()
        now = datetime.now(timezone.utc)
        title = f"AI Analyst Brief — {now.strftime('%Y-%m-%d %H:%M')}"

        user = db.query(User).filter(User.id == user_id).first()
        project = db.query(Project).filter(Project.id == project_id).first()
        reports_dir = get_reports_dir(user_id, project_id)

        fmt = "PDF" if "pdf" in question.lower() else "Markdown"
        preview_md, _, _, file_path = generate_report_artifact(
            db=db,
            user=user,
            project=project,
            title=title,
            fmt=fmt,
            reports_dir=reports_dir,
        )

        report = Report(
            user_id=user_id,
            project_id=project_id,
            title=title,
            format=fmt,
            content=preview_md,
            file_path=file_path,
            created_at=now,
        )
        db.add(report)
        db.add(
            ActivityLog(
                user_id=user_id,
                project_id=project_id,
                action=f"Report Agent generated {fmt} report: {title}",
                category="report",
                detail="Compiled verified multi-agent & project findings",
                created_at=now,
            )
        )
        db.flush()

        dur = int((time.perf_counter() - started) * 1000)
        return {
            "agent": "ReportAgent",
            "executed_tools": [
                {"tool": f"compile_{fmt.lower()}_report", "args": {"report_id": report.id}, "status": "success", "duration_ms": dur}
            ],
            "report": {"id": report.id, "title": report.title, "format": report.format},
            "duration_ms": dur,
        }
