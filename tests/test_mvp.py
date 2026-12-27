import json
import os

import pytest
from fastapi.testclient import TestClient

from app.agents.exam import evidence, student, verify
from app.evals.mvp import ROOT, metrics, replay
from app.llm.base import Usage
from app.main import app
from app.services.runs import contains_reference, summary

client = TestClient(app)


def test_recorded_mvp():
    cases = json.loads((ROOT / "lessons.json").read_text())
    rows = json.loads((ROOT / "mvp_results.json").read_text())
    counts = metrics(cases, rows)
    assert counts["detected"] >= 4
    assert counts["false_positives"] == 0
    assert replay(rows)["agreement"] >= 76
    for case, row in zip(cases, rows, strict=True):
        for attempt in row["attempts"]:
            if attempt["persona"] == "Baseline":
                assert not attempt["retrieved"]
            elif attempt["verified"]:
                assert attempt["quote"] in case["lesson"]
                assert attempt["chunk_id"] in attempt["retrieved"]


def test_reference_guard():
    assert not contains_reference("10", "six books")
    assert not contains_reference("three", "six books")
    assert not contains_reference("16 books", "six books")
    assert contains_reference("Limit: 6 books.", "six books")


def test_citation_must_match_supplied_chunk():
    passages = [{"id": "one", "page": 1, "text": "Only green cards."}]
    assert verify("one", "green cards", passages)
    assert not verify("two", "green cards", passages)
    assert not verify("one", "green pass", passages)
    assert not verify("one", " ", passages)
    assert evidence("X", passages)["verified"] is False
    assert evidence("A", passages)["chunk_id"] == "one"
    assert "choices" not in student("Where?", "Answer", [])[1].content


def test_variation():
    assert summary([{"result": {"correct": x}} for x in (True, False)]) == {
        "correct": 1,
        "total": 2,
        "score": 50.0,
        "sd": 50.0,
    }


def test_upload_guard():
    assert client.post("/upload", files={"file": ("x.exe", b"x")}).status_code == 422
    assert client.post("/upload", headers={"origin": "https://example.org"}).status_code == 403
    assert "Preview lesson" in client.get("/").text


@pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Requires PostgreSQL")
def test_full_flow(monkeypatch: pytest.MonkeyPatch):
    from app.llm import exam
    from app.services import lessons, runs

    monkeypatch.setenv("STUDENT_MODEL", "fixture")
    monkeypatch.setenv("EMBEDDING_REVISION", "fixture")
    passage = {
        "id": "one",
        "source": "lab.txt",
        "text": "The pass is blue.",
        "heading": "",
        "page": 1,
    }
    monkeypatch.setattr(lessons, "index", lambda uid, pages: {"test" + uid: passage})
    monkeypatch.setattr(runs, "retrieve", lambda version, question, items: [passage])
    calls = []

    def fake(messages, options):
        calls.append((messages, options))
        if options != "YN":
            assert "secret-key" not in str(messages)
        if not options:
            assert "blue" not in str(messages)
        return {"YN": "Y", "AX": "A", "": "secret-key"}[options], Usage(5, 1)

    monkeypatch.setattr(exam, "local", fake)
    response = client.post(
        "/upload", files={"file": ("lab.txt", b"The pass is blue. <script>bad</script>")}
    )
    assert "&lt;script&gt;" in response.text
    path = response.url.path
    assert "Build your quiz" in client.post(path + "/confirm").text
    assert "Fill in the blank" in client.get(path + "/editor?generate=true").text
    imported = client.post(
        path + "/save",
        data={
            "prompt": "",
            "key": "",
            "imported": '{"questions":[{"prompt":"Which colour?","key":"blue"}]}',
        },
    )
    assert "Which colour?" in imported.text
    review = client.post(
        path + "/save", data={"prompt": ["Which colour?", ""], "key": ["blue", ""]}
    )
    assert "Ready for a test" in review.text
    qid = review.url.path.split("/")[-1]
    edit = client.patch(
        "/api/v1/quizzes/" + qid,
        json={"questions": [{"prompt": "Which colour?", "key": "secret-key"}]},
    )
    assert edit.json()["id"] != qid
    assert client.get("/api/v1/quizzes/" + qid).json()["questions"][0]["key"] == "blue"
    result = client.post(
        "/quizzes/" + edit.json()["id"] + "/start", data={"mode": "local", "repeats": 2}
    )
    assert "Baseline flag" in result.text
    api = "/api/v1" + result.url.path
    report = client.get(api + "/report").json()
    assert len(calls) == report["usage"]["calls"] == 16
    assert report["totals"]["Baseline"]["correct"] == 2
    assert report["totals"]["Careful"]["correct"] == 0
    assert '"done": 8' in client.get(api + "/events").text
