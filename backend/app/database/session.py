from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

settings = get_settings()

is_sqlite = settings.database_url.startswith("sqlite")
if is_sqlite and settings.database_url.startswith("sqlite:///"):
    raw_db_path = settings.database_url.replace("sqlite:///", "", 1)
    if raw_db_path and raw_db_path != ":memory:":
        db_file = Path(raw_db_path)
        if not db_file.is_absolute():
            backend_dir = Path(__file__).resolve().parents[1]
            db_file = (backend_dir / db_file).resolve()
        db_file.parent.mkdir(parents=True, exist_ok=True)

connect_args = {"check_same_thread": False, "timeout": 30} if is_sqlite else {}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=False,
)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _configure_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base SQLAlchemy declarative class."""


def get_db():
    """Yield a scoped SQLAlchemy database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
