import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

ph = PasswordHasher()

_ENC_PREFIX = "enc:v1:"


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def utcnow() -> datetime:
    return datetime.now(UTC)


def session_expiry(hours: int) -> datetime:
    return utcnow() + timedelta(hours=hours)


def constant_time_eq(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def _fernet(secret_key: str) -> Fernet:
    # Derive a stable Fernet key from the configured secret.
    digest = hashlib.sha256(secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str, secret_key: str) -> str:
    if not value:
        return value
    if not secret_key:
        raise ValueError("Encryption key is required")
    token = _fernet(secret_key).encrypt(value.encode("utf-8")).decode("utf-8")
    return _ENC_PREFIX + token


def decrypt_secret(value: str | None, secret_keys: str | list[str]) -> str | None:
    if value is None or value == "":
        return value
    if not value.startswith(_ENC_PREFIX):
        # Backward-compat for pre-existing plaintext values (migration path).
        return value
    token = value[len(_ENC_PREFIX) :]
    keys = [secret_keys] if isinstance(secret_keys, str) else secret_keys
    for key in keys:
        if not key:
            continue
        try:
            return _fernet(key).decrypt(token.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError):
            continue
    return None
