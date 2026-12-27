import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from app.agents.classifier import LABELS, Failure

ROOT = Path(__file__).parent


def cases() -> list[dict[str, str]]:
    return json.loads((ROOT / "failures.json").read_text(encoding="utf-8"))


def evaluate(
    rows: list[dict[str, str]], predictions: dict[str, str]
) -> tuple[int, list[list[int]]]:
    matrix = [[0] * len(LABELS) for _ in LABELS]
    for row in rows:
        matrix[LABELS.index(row["label"])][LABELS.index(predictions[row["id"]])] += 1
    return sum(row[i] for i, row in enumerate(matrix)), matrix


def report(rows: list[dict[str, str]], predictions: dict[str, str]) -> None:
    correct, matrix = evaluate(rows, predictions)
    print(f"All: {correct}/{len(rows)} ({correct / len(rows):.1%})")
    for split in ("dev", "held-out"):
        subset = [r for r in rows if r["split"] == split]
        if not subset:
            continue
        print(f"{split}: {evaluate(subset, predictions)[0]}/{len(subset)}")
    print("Actual rows, predicted columns A/B/C/D")
    for letter, label, counts in zip("ABCD", LABELS, matrix, strict=True):
        print(letter, label.ljust(17), *counts)
    for row in rows:
        guess = predictions[row["id"]]
        if guess != row["label"]:
            print(f"{row['id']}: {row['label']} -> {guess}")


def run(method: str, rows: list[dict[str, str]]) -> dict[str, str]:
    import torch

    from app.llm.local_classifier import NLI, Prompt

    torch.set_num_threads(6)
    classifier = NLI() if method == "nli" else Prompt(examples=method == "fewshot")
    start = perf_counter()
    results = {}
    for row in rows:
        case = Failure(row["lesson"], row["question"], row["key"], row["answer"])
        results[row["id"]] = classifier(case)
    print(f"Inference: {perf_counter() - start:.2f}s")
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--method", choices=["nli", "prompt", "both", "fewshot"], default="both")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--replay", action="store_true", help="Score recorded predictions offline")
    mode.add_argument("--record", action="store_true", help="Replace local prediction files")
    args = parser.parse_args()
    rows = cases()
    if args.method == "fewshot":
        rows = [row for row in rows if row["split"] == "dev"]
    for method in ["nli", "prompt"] if args.method == "both" else [args.method]:
        print(method.upper(), flush=True)
        path = ROOT / f"{method}.json"
        if args.replay:
            results = json.loads(path.read_text(encoding="utf-8"))
        else:
            prefix = "NLI" if method == "nli" else "PROMPT"
            if not all(os.getenv(f"{prefix}_{key}") for key in ("MODEL", "REVISION")):
                parser.error("Load models.env with uv run --extra classify --env-file models.env")
            try:
                results = run(method, rows)
            except ImportError:
                parser.error("Install classifier dependencies with uv sync --extra classify")
            except OSError:
                parser.error("Model unavailable. Check models.env, disk space and network access.")
            if args.record:
                path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        report(rows, results)


if __name__ == "__main__":
    main()
