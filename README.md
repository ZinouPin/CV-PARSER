# CV Parser

Evaluates CV files (`.pdf`, `.docx`, `.txt`, `.md`) against `criteria.json`, stores candidate applications in SQLite, and provides a candidate application page, an admin review panel, and CSV/JSON reports.

## Quick Start (Windows)

1. Run `setup.bat` once. It finds (or installs) Python 3.12 for the current user, creates `.venv`, and installs `requirements.txt`.
2. Start the app with `open_pages.bat` (starts the server and opens the candidate and admin pages) or `start_webapp.bat` (starts the server only).

Both launchers automatically run `setup.bat` if `.venv` is missing, so copying the folder to another PC and double-clicking is enough.

| Page | URL | Purpose |
| --- | --- | --- |
| Parser UI | `http://127.0.0.1:8000/` | Upload CVs, edit criteria, parse, download reports |
| Candidate portal | `http://127.0.0.1:8000/apply` | Candidate application form |
| Admin panel | `http://127.0.0.1:8000/admin` | Review applications, download CVs, export CSV |

The admin panel and `/api/admin/*` endpoints require an admin token (`ADMIN_TOKEN`). `open_pages.bat` uses `admin` when the variable is not set; set your own token before going live.

## Configuration

Settings can be provided as environment variables or in an optional `.env` file (copy `.env.example` to `.env`). Real environment variables take priority over `.env`. Relative paths are resolved from the project folder.

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8000` | Port used by the launcher scripts. |
| `HOST` | `127.0.0.1` | Bind address used by the launcher scripts (`0.0.0.0` to accept external connections). |
| `ADMIN_TOKEN` | none (required for admin) | Token for `/admin` and `/api/admin/*`; sent as `X-Admin-Token`, `Authorization: Bearer ...`, or the `admin_token` cookie. |
| `ALLOWED_ORIGINS` | `*` | Comma-separated browser origins allowed to call the API. Set to your portal origin(s) in production. |
| `PROJECT_DIR` | project folder | Base folder for data, CVs, criteria, and reports. |
| `STATIC_DIR` | `static` | Folder containing `index.html`, `apply.html`, `admin.html`. |
| `CRITERIA_PATH` | `criteria.json` | Criteria JSON file. |
| `CVS_DIR` | `cvs` | Folder for uploaded CVs (created automatically). |
| `REPORT_DIR` | project folder | Output folder for `report.csv` and `report.json`. |
| `DATA_DIR` | `data` | Folder for the SQLite database. |
| `DB_PATH` | `data/applications.db` | SQLite database file. |

## Putting It on an Existing Website

- **Same site / reverse proxy (recommended):** serve the app under your site or domain and link or iframe `/apply` for candidates and `/admin` for reviewers. The built-in pages call the API with relative `/api/...` paths, so no frontend changes are needed.
- **Portal on another origin:** point the portal at the API base URL and set `ALLOWED_ORIGINS` to the portal's origin. `POST /api/apply` accepts `candidate_name`, `email`, and `cv` as multipart form data; admin calls send the token via `X-Admin-Token`.
- **Public access:** behind a public domain, set `HOST=0.0.0.0` (or deploy with Docker) and put it behind HTTPS (for example, a reverse proxy such as nginx, Caddy, or IIS), with a strong `ADMIN_TOKEN`.

## Docker

```bash
docker build -t cv-parser .
docker run -d --name cv-parser -p 8000:8000 -e ADMIN_TOKEN=change-me -v cvparser-data:/app/data cv-parser
```

`PORT`, `HOST`, `ALLOWED_ORIGINS`, and the path overrides above can be passed with `-e`. Persist `/app/data` and `/app/cvs` (or configure `DATA_DIR`/`CVS_DIR`) so applications survive container restarts.

## Manual Setup and CLI

```powershell
# From the project directory in PowerShell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\parse_cvs.py --cvs-dir .\cvs --criteria .\criteria.json --out-dir .
```

From Command Prompt (`cmd.exe`):

```bat
cd /d "C:\path\to\cv-parser"
.venv\Scripts\python.exe parse_cvs.py --cvs-dir "C:\path\to\cv-parser\cvs" --criteria "C:\path\to\cv-parser\criteria.json" --out-dir "C:\path\to\cv-parser"
```

Defaults are used when flags are omitted:

```powershell
.\.venv\Scripts\python.exe .\parse_cvs.py
```

Add `-B` immediately after `python.exe` (for example, `.\.venv\Scripts\python.exe -B .\parse_cvs.py ...`) if you want to avoid creating `__pycache__` directories while running.

### CLI flags

| Flag | Default | Purpose |
| --- | --- | --- |
| `--cvs-dir` | `./cvs` relative to the project | Folder scanned recursively for `.pdf`, `.docx`, `.txt`, and `.md` files. |
| `--criteria` | `./criteria.json` | Criteria JSON file. |
| `--out-dir` | project root | Output folder for `report.csv` and `report.json`; created if missing. |

Results are sorted by `passed_filters` (passing first), then `score` (highest first), then `file` (ascending). An empty CV directory produces a header-only `report.csv` and `[]` in `report.json`. List fields in CSV are joined with `" | "`. The CSV is UTF-8 without BOM; `report.json` is UTF-8 and indented.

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

## Scanned / image-only PDFs

PDFs without an embedded text layer (for example, scanned images) can extract to an empty string. Such CVs have `extracted_chars` equal to `0`, usually produce `passed_filters: false` and `score: 0`, and may have no extraction warning because the PDF was readable but contained no text. If a PDF is corrupted or unreadable, extraction fails with an error appended to `warnings` and `extracted_chars` is also `0`. The parser does not run OCR: run OCR on scanned PDFs first or provide a text-based version.

## Git hygiene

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
