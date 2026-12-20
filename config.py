"""Central runtime configuration with environment variable and .env support."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE pairs from a .env file without overriding real env vars."""
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")


def env_text(name: str, default: str) -> str:
    """Return a non-empty environment variable value or the default."""
    value = os.getenv(name, "").strip()
    return value or default


def env_path(name: str, default: Path) -> Path:
    """Return an absolute path from env var `name`, falling back to `default`."""
    value = os.getenv(name, "").strip()
    if not value:
        return default
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = BASE_DIR / path
    return path.resolve()


def allowed_origins() -> list[str]:
    """Return allowed CORS origins; default is any origin ('*')."""
    raw = os.getenv("ALLOWED_ORIGINS", "*")
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["*"]


def add_cors(app: object) -> None:
    """Attach CORS middleware so external web portals can call the API."""
    from fastapi.middleware.cors import CORSMiddleware

    app.add_middleware(  # type: ignore[attr-defined]
        CORSMiddleware,
        allow_origins=allowed_origins(),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )


PROJECT_DIR = env_path("PROJECT_DIR", BASE_DIR)
STATIC_DIR = env_path("STATIC_DIR", BASE_DIR / "static")
CRITERIA_PATH = env_path("CRITERIA_PATH", PROJECT_DIR / "criteria.json")
CVS_DIR = env_path("CVS_DIR", PROJECT_DIR / "cvs")
REPORT_DIR = env_path("REPORT_DIR", PROJECT_DIR)
DATA_DIR = env_path("DATA_DIR", PROJECT_DIR / "data")
DB_PATH = env_path("DB_PATH", DATA_DIR / "applications.db")
