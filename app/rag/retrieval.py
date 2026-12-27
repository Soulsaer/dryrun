from collections.abc import Iterator
from math import sumprod

from app.rag.chunking import Chunk


def rank(scores: list[float], k: int) -> list[int]:
    if k < 1:
        raise ValueError("Choose a positive result count.")
    return sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:k]


def scores_for(query: list[float], vectors: list[list[float]]) -> list[float]:
    # Unit-length vectors make the dot product equal cosine similarity.
    return [sumprod(query, vector) for vector in vectors]


def duplicates(
    items: list[Chunk], vectors: list[list[float]], threshold: float = 0.85
) -> Iterator[tuple[int, int, str, float]]:
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between zero and one.")
    normalized = [" ".join(item.text.casefold().split()) for item in items]
    for i, left in enumerate(vectors):
        for j in range(i + 1, len(vectors)):
            if normalized[i] == normalized[j]:
                yield i, j, "exact", 1.0
            else:
                score = sumprod(left, vectors[j])
                if score >= threshold:
                    yield i, j, "possible", score
