"""Manual loopback evaluation. The default command replays saved observations."""

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).parent
URL = "http://127.0.0.1:8000/api/v1"


def collect(case: dict) -> dict:
    with httpx.Client(base_url=URL, timeout=240) as client:

        def post(path: str, **kwargs) -> dict:
            return client.post(path, **kwargs).raise_for_status().json()

        uid = post("/lessons", files={"file": (case["name"] + ".txt", case["lesson"].encode())})[
            "id"
        ]
        post(f"/lessons/{uid}/confirm")
        quiz = post(
            f"/lessons/{uid}/quizzes",
            json={"questions": [{"prompt": case["prompt"], "key": case["key"]}]},
        )
        rid = post("/runs", params={"quiz_id": quiz["id"], "mode": "local", "repeats": 2})["id"]
        for _ in range(300):
            state = client.get(f"/runs/{rid}").raise_for_status().json()
            if state["status"] != "running":
                break
            time.sleep(1)
        if state["status"] != "complete":
            raise RuntimeError(state["error"] or "Timed out")
        report = client.get(f"/runs/{rid}/report").raise_for_status().json()
        q = report["quiz"]["questions"][0]
        return {
            "name": case["name"],
            "model": state["config"]["model"],
            "usage": report["usage"],
            "started": state["started"],
            "finished": state["finished"],
            "attempts": [{"persona": a["persona"], **a["result"]} for a in q["answers"]],
        }


def metrics(cases: list[dict], rows: list[dict]) -> dict:
    counts = {"planted": 0, "detected": 0, "controls": 0, "false_positives": 0}
    for case, row in zip(cases, rows, strict=True):
        if row["name"] != case["name"]:
            raise ValueError("Mismatched recordings")
        flag = any(not a["correct"] for a in row["attempts"] if a["persona"] != "Baseline")
        clean = case["problem"] == "clean"
        counts["controls" if clean else "planted"] += 1
        counts["false_positives" if clean else "detected"] += int(flag)
    return counts


def replay(rows: list[dict]) -> dict:
    # Authored rubric for these specific recordings. Re-label after fresh inference.
    # An ambiguous or self-contradictory extract does not establish a unique answer.
    labels = {
        "tram": "00000000",
        "repair": "00000000",
        "poster": "00000000",
        "parcel": "00000000",
        "coffee": "00000000",
        "route": "00000000",
        "boxes": "00000000",
        "tent": "00000000",
        "oven": "00000000",
        "kiosk": "00000000",
        "badge": "00111111",
        "bus": "00111111",
        "paint": "00111111",
        "key": "00111111",
    }
    agreement = raw = total = 0
    seconds = 0.0
    for row in rows:
        seconds += (
            datetime.fromisoformat(row["finished"]) - datetime.fromisoformat(row["started"])
        ).total_seconds()
        for a, expected in zip(row["attempts"], labels[row["name"]], strict=True):
            total += 1
            agreement += a["correct"] == (expected == "1")
            raw += a["grader_accepted"] == (expected == "1")
    return {
        "agreement": agreement,
        "raw_agreement": raw,
        "attempts": total,
        "mean_seconds": round(seconds / len(rows), 2),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    cases = json.loads((ROOT / "lessons.json").read_text())
    path = ROOT / "mvp_results.json"
    if args.live:
        rows = []
        for case in cases:
            rows.append(collect(case))
            print(case["name"], rows[-1]["usage"], flush=True)
        Path("mvp_live.json").write_text(json.dumps(rows, indent=2) + "\n")
    else:
        rows = json.loads(path.read_text())
        print(replay(rows))
    print(metrics(cases, rows))
