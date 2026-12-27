import re
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from app.db import store
from app.rag.extraction import MAX_BYTES, extract
from app.rag.index import index


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    prompt: str = Field(min_length=1, max_length=500)
    key: str = Field(min_length=1, max_length=500)


class Quiz(BaseModel):
    questions: list[Question] = Field(min_length=1, max_length=10)


def upload(name: str, data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise ValueError("Maximum file size is 5 MiB.")
    title = Path(name.replace("\\", "/")).name[:150]
    with TemporaryDirectory() as folder:
        path = Path(folder) / ("lesson" + Path(title).suffix.lower())
        path.write_bytes(data)
        pages = [{**asdict(page), "source": title} for page in extract(path)]
    store.init()
    uid = str(uuid4())
    store.query("INSERT INTO lesson(id,title,pages) VALUES(%s,%s,%s)", uid, title, Jsonb(pages))
    return uid


def confirm(uid: str) -> None:
    lesson = store.get("SELECT * FROM lesson WHERE id=%s", uid)
    if lesson["confirmed"]:
        return
    items = index(uid, lesson["pages"])
    with store.connect() as db:
        if not db.execute(
            "UPDATE lesson SET confirmed=true WHERE id=%s AND NOT confirmed RETURNING id", (uid,)
        ).fetchone():
            return
        db.execute(
            "INSERT INTO lesson_version VALUES(%s,%s,%s)", (uid, uid, Jsonb(lesson["pages"]))
        )
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunk VALUES(%s,%s,%s)",
                [(cid, uid, Jsonb(item)) for cid, item in items.items()],
            )


def draft(uid: str) -> list[dict]:
    rows = store.query("SELECT body FROM chunk WHERE version_id=%s ORDER BY id", uid)
    questions = []
    for row in rows:
        sentence = re.split(r"(?<=[.!?])\s+", row["body"]["text"])[0][:400]
        words = list(re.finditer(r"\b(?:\d+|[A-Za-z]{4,})\b", sentence))
        if len(words) >= 2:
            word = words[-1]
            questions.append(
                {
                    "prompt": "Fill in the blank: "
                    + sentence[: word.start()]
                    + "____"
                    + sentence[word.end() :],
                    "key": word[0],
                }
            )
        if len(questions) == 3:
            break
    return questions


def save_quiz(uid: str, quiz: Quiz, previous: str | None = None) -> str:
    qid = str(uuid4())
    store.get("SELECT id FROM lesson_version WHERE id=%s", uid)
    with store.connect() as db:
        db.execute("INSERT INTO quiz VALUES(%s,%s,%s)", (qid, uid, previous))
        for i, q in enumerate(quiz.questions, 1):
            db.execute("INSERT INTO question VALUES(%s,%s,%s,%s)", (qid, i, q.prompt, q.key))
    return qid
