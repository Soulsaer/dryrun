import os

from app.rag.chunking import Chunk


class Embedder:
    def __init__(self) -> None:
        import torch
        from sentence_transformers import SentenceTransformer

        torch.set_num_threads(6)
        self.model = SentenceTransformer(
            os.environ["EMBEDDING_MODEL"], revision=os.environ["EMBEDDING_REVISION"], device="cpu"
        )

    def fits(self, text: str) -> bool:
        if len(text) > 2000:
            return False
        return len(self.model.tokenizer.encode(text)) <= self.model.max_seq_length

    def documents(self, items: list[Chunk], *, headings: bool = True) -> list[list[float]]:
        texts = [item.passage() if headings else item.text for item in items]
        return self.model.encode_document(
            texts, normalize_embeddings=True, show_progress_bar=False
        ).tolist()

    def queries(self, texts: list[str]) -> list[list[float]]:
        if any(not text.strip() or not self.fits(text) for text in texts):
            raise ValueError("Enter a nonempty query within the model token limit.")
        return self.model.encode_query(
            texts, normalize_embeddings=True, show_progress_bar=False
        ).tolist()
