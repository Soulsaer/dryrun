from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 200_000


@dataclass(frozen=True)
class Page:
    source: str
    number: int
    text: str


def _pdf(data: bytes) -> list[str]:
    if not data.startswith(b"%PDF-"):
        raise ValueError("Expected a PDF header.")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("Password-protected PDFs are unsupported.")
        if len(reader.pages) > 100:
            raise ValueError("PDF exceeds 100 pages.")
        pages = []
        size = 0
        for page in reader.pages:
            content = page.extract_text()
            size += len(content)
            if size > MAX_CHARS:
                raise ValueError("Too much extracted text.")
            pages.append(content)
        return pages
    except (PyPdfError, KeyError, IndexError, TypeError, RecursionError) as exc:
        raise ValueError("Cannot read this PDF. Export a new text-based PDF.") from exc


def extract(path: Path) -> list[Page]:
    suffix = path.suffix.lower()
    if suffix not in {".md", ".markdown", ".txt", ".pdf"}:
        raise ValueError("Choose Markdown, TXT or a text-based PDF.")
    with path.open("rb") as file:
        data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("File exceeds 5 MiB.")
    if suffix == ".pdf":
        texts = _pdf(data)
    else:
        if data.startswith(b"%PDF-"):
            raise ValueError("PDF content needs a .pdf extension.")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Save the lesson as UTF-8.") from exc
        if any(not c.isprintable() and not c.isspace() and ord(c) < 128 for c in text):
            raise ValueError("Binary data detected.")
        if len(text) > MAX_CHARS:
            raise ValueError("Too much lesson text.")
        texts = [text]
    pages = [Page(path.name, i, t) for i, t in enumerate(texts, 1) if t.strip()]
    if not pages:
        raise ValueError("No text found. Scanned PDFs require OCR and are unsupported.")
    return pages
