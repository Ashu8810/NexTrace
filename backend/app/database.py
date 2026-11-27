"""Read-only access: API startup must never initialize or migrate a database."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import Engine, create_engine, event, inspect, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from nextrace.db import SCHEMA_VERSION
from nextrace.models import Company, Contact, Identifier, Location


def create_readonly_engine(path: Path) -> Engine:
    path = path.resolve()
    if not path.is_file():
        raise FileNotFoundError(
            "Existing NexTrack database not found. Check NEXTRACE_DATABASE_PATH."
        )

    # mode=ro also prevents SQLite from creating a file if it disappears later.
    uri = path.as_uri() + "?mode=ro"
    engine = create_engine(
        "sqlite+pysqlite://",
        creator=lambda: sqlite3.connect(
            uri, uri=True, timeout=20, check_same_thread=False
        ),
        # The creator opens a file, but the bare URL would select a thread-local
        # in-memory pool. Close each request's connection instead of caching it.
        poolclass=NullPool,
    )

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=20000")
        connection.execute("PRAGMA query_only=ON")

    try:
        with engine.connect() as connection:
            version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
            if version != SCHEMA_VERSION:
                raise RuntimeError(
                    f"Expected NexTrack schema version {SCHEMA_VERSION}; found {version}. "
                    "The API does not run migrations."
                )
            inspector = inspect(connection)
            for model in (Company, Contact, Identifier, Location):
                columns = {column["name"] for column in inspector.get_columns(model.__tablename__)}
                required = set(model.__table__.columns.keys())
                if not required <= columns:
                    raise RuntimeError(f"Incomplete NexTrack table: {model.__tablename__}")
            # Search also depends on these source identity relationships.
            from nextrace.models import CompanyRecord, RecordLink

            for model in (CompanyRecord, RecordLink):
                connection.execute(select(model).limit(0))
    except Exception:
        engine.dispose()
        raise
    return engine


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, autoflush=False) as session:
        yield session


def check_connectivity(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(select(Company.id).limit(1))
