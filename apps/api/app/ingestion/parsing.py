from __future__ import annotations

import csv
import io
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader


def extract_text(filename: str, content: bytes) -> list[dict]:
    """Return list of sections: {text, page_number, section}."""
    ext = Path(filename).suffix.lower()
    if ext in {".txt", ".md"}:
        text = content.decode("utf-8", errors="ignore")
        return [{"text": text, "page_number": None, "section": None}]
    if ext == ".html" or ext == ".htm":
        soup = BeautifulSoup(content, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text("\n")
        return [{"text": text, "page_number": None, "section": None}]
    if ext == ".csv":
        text = content.decode("utf-8", errors="ignore")
        csv_reader = csv.reader(io.StringIO(text))
        lines = []
        for row in csv_reader:
            lines.append(" | ".join(cell.strip() for cell in row if cell.strip()))
        return [{"text": "\n".join(lines), "page_number": None, "section": "csv"}]
    if ext == ".pdf":
        pdf_reader = PdfReader(io.BytesIO(content))
        out = []
        for i, page in enumerate(pdf_reader.pages, start=1):
            out.append({"text": page.extract_text() or "", "page_number": i, "section": None})
        return out
    if ext == ".docx":
        doc = DocxDocument(io.BytesIO(content))
        paras = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
        return [{"text": "\n".join(paras), "page_number": None, "section": None}]
    # fallback
    try:
        return [
            {"text": content.decode("utf-8", errors="ignore"), "page_number": None, "section": None}
        ]
    except Exception:
        return [{"text": "", "page_number": None, "section": None}]
