import os

import pytest
from fastapi.testclient import TestClient

# Ensure tests don't require a real .env
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://rag:rag@localhost:5432/rag_workspace_test"
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-1234567890")

from app.main import create_app  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    app = create_app()
    return TestClient(app)
