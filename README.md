# CV Parser

A complete, self-hosted CV screening toolkit built with **FastAPI** and vanilla HTML/CSS/JavaScript. It evaluates candidate CVs (`.pdf`, `.docx`, `.txt`, `.md`) against configurable criteria, scores and ranks them, stores applications in SQLite, and provides three ready-to-use interfaces:

- **Criteria & Setup dashboard** (`/`) — upload CVs, edit matching criteria, parse, review ranked results, and download CSV/JSON reports.
- **Candidate Portal** (`/apply`) — a simple application form where candidates submit their name, email, and CV.
- **Admin Panel** (`/admin`) — a token-protected review area to inspect applications, view/download CVs, change decisions, add notes, and export CSV.

The app is designed to be **copied to any machine and run with one click**, and to be **embedded into an existing website** or deployed with **Docker**.

---

## Screenshots

### Criteria & Setup dashboard (`/`)

![CV Parser criteria and setup dashboard](docs/screenshots/criteria-setup.png)

### Candidate Portal (`/apply`)

![Candidate application page](docs/screenshots/apply.png)

### Admin Panel (`/admin`)

![Admin applications panel](docs/screenshots/admin-panel.png)

---

## Features

- **Multi-format CV extraction** — reads PDF (`pypdf`), DOCX (`python-docx`, including table cells), TXT, and Markdown files.
- **Criteria-based matching** — required words, preferred keywords, target phrases, excluded words, regex patterns, and optional case sensitivity.
- **Transparent scoring** — every result shows which words, phrases, regexes, exclusions, and requirements matched, with per-CV warnings.
- **Ranked reports** — generates `report.csv` and `report.json`, sorted by passing filter, score, and filename.
- **Candidate workflow** — public `/apply` form saves the upload, extracts and evaluates the CV, auto-accepts or auto-rejects it, and stores it in SQLite.
- **Admin workflow** — token-protected application list with counts, search, CV preview/download, final status override, reviewer notes, and CSV export.
- **Cross-machine setup** — `setup.bat` installs Python 3.12 if needed (via `winget`, with a python.org installer fallback), creates `.venv`, and installs dependencies.
- **Configurable paths** — environment variables or a `.env` file can relocate the database, CVs, reports, criteria, and static files.
- **CORS support** — configurable allowed origins so an external web portal can call the API.
- **Docker support** — `Dockerfile` included for container deployments.
- **No build step** — frontend is plain HTML/CSS/JS served directly by FastAPI.

---

## Quick Start (Windows)

1. Run **`setup.bat`** once.
   - It finds Python 3.10+ already installed on the PC, or installs **Python 3.12** for the current user.
   - It creates a virtual environment in `.venv/`.
   - It installs everything in `requirements.txt`.
2. Start the app:
   - **`open_pages.bat`** — starts the server on `http://127.0.0.1:8000` and opens `/apply` and `/admin` in the default browser. Sets `ADMIN_TOKEN=admin` if no token is configured.
   - **`start_webapp.bat`** — starts the server only (serves the dashboard, candidate portal, admin panel, and API) with auto-reload.
3. Open the app:
   - Dashboard / Criteria & Setup: `http://127.0.0.1:8000/`
   - Candidate Portal: `http://127.0.0.1:8000/apply`
   - Admin Panel: `http://127.0.0.1:8000/admin`

Both launchers automatically run `setup.bat` if `.venv` is missing, so you can copy the project folder to another Windows PC and double-click a launcher.

> **Before exposing the app publicly**, set a strong `ADMIN_TOKEN` and configure `ALLOWED_ORIGINS` (see [Configuration](#configuration)).

---

## Manual Setup

Requirements: Python 3.10+ (3.12 recommended).

```powershell
# From the project directory in PowerShell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Start the full app (dashboard + candidate portal + admin + API)
.\.venv\Scripts\python.exe -m uvicorn main:application --host 127.0.0.1 --port 8000
```

To start the base parser API and static dashboard only (without the `/apply` and `/admin` routes):

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

To expose the app to other machines on the network, bind to `0.0.0.0` (ideally behind HTTPS and a reverse proxy):

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:application --host 0.0.0.0 --port 8000
```

---

## Project Structure

```text
CV-PARSER-main/
├── main.py                 # Combined entry point: API + apply/admin routes + static files
├── api.py                  # Core CV parser API and dashboard routes
├── apply_routes.py         # Candidate application, admin review, and export endpoints
├── config.py               # Environment/.env configuration and path resolution
├── db.py                   # SQLite storage (data/applications.db)
├── extractor.py            # Text extraction for PDF, DOCX, TXT, MD
├── matcher.py              # Criteria loading, phrase/regex matching, scoring
├── parse_cvs.py            # CLI batch parser and report writer
├── criteria.json           # Matching criteria
├── static/
│   ├── index.html          # Criteria & Setup dashboard
│   ├── apply.html          # Candidate Portal
│   └── admin.html          # Admin Panel
├── docs/screenshots/       # README screenshots
├── setup.bat               # One-click Windows installer
├── start_webapp.bat        # Start the web server
├── open_pages.bat          # Start the server and open candidate/admin pages
├── requirements.txt        # Python dependencies
├── Dockerfile              # Container image
├── .dockerignore
├── .env.example            # Configuration template
└── .gitignore
```

Generated at runtime (git-ignored): `cvs/` (uploaded CVs), `data/applications.db` (SQLite database), `report.csv`, `report.json`, `.venv/`, `__pycache__/`.

---

## How It Works

```text
Candidate or batch CV
        │
        ▼
 extractor.py  ──► plain text (PDF / DOCX / TXT / MD)
        │
        ▼
 matcher.py    ──► normalize whitespace, match required/target/exclude phrases + regex
        │
        ▼
 passed_filters + score + hit details
        │
        ├──► parse_cvs.py / dashboard ──► report.csv, report.json
        └──► apply_routes.py ──► evaluated vs min_score (default 4)
                                  └─► auto_status / stored in SQLite / admin review
```

- **`main:application`** mounts all API routes, the page routes (`/apply`, `/admin`), and static files. It is the recommended production entry point.
- **`api:app`** provides the core parser API plus the dashboard static files.
- **`api.py`** also serves the dashboard UI when run alone; `main.py` is required for `/apply` and `/admin`.

---

## Pages

| Page | URL | Description |
| --- | --- | --- |
| Criteria & Setup | `/` | Live server status, criteria editor, CV upload, parse action, ranked results with match details, and report downloads. |
| Candidate Portal | `/apply` | Clean application form (full name, email, CV upload with drag-and-drop, client-side validation, success receipt). |
| Admin Panel | `/admin` | Token sign-in, application counts, search by name/email, status filters, CV preview/download, decision updates with notes, and CSV export. |

---

## API Reference

All endpoints return JSON unless noted.

### Core parser endpoints (`api.py`)

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Health check (`{"status":"ok"}`). |
| `GET` | `/api/criteria` | Return the loaded and normalized criteria. |
| `PUT` | `/api/criteria` | Validate and save criteria to `criteria.json`. Rejects unknown fields, non-boolean `case_sensitive`, non-string list items, empty strings, and invalid regexes with `422`. |
| `POST` | `/api/cvs/upload` | Upload one or more CVs (`files` or `file` multipart fields). Sanitizes filenames, allows `.pdf`, `.docx`, `.txt`, `.md`, and avoids overwrites. |
| `GET` | `/api/cvs` | List supported CV files currently stored in `cvs/`. |
| `POST` | `/api/parse` | Evaluate all CVs in `cvs/`, write `report.csv` and `report.json` to `REPORT_DIR`, and return sorted results. |
| `GET` | `/api/reports/{fmt}` | Download `report.json` or `report.csv` (`fmt` = `json` or `csv`). Returns `404` if not generated yet. |

### Candidate and admin endpoints (`apply_routes.py`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/job` | Public | Public job summary: `required`, `preferred`, `experience`, `excluded`, `minimum_score`. |
| `POST` | `/api/apply` | Public | Multipart form fields: `candidate_name`, `email`, `cv`. Validates input, extracts text, evaluates the CV, auto-accepts if `passed_filters` is true and `score >= minimum_score` (default `4`), stores the application, and returns its id. |
| `GET` | `/api/admin/applications?status=all\|accepted\|rejected` | Admin | List applications with counts (`all`, `accepted`, `rejected`). |
| `GET` | `/api/admin/applications/{id}/cv?download=true` | Admin | View or download the stored CV file. |
| `PATCH` | `/api/admin/applications/{id}` | Admin | JSON body: `{"final_status": "accepted"\|"rejected", "notes": "..."}` (notes limited to 2000 chars). |
| `GET` | `/api/admin/export.csv` | Admin | Download all applications as `applications.csv`. |

**Admin authentication:** send the `ADMIN_TOKEN` as `X-Admin-Token: <token>`, `Authorization: Bearer <token>`, or the `admin_token` cookie. If `ADMIN_TOKEN` is not configured, admin endpoints return `401` with a configuration message. `open_pages.bat` defaults it to `admin` for local use; always change it for real deployments.

---

## Configuration

Settings can be provided as environment variables or in an optional `.env` file (copy `.env.example` to `.env`). Real environment variables take priority over `.env` values, and relative paths are resolved from the project folder.

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8000` | Port used by the launcher scripts. |
| `HOST` | `127.0.0.1` | Bind address used by the launcher scripts (`0.0.0.0` to accept external connections). |
| `ADMIN_TOKEN` | none (required for admin) | Token for `/admin` and `/api/admin/*`. |
| `ALLOWED_ORIGINS` | `*` | Comma-separated browser origins allowed to call the API. Set to your portal origin(s) in production. |
| `PROJECT_DIR` | project folder | Base folder for data, CVs, criteria, and reports. |
| `STATIC_DIR` | `static` | Folder containing `index.html`, `apply.html`, `admin.html`. |
| `CRITERIA_PATH` | `criteria.json` | Criteria JSON file. |
| `CVS_DIR` | `cvs` | Folder for uploaded CVs (created automatically). |
| `REPORT_DIR` | project folder | Output folder for `report.csv` and `report.json`. |
| `DATA_DIR` | `data` | Folder for the SQLite database. |
| `DB_PATH` | `data/applications.db` | SQLite database file. |

Example `.env`:

```dotenv
PORT=8000
HOST=127.0.0.1
ADMIN_TOKEN=change-me-to-a-strong-secret
ALLOWED_ORIGINS=https://portal.example.com
```

> The batch launchers read simple `KEY=VALUE` lines from `.env` (no inline comments). The Python app reads the same file.

---

## Criteria (`criteria.json`)

| Field | Meaning |
| --- | --- |
| `case_sensitive` | Boolean. `false` matches words, phrases, and regexes case-insensitively; `true` requires exact case. Default: `false`. |
| `required_words` | Words/phrases that must all be present for `passed_filters` to be `true`. Missing entries are reported in `missing_required`. |
| `target_words` | Optional keywords. Each matched word adds `1` to `score` and appears in `word_hits`. |
| `target_sentences` | Optional phrases/sentences. Each match is reported in `sentence_hits` and adds `2` to `score`. |
| `exclude_words` | Disqualifying words/phrases. Any match is reported in `excluded_hits` and makes `passed_filters` `false`. |
| `regex_patterns` | Regular expressions checked against the raw extracted text. Each matching pattern is reported in `regex_hits` and adds `1` to `score`. Invalid patterns are skipped and added to `warnings`. |

Word and phrase matching normalizes whitespace (repeated spaces, tabs, and line breaks collapse to a single space) and matches whole words/phrases. Regex checks use the raw extracted text without whitespace normalization. Missing or invalid criteria values fall back to sensible defaults (empty lists and `case_sensitive: false`).

### Scoring

```text
passed_filters = (all required_words matched) AND (no exclude_words matched)
score          = len(word_hits) + 2 * len(sentence_hits) + len(regex_hits)
```

`score` is always computed using the formula above, including for CVs where `passed_filters` is `false`.

For candidate applications, `minimum_score` (read from criteria when present, default `4`) is compared against `score`: an application is auto-accepted only when `passed_filters` is `true` **and** `score >= minimum_score`. Reviewers can still override the final status in the Admin Panel.

### Example `criteria.json`

```json
{
  "case_sensitive": false,
  "required_words": ["sql", "postgresql"],
  "target_words": ["docker", "kubernetes", "rest", "graphql", "typescript"],
  "target_sentences": ["led a team", "reduced latency", "production deployment"],
  "exclude_words": ["intern only"],
  "regex_patterns": ["\\b\\d+\\+?\\s+years?\\s+(of\\s+)?experience\\b"]
}
```

---

## CLI Usage

Evaluate a folder of CVs without starting the web server:

```powershell
# PowerShell (from the project directory)
.\.venv\Scripts\python.exe .\parse_cvs.py --cvs-dir .\cvs --criteria .\criteria.json --out-dir .
```

```bat
:: Command Prompt
cd /d "C:\path\to\cv-parser"
.venv\Scripts\python.exe parse_cvs.py --cvs-dir "C:\path\to\cv-parser\cvs" --criteria "C:\path\to\cv-parser\criteria.json" --out-dir "C:\path\to\cv-parser"
```

Omit flags to use defaults (`./cvs`, `./criteria.json`, project root):

```powershell
.\.venv\Scripts\python.exe .\parse_cvs.py
```

Add `-B` immediately after `python.exe` (for example, `.\.venv\Scripts\python.exe -B .\parse_cvs.py ...`) to avoid creating `__pycache__` directories.

| Flag | Default | Purpose |
| --- | --- | --- |
| `--cvs-dir` | `./cvs` relative to the project | Folder scanned recursively for `.pdf`, `.docx`, `.txt`, and `.md` files. |
| `--criteria` | `./criteria.json` | Criteria JSON file. |
| `--out-dir` | project root | Output folder for `report.csv` and `report.json`; created if missing. |

Results are sorted by `passed_filters` (passing first), then `score` (highest first), then `file` (ascending). An empty CV directory produces a header-only `report.csv` and `[]` in `report.json`. List fields in CSV are joined with `" | "`. The CSV is UTF-8 without BOM; `report.json` is UTF-8 and indented.

Report fields: `file`, `passed_filters`, `score`, `missing_required`, `excluded_hits`, `word_hits`, `sentence_hits`, `regex_hits`, `warnings`, `extracted_chars`.

---

## Using It on an Existing Website

- **Same site / reverse proxy (recommended):** serve the app under your domain and link or iframe `/apply` for candidates and `/admin` for reviewers. The built-in pages call the API with relative `/api/...` paths, so no frontend changes are needed.
- **Portal on another origin:** point the portal at the API base URL and set `ALLOWED_ORIGINS` to your portal's origin(s). `POST /api/apply` accepts `candidate_name`, `email`, and `cv` as multipart form data; admin calls send the token via `X-Admin-Token`.
- **Public access:** set `HOST=0.0.0.0` (or deploy with Docker) and put the app behind HTTPS (for example, nginx, Caddy, or IIS) with a strong `ADMIN_TOKEN`.

---

## Docker

```bash
docker build -t cv-parser .
docker run -d --name cv-parser -p 8000:8000 \
  -e ADMIN_TOKEN=change-me \
  -e ALLOWED_ORIGINS=https://portal.example.com \
  -v cvparser-data:/app/data \
  -v cvparser-cvs:/app/cvs \
  cv-parser
```

- The image runs `uvicorn main:application` on `0.0.0.0:8000` using `HOST`/`PORT`.
- `PORT`, `HOST`, `ALLOWED_ORIGINS`, and all path overrides can be passed with `-e`.
- Persist `/app/data` and `/app/cvs` (or configure `DATA_DIR`/`CVS_DIR`) so applications and CVs survive container restarts.
- `.env`, `.venv`, data, CVs, and reports are excluded from the image via `.dockerignore`.

---

## Scanned / Image-Only PDFs

PDFs without an embedded text layer (for example, scanned images) can extract to an empty string. Such CVs have `extracted_chars` equal to `0`, usually produce `passed_filters: false` and `score: 0`, and may have no extraction warning because the PDF was readable but contained no text. If a PDF is corrupted or unreadable, extraction fails with an error appended to `warnings` and `extracted_chars` is also `0`. The parser does not run OCR: run OCR on scanned PDFs first or provide a text-based version.

---

## Security and Deployment Notes

- Always set a strong `ADMIN_TOKEN` in production; the default `admin` used by `open_pages.bat` is only for local use.
- Restrict `ALLOWED_ORIGINS` to known origins instead of `*` when exposing the API to browsers on other domains.
- The application has no built-in user accounts or rate limiting; put it behind HTTPS and your web server/proxy for public deployments.
- Uploaded CV filenames are sanitized, CV downloads are served with safe content types and `X-Content-Type-Options: nosniff`, and admin routes require the token.

---

## Requirements

Listed in `requirements.txt`:

- `pypdf>=4.0.0`
- `python-docx>=1.1.0`
- `fastapi>=0.115.0`
- `uvicorn[standard]>=0.30.0`
- `python-multipart>=0.0.9`

Built-in modules (`sqlite3`, `http`, `json`, `csv`, etc.) need no installation.

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| "Python was not found" when running scripts | Run `setup.bat`; it locates or installs Python 3.12 for the current user. |
| `.venv\Scripts\python.exe` missing | Run `setup.bat`, or delete `.venv` and run `setup.bat` again. |
| Admin page says token invalid (`401`) | Use the same `ADMIN_TOKEN` the server was started with. Check `.env` or environment variables. |
| Port 8000 is already in use | Set `PORT=8080` in `.env` or the environment before starting the launcher. |
| Page shows old content after edits | Hard-refresh the browser (Ctrl+F5); restart `start_webapp.bat` if Python files changed while not using reload. |
| Uploaded PDF yields score 0 | It is probably a scanned/image-only PDF without a text layer; run OCR first. |
| Reports return 404 | Run `POST /api/parse` from the dashboard or call the CLI first. |

---

## Git Hygiene

Keep candidate CVs, the database, local config, and generated reports out of git. The included `.gitignore` already ignores:

```text
cvs/
data/
.env
report.csv
report.json
__pycache__/
.venv/
```

Do not commit personal CV files or generated reports unless there is a deliberate reason to do so.
