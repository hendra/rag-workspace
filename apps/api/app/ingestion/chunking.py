from __future__ import annotations

import hashlib
import re


def _normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _token_count(text: str) -> int:
    return max(1, len(text.split()))


def chunk_text(
    text: str, *, strategy: str = "recursive", chunk_size: int = 500, overlap: int = 50
) -> list[dict]:
    text = _normalize(text)
    if not text:
        return []
    if strategy == "paragraph":
        parts = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        return _pack_parts(parts, chunk_size, overlap)
    if strategy == "markdown_heading":
        parts = []
        current: list[str] = []
        for line in text.split("\n"):
            if re.match(r"^#{1,6}\s", line) and current:
                parts.append("\n".join(current).strip())
                current = [line]
            else:
                current.append(line)
        if current:
            parts.append("\n".join(current).strip())
        parts = [p for p in parts if p]
        return _pack_parts(parts, chunk_size, overlap)
    if strategy == "token":
        words = text.split()
        chunks = []
        step = max(1, chunk_size - overlap)
        for i in range(0, len(words), step):
            piece = " ".join(words[i : i + chunk_size]).strip()
            if piece:
                chunks.append(_mk(piece))
            if i + chunk_size >= len(words):
                break
        return chunks
    # recursive/default
    return _recursive(text, chunk_size, overlap)


def _mk(text: str) -> dict:
    return {
        "text": text,
        "token_count": _token_count(text),
        "content_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def _pack_parts(parts: list[str], chunk_size: int, overlap: int) -> list[dict]:
    chunks: list[dict] = []
    buf: list[str] = []
    size = 0
    for part in parts:
        ptoks = _token_count(part)
        if buf and size + ptoks > chunk_size:
            chunks.append(_mk("\n\n".join(buf)))
            # overlap by keeping last part
            if overlap > 0 and buf:
                buf = [buf[-1]]
                size = _token_count(buf[0])
            else:
                buf = []
                size = 0
        buf.append(part)
        size += ptoks
    if buf:
        chunks.append(_mk("\n\n".join(buf)))
    # split any oversized
    out: list[dict] = []
    for c in chunks:
        if c["token_count"] > chunk_size * 1.5:
            out.extend(_recursive(c["text"], chunk_size, overlap))
        else:
            out.append(c)
    return out


def _recursive(text: str, chunk_size: int, overlap: int) -> list[dict]:
    seps = ["\n\n", "\n", ". ", " "]
    return [_mk(p) for p in _split_recursive(text, seps, chunk_size, overlap) if p.strip()]


def _split_recursive(text: str, seps: list[str], chunk_size: int, overlap: int) -> list[str]:
    if _token_count(text) <= chunk_size:
        return [text]
    sep = seps[0] if seps else " "
    for i, s in enumerate(seps):
        if s in text:
            sep = s
            seps = seps[i + 1 :]
            break
    else:
        sep = " "
        seps = []
    parts = text.split(sep)
    merged: list[str] = []
    buf = ""
    for part in parts:
        candidate = (buf + sep + part).strip() if buf else part.strip()
        if buf and _token_count(candidate) > chunk_size:
            merged.append(buf.strip())
            # overlap
            if overlap > 0:
                tail = " ".join(buf.split()[-overlap:])
                buf = (tail + " " + part).strip()
            else:
                buf = part.strip()
        else:
            buf = candidate
    if buf.strip():
        merged.append(buf.strip())
    # if still too big, recurse
    out: list[str] = []
    for m in merged:
        if _token_count(m) > chunk_size and seps:
            out.extend(_split_recursive(m, seps, chunk_size, overlap))
        elif _token_count(m) > chunk_size:
            # hard split
            words = m.split()
            step = max(1, chunk_size - overlap)
            for i in range(0, len(words), step):
                piece = " ".join(words[i : i + chunk_size]).strip()
                if piece:
                    out.append(piece)
                if i + chunk_size >= len(words):
                    break
        else:
            out.append(m)
    return out
