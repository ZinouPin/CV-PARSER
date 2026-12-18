# main.py
from fastapi import FastAPI

from apply_routes import app as apply_app
from api import app as api_app

application = FastAPI()

# Mount the original API under /api/v1 so that /api/criteria etc. are
# accessible at /api/v1/criteria, /api/v1/health, while still keeping the
# original routes available at their plain paths if needed.
application.mount("/api/v1", api_app)

# Mount the apply / admin app at the root so that the frontend can fetch
# /apply, /admin, and /api/apply (the latter because apply_routes defines
# its paths without a leading prefix, and the mount at “/” keeps them at
# the same level).
application.mount("/", apply_app)
