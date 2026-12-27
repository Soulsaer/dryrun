from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import Settings

PERSONAS = {
    "Baseline": ("Answer from general knowledge without a lesson.", 0),
    "Careful": ("Read all the passages carefully and check details.", 3),
    "Skimmer": ("Skim just the first result and look for an obvious match.", 1),
    "Beginner": ("Use simple explicit statements. Avoid unfamiliar terminology and inference.", 2),
}


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    s = Settings()
    with psycopg.connect(
        host=s.postgres_host,
        port=s.postgres_port,
        user="dryrun",
        dbname="dryrun",
        password=s.postgres_password.get_secret_value(),
        connect_timeout=3,
        row_factory=dict_row,
    ) as db:
        yield db


def init() -> None:
    with connect() as db:
        db.execute(Path(__file__).with_name("schema.sql").read_text())
        for name, (instructions, depth) in PERSONAS.items():
            db.execute(
                "INSERT INTO persona VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
                (name, instructions, depth),
            )


def query(sql: str, *params: Any) -> list[dict]:
    with connect() as db:
        cursor = db.execute(sql, params)
        return cursor.fetchall() if cursor.description else []


def get(sql: str, *params: Any) -> dict:
    rows = query(sql, *params)
    if not rows:
        raise LookupError("No such record.")
    return rows[0]


def quiz(qid: str) -> dict:
    data = get(
        "SELECT q.*,l.title FROM quiz q JOIN lesson_version v ON v.id=q.version_id JOIN lesson l ON l.id=v.lesson_id WHERE q.id=%s",
        qid,
    )
    data["questions"] = query(
        "SELECT position,prompt,key FROM question WHERE quiz_id=%s ORDER BY position", qid
    )
    return data


def save_answer(run: str, position: int, persona: str, attempt: int, result: dict) -> None:
    query(
        "INSERT INTO answer VALUES (%s,%s,%s,%s,%s)", run, position, persona, attempt, Jsonb(result)
    )
