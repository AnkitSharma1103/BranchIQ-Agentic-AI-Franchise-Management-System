from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

_url = settings.database_url
# Neon/Render hand out postgres:// or postgresql:// URLs; force the psycopg3 driver.
if _url.startswith("postgres://"):
    _url = _url.replace("postgres://", "postgresql+psycopg://", 1)
elif _url.startswith("postgresql://"):
    _url = _url.replace("postgresql://", "postgresql+psycopg://", 1)

engine = create_engine(_url, pool_pre_ping=True, connect_args={"check_same_thread": False} if _url.startswith("sqlite") else {})
if _url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _fk(conn, _):  # enforce foreign keys on SQLite too
        conn.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
