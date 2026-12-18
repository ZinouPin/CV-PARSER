"""FastAPI backend for the CV parser."""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO

from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import matcher
import parse_cvs

logger = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parent
CVS_DIR = PROJECT_DIR / "cvs"
CRITERIA_PATH = PROJECT_DIR / "criteria.json"
REPORT_DIR = PROJECT_DIR
STATIC_DIR = PROJECT_DIR / "static"

ALLOWED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt", ".md"})
REPORT_FORMATS = {
    "json": "application/json",
    "csv": "text/csv; charset=utf-8",
}
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)
_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9_-]+")
_CRITERIA_KEYS = frozenset(
    {
        "case_sensitive",
        "required_words",
        "target_words",
        "target_sentences",
        "exclude_words",
        "regex_patterns",
    }
)
_CRITERIA_LIST_KEYS = (
    "required_words",
    "target_words",
    "target_sentences",
    "exclude_words",
    "regex_patterns",
)
MAX_FILENAME_STEM_LENGTH = 120
UPLOAD_CHUNK_SIZE = 1024 * 1024

app = FastAPI(title="CV Parser API", version="1.0.0")


def sanitize_filename(filename: str | None) -> str:
    """Return a safe basename with an allowed CV extension."""
    if not filename or not filename.strip():
        raise ValueError("Filename is required.")

    name = unicodedata.normalize("NFKC", filename)
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch >= " " and ch != "\x7f").strip()
    name = name.lstrip(".")
    if not name:
        raise ValueError("Filename is empty after sanitization.")

    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(f"Unsupported file extension; allowed extensions are: {allowed}.")

    stem = name[: -len(suffix)]
    stem = _UNSAFE_FILENAME_CHARS.sub("_", stem).strip("._-")
    if not stem:
        stem = "file"
    if stem.upper() in _WINDOWS_RESERVED_NAMES:
        stem = f"_{stem}"
    stem = stem[:MAX_FILENAME_STEM_LENGTH]
    return f"{stem}{suffix}"


def validate_criteria_payload(payload: object) -> dict:
    """Validate a criteria payload and return normalized criteria."""
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=422, detail="Criteria payload must be a JSON object."
        )

    unknown_keys = sorted(set(payload) - _CRITERIA_KEYS)
    if unknown_keys:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown criteria field(s): {', '.join(unknown_keys)}.",
        )

    if "case_sensitive" in payload and not isinstance(payload["case_sensitive"], bool):
        raise HTTPException(
            status_code=422, detail="'case_sensitive' must be a boolean."
        )

    for key in _CRITERIA_LIST_KEYS:
        if key not in payload:
            continue
        value = payload[key]
        if not isinstance(value, list) or any(
            not isinstance(item, str) for item in value
        ):
            raise HTTPException(
                status_code=422, detail=f"'{key}' must be a list of strings."
            )
        if any(not item.strip() for item in value):
            raise HTTPException(
                status_code=422, detail=f"'{key}' must not contain empty strings."
            )

    validated = matcher.validate_criteria(payload)
    flags = 0 if validated["case_sensitive"] else re.IGNORECASE
    regex_errors: list[str] = []
    for pattern in validated["regex_patterns"]:
        try:
            re.compile(pattern, flags)
        except re.error as exc:
            regex_errors.append(f"{pattern!r}: {exc}")
    if regex_errors:
        raise HTTPException(
            status_code=422,
            detail="Invalid regex pattern(s): " + "; ".join(regex_errors),
        )

    return validated


def _write_json_atomic(path: Path, data: object) -> None:
    """Write JSON with UTF-8 encoding and replace the target atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_path, path)
    except Exception:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _open_unique_destination(directory: Path, filename: str) -> tuple[Path, BinaryIO]:
    """Create a new file without overwriting an existing CV of the same name."""
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 0
    while True:
        candidate_name = filename if counter == 0 else f"{stem}_{counter}{suffix}"
        candidate = directory / candidate_name
        try:
            handle = candidate.open("xb")
        except FileExistsError:
            counter += 1
            continue
        return candidate, handle


async def _save_upload(
    directory: Path, upload: UploadFile, safe_name: str
) -> tuple[Path, int]:
    destination, handle = _open_unique_destination(directory, safe_name)
    size = 0
    try:
        with handle:
            while True:
                chunk = await upload.read(UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                handle.write(chunk)
                size += len(chunk)
    except Exception:
        try:
            destination.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return destination, size


@app.get("/api/health")
def health() -> dict:
    """Return API health status."""
    return {"status": "ok"}


@app.get("/api/criteria")
def get_criteria() -> dict:
    """Return the currently loaded criteria."""
    return matcher.load_criteria(CRITERIA_PATH)


@app.put("/api/criteria")
def put_criteria(payload: dict[str, Any] = Body(...)) -> dict:
    """Validate and save criteria.json, returning the saved criteria."""
    validated = validate_criteria_payload(payload)
    try:
        _write_json_atomic(CRITERIA_PATH, validated)
    except OSError as exc:
        raise HTTPException(
            status_code=500, detail=f"Could not save criteria: {exc}"
        ) from exc
    return validated


@app.post("/api/cvs/upload")
async def upload_cvs(
    files: list[UploadFile] | None = File(default=None),
    file: list[UploadFile] | None = File(default=None),
) -> dict:
    """Accept one or more CV files and save them under cvs/ with safe names."""
    uploads: list[UploadFile] = []
    if files:
        uploads.extend(files)
    if file:
        uploads.extend(file)
    if not uploads:
        raise HTTPException(status_code=400, detail="At least one CV file is required.")

    prepared: list[tuple[UploadFile, str, str]] = []
    errors: list[str] = []
    for upload in uploads:
        original_name = upload.filename or ""
        try:
            safe_name = sanitize_filename(original_name)
        except ValueError as exc:
            errors.append(f"{original_name or '<missing filename>'}: {exc}")
            continue
        prepared.append((upload, safe_name, original_name))

    if errors:
        for upload in uploads:
            await upload.close()
        raise HTTPException(status_code=400, detail="; ".join(errors))

    uploaded: list[dict[str, Any]] = []
    saved_paths: list[Path] = []
    try:
        try:
            CVS_DIR.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise HTTPException(
                status_code=500, detail=f"Could not create CVS directory: {exc}"
            ) from exc

        for upload, safe_name, original_name in prepared:
            try:
                destination, size = await _save_upload(CVS_DIR, upload, safe_name)
            except OSError as exc:
                raise HTTPException(
                    status_code=500, detail=f"Failed to save '{safe_name}': {exc}"
                ) from exc
            saved_paths.append(destination)
            uploaded.append(
                {
                    "filename": destination.name,
                    "original_filename": original_name,
                    "size": size,
                }
            )
    except Exception as exc:
        for path in saved_paths:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        if not isinstance(exc, HTTPException):
            logger.exception("Failed to save uploaded CV files")
        raise
    finally:
        for upload in uploads:
            await upload.close()

    return {"uploaded": uploaded, "count": len(uploaded)}


@app.get("/api/cvs")
def list_cvs() -> dict:
    """List supported CV files currently stored under cvs/."""
    files: list[dict[str, Any]] = []
    for path in parse_cvs.find_cv_files(CVS_DIR):
        try:
            stats = path.stat()
            relative_name = path.relative_to(CVS_DIR).as_posix()
        except (OSError, ValueError):
            continue
        files.append(
            {
                "filename": relative_name,
                "size": stats.st_size,
                "modified_at": datetime.fromtimestamp(
                    stats.st_mtime, tz=timezone.utc
                ).isoformat(),
            }
        )
    return {"files": files, "count": len(files)}


@app.post("/api/parse")
def parse_all_cvs() -> dict:
    """Evaluate all CVs in cvs/, write both reports, and return sorted results."""
    criteria = matcher.load_criteria(CRITERIA_PATH)
    results = parse_cvs.parse_cv_files(CVS_DIR, criteria)
    try:
        parse_cvs.write_reports(results, REPORT_DIR)
    except OSError as exc:
        raise HTTPException(
            status_code=500, detail=f"Could not write reports: {exc}"
        ) from exc
    return {"count": len(results), "results": results}


@app.get("/api/reports/{fmt}")
def get_report(fmt: str) -> FileResponse:
    """Download report.json or report.csv."""
    report_format = fmt.lower()
    if report_format not in REPORT_FORMATS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported report format. Use 'json' or 'csv'.",
        )
    report_path = REPORT_DIR / f"report.{report_format}"
    if not report_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"report.{report_format} not found. Run POST /api/parse first.",
        )
    return FileResponse(
        path=report_path,
        media_type=REPORT_FORMATS[report_format],
        filename=report_path.name,
    )


# Mount the static UI last so every /api/* route above keeps priority.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
