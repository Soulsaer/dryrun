import argparse
import json
from pathlib import Path

from app.cli.search import SAMPLES, lessons
from app.rag.embeddings import Embedder
from app.rag.retrieval import duplicates, rank, scores_for

ROOT = Path(__file__).parent


def measure() -> list[dict]:
    encoder = Embedder()
    items = lessons(sorted(SAMPLES.glob("*.*")), encoder)
    rows = json.loads((ROOT / "queries.json").read_text(encoding="utf8"))
    documents = encoder.documents(items)
    queries = encoder.queries([row[0] for row in rows])
    results = []
    for (text, source, prefix), query in zip(rows, queries, strict=True):
        (correct,) = [
            i
            for i, item in enumerate(items)
            if item.source == source and item.text.startswith(prefix)
        ]
        scores = scores_for(query, documents)
        results.append(
            {"query": text, "expected": correct, "scores": [round(s, 7) for s in scores]}
        )
    for i, j, kind, score in duplicates(items, encoder.documents(items, headings=False)):
        print(f"{kind} {score:.3f}: {items[i].text} / {items[j].text}")
    return results


def hits(results: list[dict], k: int) -> int:
    return sum(row["expected"] in rank(row["scores"], k) for row in results)


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    path = ROOT / "search_scores.json"
    results = json.loads(path.read_text(encoding="utf8")) if args.replay else measure()
    if args.record:
        path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    for k in (1, 3, 5):
        print(f"Recall@{k}: {hits(results, k)}/{len(results)}")
    for row in results:
        order = rank(row["scores"], len(row["scores"]))
        print(f"Rank {order.index(row['expected']) + 1}: {row['query']}")


if __name__ == "__main__":
    main()
