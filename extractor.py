"""Extract plain text from PDF, DOCX, TXT, and Markdown files."""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt", ".md"})


def _extract_pdf(file_path: Path) -> str:
    """Extract text from all pages of a PDF file."""
    from pypdf import PdfReader

    reader = PdfReader(str(file_path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _extract_docx(file_path: Path) -> str:
    """Extract text from DOCX paragraphs and table cells."""
    from docx import Document

    document = Document(str(file_path))
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def _extract_plain_text(file_path: Path) -> str:
    """Extract UTF-8 text from a TXT or Markdown file."""
    return file_path.read_text(encoding="utf-8", errors="ignore")


def extract_with_status(file_path: Path) -> tuple[str, str | None]:
    """Return (extracted_text, None) on success or ("", error_message) on failure."""
    try:
        path = Path(file_path)
    except Exception as exc:
        message = f"Invalid file path {file_path!r}: {type(exc).__name__}: {exc}"
        logger.error(message)
        return "", message

    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        message = f"Unsupported file extension {extension!r} for {path}"
        logger.warning(message)
        return "", message

    try:
        if extension == ".pdf":
            return _extract_pdf(path), None
        if extension == ".docx":
            return _extract_docx(path), None
        return _extract_plain_text(path), None
    except Exception as exc:
        message = f"Failed to extract text from {path}: {type(exc).__name__}: {exc}"
        logger.error(message)
        return "", message


def extract_text(file_path: Path) -> str:
    """Return extracted text, or an empty string when extraction fails."""
    text, _ = extract_with_status(file_path)
    return text
