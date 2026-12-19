"""Single entry point that serves the existing API, the apply flow and the admin panel."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles

from api import app as api_app
from apply_routes import app as apply_app

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

application = FastAPI(title="CV Parser")


def _add_routes(source: FastAPI) -> None:
    """Copy plain API routes from a sub-app, keeping their original paths."""
    for route in source.router.routes:
        if isinstance(route, APIRoute):
            application.router.routes.append(route)


_add_routes(api_app)
_add_routes(apply_app)

# Static files stay last so they never shadow the API routes above.
application.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
