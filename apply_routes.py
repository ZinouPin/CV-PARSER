"""Candidate application and admin review endpoints."""

from __future__ import annotations

import csv
import hmac
import io
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from urllib.parse import unquote

from db import get_conn, init_db
from extractor import SUPPORTED_EXTENSIONS, extract_with_status
from matcher import evaluate_cv

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
CRITERIA_PATH = BASE_DIR / "criteria.json"
UPLOAD_DIR = BASE_DIR / "cvs"

DEFAULT_MIN_SCORE = 4
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}

init_db()

app = FastAPI(title="CV Parser")


# ---------------------------------------------------------------- helpers
def load_criteria() -> dict:
    try:
        with CRITERIA_PATH.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        raise HTTPException(status_code=500, detail="Criteria could not be read.")


def min_score(criteria: dict) -> int:
    try:
        return int(criteria.get("min_score", DEFAULT_MIN_SCORE))
    except (TypeError, ValueError):
        return DEFAULT_MIN_SCORE


def require_admin(request: Request) -> None:
    expected = os.getenv("ADMIN_TOKEN", "").strip()
    if not expected:
        raise HTTPException(
            status_code=401,
            detail="Admin access is not configured. Set ADMIN_TOKEN and restart the server.",
        )
    candidates: list[str] = []
    header_token = request.headers.get("X-Admin-Token", "").strip()
    if header_token:
        candidates.append(header_token)
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        candidates.append(authorization[7:].strip())
    cookie_token = request.cookies.get("admin_token", "").strip()
    if cookie_token:
        candidates.append(cookie_token)
        candidates.append(unquote(cookie_token))
    if not any(
        candidate and hmac.compare_digest(candidate, expected)
        for candidate in candidates
    ):
        raise HTTPException(status_code=401, detail="Invalid admin token.")


def public_job(criteria: dict) -> dict:
    return {
        "required": criteria.get("required_words", []),
        "preferred": criteria.get("target_words", []),
        "experience": criteria.get("target_sentences", []),
        "excluded": criteria.get("exclude_words", []),
        "minimum_score": min_score(criteria),
    }


def build_reasons(evaluation: dict) -> list[str]:
    reasons: list[str] = []
    if evaluation["missing_required"]:
        reasons.append("Missing required skills: " + ", ".join(evaluation["missing_required"]))
    else:
        reasons.append("All required skills found.")
    if evaluation["excluded_hits"]:
        reasons.append("Contains excluded wording: " + ", ".join(evaluation["excluded_hits"]))
    if evaluation["word_hits"]:
        reasons.append("Preferred skills found: " + ", ".join(evaluation["word_hits"]))
    if evaluation["sentence_hits"]:
        reasons.append("Relevant experience found: " + ", ".join(evaluation["sentence_hits"]))
    if evaluation["regex_hits"]:
        reasons.append("Experience statement found.")
    if evaluation["warnings"]:
        reasons.append("Some patterns could not be checked.")
    return reasons


def build_matched(criteria: dict, evaluation: dict) -> dict:
    required = criteria.get("required_words", [])
    missing = set(evaluation["missing_required"])
    return {
        "required": [word for word in required if word not in missing],
        "missing": evaluation["missing_required"],
        "preferred": evaluation["word_hits"],
        "experience": evaluation["sentence_hits"],
        "statements": len(evaluation["regex_hits"]),
        "excluded": evaluation["excluded_hits"],
    }


def row_to_application(row) -> dict:
    return {
        "id": row["id"],
        "name": row["candidate_name"],
        "email": row["email"],
        "filename": row["filename"],
        "score": row["score"],
        "auto_status": row["auto_status"],
        "final_status": row["final_status"],
        "matched": json.loads(row["matched_json"]) if row["matched_json"] else {},
        "reasons": json.loads(row["reasons_json"]) if row["reasons_json"] else [],
        "notes": row["notes"] or "",
        "created_at": row["created_at"],
    }


# ------------------------------------------------------------------ pages
@app.get("/apply", include_in_schema=False)
def apply_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "apply.html")


@app.get("/admin", include_in_schema=False)
def admin_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "admin.html")


# ------------------------------------------------------------- public API
@app.get("/api/job", response_class=JSONResponse)
def job_info() -> dict:
    return public_job(load_criteria())


@app.post("/api/apply", response_class=JSONResponse)
async def apply(
    candidate_name: str = Form(...),
    email: str = Form(...),
    cv: UploadFile = File(...),
) -> dict:
    name = candidate_name.strip()
    address = email.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Enter your name.")
    if not EMAIL_RE.match(address):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")

    original = Path(cv.filename or "").name
    extension = Path(original).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail="Upload a PDF, DOCX, TXT or MD file.",
        )

    content = await cv.read()
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The file is larger than 10 MB.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = SAFE_NAME_RE.sub("_", original).strip("_") or f"cv{extension}"
    stored_name = f"{uuid.uuid4().hex[:12]}_{safe_name}"
    stored_path = UPLOAD_DIR / stored_name
    stored_path.write_bytes(content)

    text, error = extract_with_status(stored_path)
    if error or not text.strip():
        stored_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=422,
            detail="Text could not be read from this file. Try a different copy.",
        )

    criteria = load_criteria()
    evaluation = evaluate_cv(str(stored_path), text, criteria)
    threshold = min_score(criteria)
    accepted = bool(evaluation["passed_filters"]) and evaluation["score"] >= threshold
    status = "accepted" if accepted else "rejected"

    matched = build_matched(criteria, evaluation)
    reasons = build_reasons(evaluation)
    created_at = datetime.now(timezone.utc).isoformat()

    with get_conn() as con:
        cursor = con.execute(
            """INSERT INTO applications
               (candidate_name, email, filename, stored_path, score,
                auto_status, final_status, matched_json, reasons_json,
                notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                name,
                address,
                original,
                stored_name,
                evaluation["score"],
                status,
                status,
                json.dumps(matched),
                json.dumps(reasons),
                "",
                created_at,
            ),
        )
        application_id = cursor.lastrowid

    return {
        "id": application_id,
        "message": "Your application was submitted successfully.",
    }


# -------------------------------------------------------------- admin API
@app.get("/api/admin/applications", response_class=JSONResponse)
def admin_list(request: Request, status: str = "all") -> dict:
    require_admin(request)
    if status not in {"all", "accepted", "rejected"}:
        raise HTTPException(status_code=422, detail="Unknown status filter.")

    with get_conn() as con:
        counts = {
            "all": con.execute("SELECT COUNT(*) FROM applications").fetchone()[0],
            "accepted": con.execute(
                "SELECT COUNT(*) FROM applications WHERE final_status = 'accepted'"
            ).fetchone()[0],
            "rejected": con.execute(
                "SELECT COUNT(*) FROM applications WHERE final_status = 'rejected'"
            ).fetchone()[0],
        }
        if status == "all":
            rows = con.execute(
                "SELECT * FROM applications ORDER BY created_at DESC, id DESC"
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM applications WHERE final_status = ? "
                "ORDER BY created_at DESC, id DESC",
                (status,),
            ).fetchall()

    return {
        "counts": counts,
        "applications": [row_to_application(row) for row in rows],
    }


@app.get("/api/admin/applications/{application_id}/cv")
def admin_cv(application_id: int, request: Request, download: bool = False) -> FileResponse:
    require_admin(request)
    with get_conn() as con:
        row = con.execute(
            "SELECT stored_path, filename FROM applications WHERE id = ?",
            (application_id,),
        ).fetchone()
    if row is None or not row["stored_path"]:
        raise HTTPException(status_code=404, detail="CV not found.")

    base_dir = UPLOAD_DIR.resolve()
    stored_name = Path(row["stored_path"]).name
    target = (base_dir / stored_name).resolve()
    if target.parent != base_dir or not target.is_file():
        raise HTTPException(status_code=404, detail="CV not found.")

    extension = target.suffix.lower()
    if extension not in MEDIA_TYPES:
        raise HTTPException(status_code=404, detail="CV not found.")

    display_name = (row["filename"] or target.name).replace('"', "").replace("\r", "").replace("\n", "")
    disposition = "attachment" if download else "inline"
    headers = {
        "Content-Disposition": f'{disposition}; filename="{display_name}"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }
    return FileResponse(target, media_type=MEDIA_TYPES[extension], headers=headers)


@app.patch("/api/admin/applications/{application_id}", response_class=JSONResponse)
async def admin_update(application_id: int, request: Request) -> dict:
    require_admin(request)
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid request body.")

    final_status = str(body.get("final_status", "")).strip()
    notes = str(body.get("notes", "")).strip()
    if final_status not in {"accepted", "rejected"}:
        raise HTTPException(status_code=422, detail="Status must be accepted or rejected.")
    if len(notes) > 2000:
        raise HTTPException(status_code=422, detail="Notes are limited to 2000 characters.")

    with get_conn() as con:
        row = con.execute(
            "SELECT id FROM applications WHERE id = ?", (application_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Application not found.")
        con.execute(
            "UPDATE applications SET final_status = ?, notes = ? WHERE id = ?",
            (final_status, notes, application_id),
        )
        updated = con.execute(
            "SELECT * FROM applications WHERE id = ?", (application_id,)
        ).fetchone()

    return row_to_application(updated)


@app.get("/api/admin/export.csv")
def admin_export(request: Request) -> Response:
    require_admin(request)
    with get_conn() as con:
        rows = con.execute(
            "SELECT * FROM applications ORDER BY created_at DESC, id DESC"
        ).fetchall()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "candidate_name",
            "email",
            "filename",
            "score",
            "auto_status",
            "final_status",
            "notes",
            "created_at",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row["id"],
                row["candidate_name"],
                row["email"],
                row["filename"],
                row["score"],
                row["auto_status"],
                row["final_status"],
                row["notes"] or "",
                row["created_at"],
            ]
        )

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="applications.csv"'},
    )
