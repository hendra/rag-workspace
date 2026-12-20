from __future__ import annotations

import hashlib
from pathlib import Path

from app.core.config import get_settings


def ensure_storage_root() -> Path:
    settings = get_settings()
    root = Path(settings.storage_local_path)
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload(*, workspace_id: str, filename: str, content: bytes) -> tuple[str, str, int]:
    root = ensure_storage_root()
    sha = hashlib.sha256(content).hexdigest()
    safe_name = Path(filename).name or "upload.bin"
    rel = Path(workspace_id) / sha[:2] / f"{sha}_{safe_name}"
    dest = root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        dest.write_bytes(content)
    return str(rel), sha, len(content)


def read_file(storage_path: str) -> bytes:
    root = ensure_storage_root().resolve()
    dest = (root / storage_path).resolve()
    if root != dest and root not in dest.parents:
        raise ValueError("Invalid storage path")
    return dest.read_bytes()
