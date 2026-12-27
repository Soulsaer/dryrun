import asyncio
import json
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Form, Request, UploadFile
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from app.db import store
from app.rag.extraction import MAX_BYTES
from app.services import lessons, runs
from app.services.lessons import Quiz

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).parents[1] / "ui")


def view(request: Request, screen: str, **context):
    return templates.TemplateResponse(request, "index.html", {"screen": screen, **context})


@router.get("/")
def home(request: Request):
    return view(request, "home")


@router.post("/api/v1/lessons")
@router.post("/upload")
def upload(request: Request, file: UploadFile):
    uid = lessons.upload(file.filename or "", file.file.read(MAX_BYTES + 1))
    if request.url.path == "/upload":
        return RedirectResponse(f"/lessons/{uid}", 303)
    return {"id": uid}


@router.get("/api/v1/lessons/{uid}")
@router.get("/lessons/{uid}")
def lesson(request: Request, uid: UUID):
    data = store.get("SELECT * FROM lesson WHERE id=%s", uid)
    return data if request.url.path.startswith("/api") else view(request, "preview", lesson=data)


@router.post("/api/v1/lessons/{uid}/confirm")
@router.post("/lessons/{uid}/confirm")
def confirm(request: Request, uid: UUID):
    lessons.confirm(str(uid))
    if request.url.path.startswith("/api"):
        return {"confirmed": True}
    return RedirectResponse(f"/lessons/{uid}/editor", 303)


@router.get("/lessons/{uid}/editor")
def editor(request: Request, uid: UUID, generate: bool = False):
    data = store.get("SELECT * FROM lesson WHERE id=%s AND confirmed", uid)
    return view(
        request, "editor", lesson=data, questions=lessons.draft(str(uid)) if generate else []
    )


@router.post("/api/v1/lessons/{uid}/quizzes/generate")
def generate(uid: UUID):
    return {"questions": lessons.draft(str(uid))}


@router.post("/api/v1/lessons/{uid}/quizzes")
def create(uid: UUID, quiz: Quiz):
    return {"id": lessons.save_quiz(str(uid), quiz)}


@router.patch("/api/v1/quizzes/{qid}")
def edit(qid: UUID, quiz: Quiz):
    return {"id": lessons.save_quiz(str(store.quiz(str(qid))["version_id"]), quiz, str(qid))}


@router.get("/api/v1/quizzes/{qid}")
def read_quiz(qid: UUID):
    return store.quiz(str(qid))


@router.post("/lessons/{uid}/save")
def save(
    request: Request,
    uid: UUID,
    prompt: Annotated[list[str], Form()],
    key: Annotated[list[str], Form()],
    imported: str = Form(""),
    previous: str = Form(""),
):
    if imported.strip():
        data = Quiz.model_validate_json(imported)
        return view(
            request,
            "editor",
            lesson=store.get("SELECT * FROM lesson WHERE id=%s", uid),
            questions=data.questions,
            previous=previous,
        )
    pairs = [
        {"prompt": p, "key": k} for p, k in zip(prompt, key, strict=True) if p.strip() or k.strip()
    ]
    if previous and store.quiz(str(UUID(previous)))["version_id"] != uid:
        raise ValueError("Quiz belongs to another lesson.")
    qid = lessons.save_quiz(str(uid), Quiz.model_validate({"questions": pairs}), previous or None)
    return RedirectResponse(f"/quizzes/{qid}", 303)


@router.get("/quizzes/{qid}")
def review(request: Request, qid: UUID, change: bool = False):
    quiz = store.quiz(str(qid))
    if change:
        return view(
            request,
            "editor",
            lesson={"id": quiz["version_id"], "title": quiz["title"]},
            questions=quiz["questions"],
            previous=str(qid),
        )
    return view(request, "review", quiz=quiz)


@router.post("/api/v1/runs", status_code=202)
def start(tasks: BackgroundTasks, quiz_id: UUID, mode: str = "local", repeats: int = 2):
    run = runs.start(str(quiz_id), mode, repeats)
    tasks.add_task(runs.execute, run)
    return {"id": run}


@router.post("/quizzes/{qid}/start")
def launch(tasks: BackgroundTasks, qid: UUID, mode: str = Form(), repeats: int = Form()):
    run = start(tasks, qid, mode, repeats)["id"]
    return RedirectResponse(f"/runs/{run}", 303)


@router.get("/api/v1/runs/{run}")
def progress(run: UUID):
    return runs.progress(str(run))


@router.get("/api/v1/runs/{run}/events")
def events(run: UUID):
    progress(run)

    async def updates():
        while True:
            info = await run_in_threadpool(progress, run)
            yield (
                "data: "
                + json.dumps({k: info[k] for k in ("status", "done", "total", "error")})
                + "\n\n"
            )
            if info["status"] != "running":
                return
            await asyncio.sleep(1)

    return StreamingResponse(
        updates(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@router.get("/api/v1/runs/{run}/report")
def report(run: UUID):
    return runs.report(str(run))


@router.get("/runs/{run}")
def results(request: Request, run: UUID):
    info = progress(run)
    if info["status"] == "running":
        return view(request, "progress", run=info)
    return view(request, "report", **report(run))
