from pathlib import Path

import psycopg
from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app.api.workflow import router, templates
from app.config import Settings
from app.db.health import database_ready

settings = Settings()
app = FastAPI(title="DryRun")
app.include_router(router)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "ui" / "static"))


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if (
        request.method not in ("GET", "HEAD")
        and origin
        and origin != str(request.base_url).rstrip("/")
    ):
        return JSONResponse({"detail": "Cross-origin submission blocked."}, 403)
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > 6 * 1024 * 1024:
        return JSONResponse({"detail": "Request exceeds 6 MiB."}, 413)
    return await call_next(request)


@app.exception_handler(ValidationError)
@app.exception_handler(RequestValidationError)
@app.exception_handler(ValueError)
@app.exception_handler(LookupError)
@app.exception_handler(psycopg.Error)
async def problem(request: Request, exc: Exception):
    code = 422
    message = "Check the submitted fields and quiz format. Each question needs a prompt and key."
    if isinstance(exc, psycopg.Error):
        code, message = 503, "Storage unavailable. Check PostgreSQL."
    elif isinstance(exc, LookupError):
        code, message = 404, "Record not found."
    elif type(exc) is ValueError:
        message = str(exc)
    if request.url.path.startswith("/api"):
        return JSONResponse({"detail": message}, code)
    return templates.TemplateResponse(
        request, "index.html", {"screen": "error", "message": message}, status_code=code
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "dryrun"}


@app.get("/health/ready", responses={503: {"description": "Database unavailable"}})
def readiness(response: Response) -> dict[str, str]:
    if not database_ready(settings):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "unavailable"}
    return {"status": "ready", "database": "ok"}
