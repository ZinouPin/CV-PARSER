# apply_routes.py
import json, os, uuid, pathlib
from datetime import datetime, timezone
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request, BackgroundResponse
from fastapi.responses import JSONResponse, FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import sqlite3

from db import init_db, get_conn
from extractor import extract_text
from matcher import score_cv

PROJECT_ROOT = pathlib.Path(__file__).parent.parent
CRITERIA_PATH = PROJECT_ROOT / "criteria.json"
UPLOAD_DIR = PROJECT_ROOT / "cvs"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")

if not ADMIN_TOKEN:
    raise RuntimeError("ADMIN_TOKEN environment variable must be set.")

app = FastAPI(title="CV Parser Apply & Admin")

# -------------------------------------------------
# Helper: verify admin token
# -------------------------------------------------
def admin_required(request: Request) -> bool:
    auth = request.headers.get("Authorization", "")
    # Accept either Bearer token or a simple X-Admin-Token header
    token = None
    if auth.startswith("Bearer "):
        token = auth[7:]
    else:
        token = request.headers.get("X-Admin-Token")
    if not token or token != ADMIN_TOKEN:
        return False
    return True

# -------------------------------------------------
# POST /api/apply
# -------------------------------------------------
@app.post("/api/apply", response_class=JSONResponse)
async def apply(
    request: Request,
    candidate_name: str = Form(...),
    email: str = Form(...),
    cv: UploadFile = File(...),
):
    # Validate file extension
    ext = pathlib.Path(cv.filename).suffix.lower()
    if ext not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    # Save file under cvs/ with UUID prefix
    safe_name = f"{uuid.uuid4()}_{pathlib.Path(cv.filename).name}"
    store_path = UPLOAD_DIR / safe_name
    content = await cv.read()
    store_path.write_bytes(content)

    # Extract text
    try:
        raw = extract_text(str(store_path))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {exc}")

    # Score via matcher
    score, matched, reasons = score_cv(raw)

    # Read criteria to obtain min_score
    try:
        with CRITERIA_PATH.open("r", encoding="utf-8") as f:
            criteria = json.load(f)
    except Exception:
        raise HTTPException(status_code=500, detail="Could not read criteria.json")

    min_score = criteria.get("min_score", 0)

    auto_status = "accepted" if score >= min_score else "rejected"
    final_status = auto_status

    # Persist to SQLite
    created_at = datetime.now(timezone.utc).isoformat()
    with get_conn() as con:
        con.execute(
            """INSERT INTO applications
               (candidate_name, email, filename, stored_path, score,
                auto_status, final_status, matched_json, reasons_json,
                notes, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                candidate_name,
                email,
                cv.filename,
                safe_name,
                score,
                auto_status,
                final_status,
                json.dumps(matched),
                json.dumps(reasons),
                "",
                created_at,
            ),
        )
        app_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]

    return {
        "id": app_id,
        "candidate_name": candidate_name,
        "email": email,
        "filename": cv.filename,
        "score": score,
        "auto_status": auto_status,
        "final_status": final_status,
        "matched_json": matched,
        "reasons_json": reasons,
    }

# -------------------------------------------------
# GET /api/job – public job requirements (no raw regex internals)
# -------------------------------------------------
@app.get("/api/job", response_class=JSONResponse)
async def job_info():
    try:
        with CRITERIA_PATH.open("r", encoding="utf-8") as f:
            criteria = json.load(f)
    except Exception:
        raise HTTPException(status_code=500, detail="Could not read criteria.json")

    # Return only user‑visible fields; exclude raw regex patterns
    return {
        "case_sensitive": criteria.get("case_sensitive", False),
        "required_words": criteria.get("required_words", []),
        "target_words": criteria.get("target_words", []),
        "target_sentences": criteria.get("target_sentences", []),
        "exclude_words": criteria.get("exclude_words", []),
    }

# -------------------------------------------------
# GET /api/admin/applications
# -------------------------------------------------
@app.get("/api/admin/applications", response_class=JSONResponse)
async def admin_list(request: Request, status: str = "all"):
    if not admin_required(request):
        raise HTTPException(status_code=401, detail="Admin token required")
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    if status == "all":
        cur.execute(
            "SELECT id, candidate_name, email, score, auto_status, final_status, matched_json, reasons_json, notes FROM applications"
        )
    else:
        cur.execute(
            "SELECT id, candidate_name, email, score, auto_status, final_status, matched_json, reasons_json, notes FROM applications WHERE final_status = ?",
            (status,),
        )
    rows = cur.fetchall()
    apps = []
    for r in rows:
        apps.append(
            {
                "id": r["id"],
                "candidate_name": r["candidate_name"],
                "email": r["email"],
                "score": r["score"],
                "auto_status": r["auto_status"],
                "final_status": r["final_status"],
                "matched_json": json.loads(r["matched_json"]) if r["matched_json"] else [],
                "reasons_json": json.loads(r["reasons_json"]) if r["reasons_json"] else [],
                "notes": r["notes"],
            }
        )
    return apps

# -------------------------------------------------
# PATCH /api/admin/applications/{id}
# -------------------------------------------------
@app.patch("/api/admin/applications/{app_id}", response_class=JSONResponse)
async def admin_override(request: Request, app_id: int):
    if not admin_required(request):
        raise HTTPException(status_code=401, detail="Admin token required")
    body = await request.json()
    final_status = body.get("final_status")  # "accepted" or "rejected"
    notes = body.get("notes", "")
    if final_status not in ("accepted", "rejected"):
        raise HTTPException(status_code=400, detail="final_status must be accepted or rejected")
    con = sqlite3.connect(str(DB_PATH))
    con.execute(
        "UPDATE applications SET final_status = ?, notes = ? WHERE id = ?",
        (final_status, notes, app_id),
    )
    con.commit()
    return {"id": app_id, "final_status": final_status, "notes": notes}

# -------------------------------------------------
# GET /api/admin/export.csv
# -------------------------------------------------
@app.get("/api/admin/export.csv", response_class=FileResponse)
async def admin_export_csv(request: Request):
    if not admin_required(request):
        raise HTTPException(status_code=401, detail="Admin token required")
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    cur = con.execute(
        "SELECT id, candidate_name, email, score, auto_status, final_status, notes FROM applications"
    )
    rows = cur.fetchall()
    # Build CSV string
    lines = []
    # header
    lines.append("id,candidate_name,email,score,auto_status,final_status,notes")
    for r in rows:
        # Simple escaping: quote fields containing commas or quotes
        def esc(v):
            v = str(v) if v is not None else ""
            if "," in v or '"' in v:
                v = f'"{v.replace(chr(34), chr(34)*2)}"'
            return v
        lines.append(",".join(esc(v) for v in [r["id"], r["candidate_name"], r["email"], r["score"], r["auto_status"], r["final_status"], r["notes"]]))
    csv_content = "\n".join(lines)
    csv_path = PROJECT_ROOT / "application-export.csv"
    csv_path.write_text(csv_content, encoding="utf-8")
    return FileResponse(path=str(csv_path), media_type="text/csv", filename="application-export.csv")

# -------------------------------------------------
# Root path health check (optional)
# -------------------------------------------------
@app.get("/api/health", response_class=JSONResponse)
async def health():
    return {"status": "ok"}
