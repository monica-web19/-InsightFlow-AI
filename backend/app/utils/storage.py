"""Organized project-specific filesystem storage helpers."""

from pathlib import Path
import re
import shutil
import uuid

from app.config import get_settings


def sanitize_filename(filename: str) -> str:
    """Keep filename safe for cross-platform filesystem storage."""
    base = Path(filename).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base)
    return cleaned or f"file_{uuid.uuid4().hex[:8]}"


def format_size_label(size_bytes: int) -> str:
    """Convert raw byte size into human-readable label."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def get_project_dir(user_id: int, project_id: int) -> Path:
    settings = get_settings()
    path = settings.storage_root / "users" / str(user_id) / "projects" / str(project_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_dataset_dir(user_id: int, project_id: int, subdir: str = "original") -> Path:
    path = get_project_dir(user_id, project_id) / "datasets" / subdir
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_dataset_bytes(user_id: int, project_id: int, filename: str, content: bytes, subdir: str = "original") -> Path:
    """Save uploaded dataset bytes under a project-specific storage directory."""
    target_dir = get_dataset_dir(user_id, project_id, subdir=subdir)
    safe_name = sanitize_filename(filename)
    unique_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
    target_path = target_dir / unique_name
    target_path.write_bytes(content)
    return target_path


def get_documents_dir(user_id: int, project_id: int) -> Path:
    path = get_project_dir(user_id, project_id) / "documents"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_document_bytes(user_id: int, project_id: int, filename: str, content: bytes) -> Path:
    target_dir = get_documents_dir(user_id, project_id)
    safe_name = sanitize_filename(filename)
    unique_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
    target_path = target_dir / unique_name
    target_path.write_bytes(content)
    return target_path


def get_reports_dir(user_id: int, project_id: int) -> Path:
    path = get_project_dir(user_id, project_id) / "reports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def remove_file_if_exists(file_path: str | None) -> None:
    if not file_path:
        return
    try:
        p = Path(file_path)
        if p.exists() and p.is_file():
            p.unlink()
    except OSError:
        pass


def remove_project_storage(user_id: int, project_id: int) -> None:
    settings = get_settings()
    project_dir = settings.storage_root / "users" / str(user_id) / "projects" / str(project_id)
    if project_dir.exists():
        shutil.rmtree(project_dir, ignore_errors=True)
