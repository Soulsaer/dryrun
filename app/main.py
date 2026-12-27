from fastapi import FastAPI, Response, status

from app.config import Settings
from app.db.health import database_ready

settings = Settings()
app = FastAPI(title="DryRun")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "dryrun"}


@app.get("/health/ready", responses={503: {"description": "Database unavailable"}})
def readiness(response: Response) -> dict[str, str]:
    if not database_ready(settings):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "unavailable"}
    return {"status": "ready", "database": "ok"}
