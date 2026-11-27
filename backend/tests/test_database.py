import hashlib
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import PROJECT_ROOT
from app.config import Settings
from app.database import check_connectivity, create_readonly_engine
from app.main import create_app
from nextrace.models import Company


def test_database_connectivity(database_path):
    engine = create_readonly_engine(database_path)
    try:
        check_connectivity(engine)
        with Session(engine) as session:
            assert session.scalar(select(Company.id).limit(1)) is not None
            assert session.connection().exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert session.connection().exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 20000
            assert session.connection().exec_driver_sql("PRAGMA query_only").scalar_one() == 1
    finally:
        engine.dispose()


def test_database_is_readonly(database_path):
    before = hashlib.sha256(database_path.read_bytes()).hexdigest()
    engine = create_readonly_engine(database_path)
    try:
        with pytest.raises(OperationalError, match="readonly"):
            with engine.begin() as connection:
                connection.exec_driver_sql("DELETE FROM companies")
    finally:
        engine.dispose()
    assert hashlib.sha256(database_path.read_bytes()).hexdigest() == before


def test_missing_database_is_not_created(tmp_path):
    path = tmp_path / "missing" / "nextrace.sqlite"
    with pytest.raises(FileNotFoundError, match="NEXTRACE_DATABASE_PATH"):
        with TestClient(create_app(Settings(path))):
            pass
    assert not path.parent.exists()


def test_old_schema_is_not_migrated(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("PRAGMA user_version=2")
    before = hashlib.sha256(database_path.read_bytes()).hexdigest()
    with pytest.raises(RuntimeError, match="does not run migrations"):
        with TestClient(create_app(Settings(database_path))):
            pass
    assert hashlib.sha256(database_path.read_bytes()).hexdigest() == before
    assert not list(database_path.parent.glob("*.bak"))


def test_environment_relative_path(monkeypatch):
    monkeypatch.setenv("NEXTRACE_DATABASE_PATH", "data/nextrace.sqlite")
    assert Settings.from_environment().database_path == PROJECT_ROOT / "data" / "nextrace.sqlite"


def test_environment_absolute_path(monkeypatch, database_path):
    monkeypatch.setenv("NEXTRACE_DATABASE_PATH", str(database_path))
    assert Settings.from_environment().database_path == database_path


def test_environment_blank_path(monkeypatch):
    monkeypatch.setenv("NEXTRACE_DATABASE_PATH", " ")
    with pytest.raises(ValueError, match="must not be empty"):
        Settings.from_environment()
