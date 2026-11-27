import hashlib
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import PROJECT_ROOT
from app.config import Settings
from app.main import create_app

SOURCE_DATABASE = PROJECT_ROOT / "data" / "nextrace.sqlite"


@pytest.fixture(scope="session", autouse=True)
def preserve_original_files():
    paths = [SOURCE_DATABASE, PROJECT_ROOT / "data" / "synthetic.json", PROJECT_ROOT / "schema.sql"]
    paths += list((PROJECT_ROOT / "nextrace").rglob("*.py"))
    paths += list((PROJECT_ROOT / "nextrace" / "migrations").glob("*.sql"))
    paths += list((PROJECT_ROOT / "data").glob("*.bak"))
    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    yield
    assert {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths} == before


@pytest.fixture(scope="session")
def database_snapshot(tmp_path_factory):
    snapshot = tmp_path_factory.mktemp("nextrace-snapshot") / "snapshot.sqlite"
    with closing(sqlite3.connect(SOURCE_DATABASE.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(snapshot)) as destination:
            source.backup(destination)
    return snapshot


@pytest.fixture
def database_path(tmp_path, database_snapshot):
    path = tmp_path / "nextrace.sqlite"
    shutil.copyfile(database_snapshot, path)
    return path


@pytest.fixture
def client(database_path):
    with TestClient(create_app(Settings(database_path))) as test_client:
        yield test_client


@pytest.fixture
def expected_companies(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute("SELECT * FROM companies ORDER BY id")]
