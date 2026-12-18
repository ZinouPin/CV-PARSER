# CV Parser

Evaluates CV files (`.pdf`, `.docx`, `.txt`, `.md`) against `criteria.json` and writes `report.csv` and `report.json`.

## Web App

Double-click `start_webapp.bat`, or run it from Command Prompt (`cmd.exe`):

```bat
cd /d "C:\Users\hp\Desktop\Nouveau dossier\cv-parser"
start_webapp.bat
```

The script changes to its own folder and starts the FastAPI app with Uvicorn (auto-reload enabled) at [http://127.0.0.1:8000](http://127.0.0.1:8000). Open that address in a browser and press `Ctrl+C` in the terminal to stop the server.

To use a different port, set `PORT` before starting (default is `8000`):

```bat
set PORT=8080
start_webapp.bat
```

Uploaded CVs in `cvs/` and generated `report.csv` / `report.json` reports remain git-ignored (see [Git hygiene](#git-hygiene)).

## Run

Run from the project directory in PowerShell:

```powershell
cd "C:\Users\hp\Desktop\Nouveau dossier\cv-parser"
.\.venv\Scripts\python.exe .\parse_cvs.py --cvs-dir "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\cvs" --criteria "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\criteria.json" --out-dir "C:\Users\hp\Desktop\Nouveau dossier\cv-parser"
```

The same command from any working directory:

```powershell
& "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\.venv\Scripts\python.exe" "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\parse_cvs.py" --cvs-dir "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\cvs" --criteria "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\criteria.json" --out-dir "C:\Users\hp\Desktop\Nouveau dossier\cv-parser"
```

From Command Prompt (`cmd.exe`):

```bat
cd /d "C:\Users\hp\Desktop\Nouveau dossier\cv-parser"
.venv\Scripts\python.exe parse_cvs.py --cvs-dir "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\cvs" --criteria "C:\Users\hp\Desktop\Nouveau dossier\cv-parser\criteria.json" --out-dir "C:\Users\hp\Desktop\Nouveau dossier\cv-parser"
```

### CLI flags

| Flag | Default | Purpose |
| --- | --- | --- |
| `--cvs-dir` | `C:\Users\hp\Desktop\Nouveau dossier\cv-parser\cvs` (`./cvs` relative to the project) | Folder scanned recursively for `.pdf`, `.docx`, `.txt`, and `.md` files. |
| `--criteria` | `C:\Users\hp\Desktop\Nouveau dossier\cv-parser\criteria.json` | Criteria JSON file. |
| `--out-dir` | `C:\Users\hp\Desktop\Nouveau dossier\cv-parser` (project root) | Output folder for `report.csv` and `report.json`; created if missing. |

Defaults can be used by omitting the flags:

```powershell
.\.venv\Scripts\python.exe .\parse_cvs.py
```

Add `-B` immediately after `python.exe` (for example, `.\.venv\Scripts\python.exe -B .\parse_cvs.py ...`) if you want to avoid creating `__pycache__` directories while running.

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

Keep candidate CVs and generated reports out of git. The included `.gitignore` already ignores:

```text
cvs/
report.csv
report.json
__pycache__/
.venv/
```

Do not commit personal CV files or generated reports unless there is a deliberate reason to do so.
