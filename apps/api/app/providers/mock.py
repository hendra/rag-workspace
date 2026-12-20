from __future__ import annotations

import hashlib
import math


def mock_embed(text: str, dimension: int = 384) -> list[float]:
    # Deterministic pseudo-embedding from sha256 stream.
    h = hashlib.sha256(text.encode("utf-8")).digest()
    # expand by repeated hashing
    buf = bytearray(h)
    seed = h
    while len(buf) < dimension * 2:
        seed = hashlib.sha256(seed + h).digest()
        buf.extend(seed)
    vec = []
    for i in range(dimension):
        val = int.from_bytes(buf[i * 2 : i * 2 + 2], "big", signed=False)
        vec.append((val / 65535.0) * 2 - 1)
    # normalize
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def mock_generate(question: str, contexts: list[dict]) -> dict:
    # Deterministic answer citing available contexts.
    if not contexts:
        return {
            "answer": "I could not find relevant information in the selected knowledge base.",
            "citations": [],
        }
    citations = []
    lines = []
    for i, c in enumerate(contexts[:3], start=1):
        cid = f"c{i}"
        citations.append(
            {
                "citation_id": cid,
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "score": c.get("score"),
                "source_label": c.get("filename", "source"),
            }
        )
        snippet = c.get("text", "").strip().replace("\n", " ")
        if len(snippet) > 160:
            snippet = snippet[:157] + "..."
        lines.append(f"{snippet} [{cid}]")
    answer = "Based on the retrieved documents: " + " ".join(lines)
    return {"answer": answer, "citations": citations}
