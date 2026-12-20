import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.admin import _validate_provider_base_url
from app.main import create_app


def test_request_id_header_added():
    client = TestClient(create_app())
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.headers.get("x-request-id")


def test_body_size_limit_rejects_large_content_length():
    client = TestClient(create_app())
    # declare a huge body without actually sending it; middleware checks Content-Length
    r = client.post(
        "/api/v1/auth/login",
        headers={"content-length": str(40 * 1024 * 1024)},
        json={"email": "x@example.com", "password": "pw"},
    )
    assert r.status_code == 413
    assert r.json()["detail"] == "Request body too large"


def test_provider_base_url_blocks_metadata():
    with pytest.raises(HTTPException):
        _validate_provider_base_url({"base_url": "http://169.254.169.254/latest/meta-data"})


def test_provider_base_url_allows_localhost_for_local_providers():
    _validate_provider_base_url({"base_url": "http://localhost:11434"})
    _validate_provider_base_url({"base_url": "http://127.0.0.1:8080/v1"})


def test_provider_base_url_blocks_private_non_loopback():
    with pytest.raises(HTTPException):
        _validate_provider_base_url({"base_url": "http://10.0.0.5:8000"})


def test_secret_encryption_round_trip():
    from app.core.security import decrypt_secret, encrypt_secret

    key = "test-secret-key-1234567890"
    enc = encrypt_secret("sk-live-secret", key)
    assert enc.startswith("enc:v1:")
    assert "sk-live-secret" not in enc
    assert decrypt_secret(enc, key) == "sk-live-secret"
    # backward compat: plaintext passthrough
    assert decrypt_secret("plain", key) == "plain"
    assert decrypt_secret(None, key) is None
