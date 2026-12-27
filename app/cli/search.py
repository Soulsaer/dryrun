import argparse
from pathlib import Path

from app.rag.chunking import Chunk, chunks
from app.rag.embeddings import Embedder
from app.rag.extraction import extract
from app.rag.retrieval import duplicates, rank, scores_for

SAMPLES = Path(__file__).resolve().parents[2] / "examples" / "lessons"


def lessons(paths: list[Path], encoder: Embedder) -> list[Chunk]:
    result = []
    for path in paths:
        for page in extract(path):
            for item in chunks(page, encoder.fits):
                result.append(item)
                if len(result) > 500:
                    raise ValueError("Select fewer lessons (500 chunks maximum).")
    if not result:
        raise ValueError("No lesson paragraphs found.")
    return result


def location(item: Chunk) -> str:
    return f"{item.source} p.{item.page} {item.heading}".strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Search local lessons without a Groq key.")
    parser.add_argument("query")
    parser.add_argument("files", nargs="*", type=Path, help="Defaults to the three sample lessons")
    parser.add_argument("--top", type=int, default=3)
    parser.add_argument("--duplicates", action="store_true")
    parser.add_argument("--threshold", type=float, default=0.85)
    args = parser.parse_args()
    try:
        encoder = Embedder()
        items = lessons(args.files or sorted(SAMPLES.glob("*.*")), encoder)
        query = encoder.queries([args.query])[0]
        scores = scores_for(query, encoder.documents(items))
        for i in rank(scores, args.top):
            print(f"\n{scores[i]:.3f}  {location(items[i])}\n{items[i].text}")
        if args.duplicates:
            print("\nDuplicate review")
            vectors = encoder.documents(items, headings=False)
            for i, j, kind, score in duplicates(items, vectors, args.threshold):
                print(f"{kind} ({score:.3f})")
                for index in (i, j):
                    print(f"  {location(items[index])} | {items[index].text}")
    except (KeyError, ImportError):
        parser.error("Use uv run --extra search --env-file models.env python -m app.cli.search ...")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
