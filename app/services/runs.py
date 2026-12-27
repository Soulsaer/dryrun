import os
import re
from statistics import mean, pstdev
from threading import Lock
from uuid import uuid4

from psycopg.types.json import Jsonb

from app.agents.exam import Grade, evidence, grader, student
from app.db import store
from app.llm.base import ChatError
from app.llm.exam import Examiner, examiner
from app.llm.settings import ChatSettings
from app.rag.index import retrieve

worker = Lock()


def start(qid: str, mode: str, repeats: int) -> str:
    quiz = store.quiz(qid)
    if mode not in ("groq", "local") or repeats not in (2, 3):
        raise ValueError("Choose local or Groq and two or three attempts.")
    settings = ChatSettings()
    if mode == "groq" and not (settings.groq_model and settings.groq_api_key.get_secret_value()):
        raise ValueError("Set GROQ_API_KEY and GROQ_MODEL or select local.")
    run = str(uuid4())
    config = {
        "mode": mode,
        "model": settings.groq_model if mode == "groq" else os.environ["STUDENT_MODEL"],
        "repeats": repeats,
        "personas": store.PERSONAS,
        "prompt_version": 2,
        "embedding": os.environ["EMBEDDING_REVISION"],
    }
    total = len(quiz["questions"]) * len(store.PERSONAS) * repeats
    store.query(
        "INSERT INTO test_run(id,quiz_id,config,total) VALUES(%s,%s,%s,%s)",
        run,
        qid,
        Jsonb(config),
        total,
    )
    return run


def contains_reference(answer: str, key: str) -> bool:
    def normalize(text: str) -> str:
        names = [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
        ]
        numbers = {word: str(i) for i, word in enumerate(names)}
        return " ".join(numbers.get(w, w) for w in re.findall(r"\w+", text.casefold()))

    reference = normalize(key)
    return bool(reference) and f" {reference} " in f" {normalize(answer)} "


def attempt(ai: Examiner, q: dict, persona: str, passages: list[dict]) -> dict:
    behavior, depth = store.PERSONAS[persona]
    context = passages[:depth]
    if depth and not context:
        raise ValueError("No passages available. Rebuild the lesson index.")
    options = "ABC"[: len(context)] + "X" if depth else ""
    choice = ai.call("student", student(q["prompt"], behavior, context), options)
    result = evidence(choice, context)
    result["retrieved"] = [p["id"] for p in context]
    verdict = ai.call("grader", grader(q["prompt"], q["key"], result["answer"]), "YN")
    result["grader_accepted"] = verdict == "Y"
    result["reference_found"] = contains_reference(result["answer"], q["key"])
    grade = Grade(
        correct=verdict == "Y" and result["verified"] is not False and result["reference_found"]
    )
    return {**result, **grade.model_dump()}


def summary(rows: list[dict]) -> dict:
    results = [int(row["result"]["correct"]) for row in rows]
    return {
        "correct": sum(results),
        "total": len(rows),
        "score": round(mean(results) * 100, 1),
        "sd": round(pstdev(results) * 100, 1),
    }


def diagnose(rows: list[dict]) -> dict:
    scores = {name: summary([r for r in rows if r["persona"] == name]) for name in store.PERSONAS}
    baseline = scores["Baseline"]["correct"] > 0
    students = [r for r in rows if r["persona"] != "Baseline"]
    overall = summary(students)
    note = "No observed failures."
    if overall["score"] < 100:
        note = (
            "Check coverage and retrieval. At least one reader found no supporting passage."
            if any(not r["result"]["verified"] for r in students)
            else "Review the wording, reference and selected evidence. A reader or grader may have erred."
        )
    return {"scores": scores, "baseline": baseline, "overall": overall, "note": note}


def execute(run: str) -> None:
    error = None
    try:
        with worker:
            info = store.get("SELECT * FROM test_run WHERE id=%s", run)
            quiz = store.quiz(info["quiz_id"])
            version = str(quiz["version_id"])
            items = {
                r["id"]: r["body"]
                for r in store.query("SELECT * FROM chunk WHERE version_id=%s", version)
            }
            with examiner(run, info["config"]["mode"]) as ai:
                for q in quiz["questions"]:
                    passages = retrieve(version, q["prompt"], items)
                    rows = []
                    for persona in store.PERSONAS:
                        for number in range(1, info["config"]["repeats"] + 1):
                            result = attempt(ai, q, persona, passages)
                            store.save_answer(run, q["position"], persona, number, result)
                            rows.append({"persona": persona, "result": result})
                    store.query(
                        "INSERT INTO finding VALUES(%s,%s,%s)",
                        run,
                        q["position"],
                        Jsonb(diagnose(rows)),
                    )
    except ChatError as exc:
        error = str(exc)
    except Exception as exc:  # noqa: BLE001 - mark a failed background job without logging payloads
        error = f"Run interrupted ({type(exc).__name__}). Check model availability, storage and connectivity."
    store.query(
        "UPDATE test_run SET status=%s,error=%s,finished=now() WHERE id=%s",
        "failed" if error else "complete",
        error,
        run,
    )


def progress(run: str) -> dict:
    return store.get(
        "SELECT *, (SELECT count(*) FROM answer WHERE run_id=test_run.id) AS done FROM test_run WHERE id=%s",
        run,
    )


def report(run: str) -> dict:
    info = progress(run)
    quiz = store.quiz(info["quiz_id"])
    rows = store.query(
        "SELECT * FROM answer WHERE run_id=%s ORDER BY position,persona,attempt", run
    )
    findings = {
        r["position"]: r["body"] for r in store.query("SELECT * FROM finding WHERE run_id=%s", run)
    }
    for q in quiz["questions"]:
        q["finding"] = findings.get(q["position"])
        q["answers"] = [r for r in rows if r["position"] == q["position"]]
    usage = store.get(
        "SELECT count(*) calls, sum(latency_ms) ms, CASE WHEN count(input_tokens)=count(*) THEN sum(input_tokens+output_tokens) END tokens, CASE WHEN count(cost_usd)=count(*) THEN sum(cost_usd) END cost FROM llm_call WHERE run_id=%s",
        run,
    )
    totals = {
        p: summary([r for r in rows if r["persona"] == p])
        for p in store.PERSONAS
        if any(r["persona"] == p for r in rows)
    }
    return {"run": info, "quiz": quiz, "usage": usage, "totals": totals}
