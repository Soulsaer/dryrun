import os
from dataclasses import asdict
from functools import lru_cache
from hashlib import sha256

from app.rag.chunking import chunks
from app.rag.embeddings import Embedder
from app.rag.extraction import Page


@lru_cache(maxsize=1)
def encoder() -> Embedder:
    return Embedder()


@lru_cache(maxsize=1)
def collection():
    import chromadb

    client = chromadb.PersistentClient(path=os.getenv("CHROMA_PATH", ".chroma"))
    return client.get_or_create_collection(
        name="lesson_" + os.environ["EMBEDDING_REVISION"][:12], embedding_function=None
    )


def index(version: str, pages: list[dict]) -> dict[str, dict]:
    items = []
    for page in pages:
        for item in chunks(Page(**page), encoder().fits):
            items.append(item)
            if len(items) > 500:
                raise ValueError("Lesson exceeds 500 passages.")
    if not items:
        raise ValueError("No readable paragraphs.")
    ids = [
        sha256(f"{version}:{i}:{item.page}:{item.text}".encode()).hexdigest()[:32]
        for i, item in enumerate(items)
    ]
    collection().upsert(
        ids=ids,
        embeddings=encoder().documents(items),
        metadatas=[{"version": version} for _ in ids],
    )
    return dict(zip(ids, map(asdict, items), strict=True))


def retrieve(version: str, question: str, items: dict[str, dict]) -> list[dict]:
    result = collection().query(
        query_embeddings=encoder().queries([question]),
        where={"version": version},
        n_results=min(3, len(items)),
        include=["distances"],
    )
    return [{"id": cid, **items[cid]} for cid in result["ids"][0]]
