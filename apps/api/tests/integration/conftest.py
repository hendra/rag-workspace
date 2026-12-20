import os
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point to test DB before importing app
os.environ.setdefault("APP_ENV", "test")
os.environ["DATABASE_URL"] = "postgresql+psycopg://rag:rag@localhost:5432/rag_workspace_test"
os.environ.setdefault("SECRET_KEY", "test-secret-key-1234567890")

from app.main import create_app  # noqa: E402

API_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    # Fresh schema for integration tests
    uv = shutil.which("uv") or "uv"
    subprocess.run(  # noqa: S603
        [uv, "run", "alembic", "downgrade", "base"],
        cwd=API_DIR,
        check=False,
        capture_output=True,
    )
    subprocess.run(  # noqa: S603
        [uv, "run", "alembic", "upgrade", "head"],
        cwd=API_DIR,
        check=True,
        capture_output=True,
    )
    yield


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())
