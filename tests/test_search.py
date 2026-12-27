import json
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.cli.search import SAMPLES
from app.evals.search import ROOT, hits
from app.rag.chunking import Chunk, chunks
from app.rag.extraction import MAX_BYTES, Page, extract
from app.rag.retrieval import duplicates, rank, scores_for


def test_pdf_page_number(tmp_path: Path) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=200)
    path = tmp_path / "lesson.pdf"
    writer.write(path)
    with pytest.raises(ValueError, match="No text"):
        extract(path)
    page = writer.add_blank_page(width=300, height=200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 25 100 Td (The pass is blue.) Tj ET")
    page.replace_contents(stream)
    writer.write(path)
    assert extract(path) == [Page("lesson.pdf", 2, "The pass is blue.")]


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("x.doc", b"lesson"),
        ("x.txt", b"\xff"),
        ("x.md", b"\x00"),
        ("x.txt", b" \n"),
        ("x.md", b"%PDF-1.7"),
        ("x.pdf", b"# lesson"),
        ("x.pdf", b"%PDF-1.4\ninvalid"),
    ],
)
def test_invalid_input(tmp_path: Path, name: str, data: bytes) -> None:
    path = tmp_path / name
    path.write_bytes(data)
    with pytest.raises(ValueError):
        extract(path)


def test_size_limit(tmp_path: Path) -> None:
    path = tmp_path / "large.txt"
    path.write_bytes(b"x" * (MAX_BYTES + 1))
    with pytest.raises(ValueError, match="5 MiB"):
        extract(path)


def test_markdown_split_preserves_source(tmp_path: Path) -> None:
    path = tmp_path / "example.MD"
    path.write_bytes(b"\xef\xbb\xbf# Lab\r\nOne two three four five six.\r\n## Time\r\nAt noon.")
    (page,) = extract(path)
    parts = list(chunks(page, lambda s: len(s) <= 16))
    assert parts[-1].heading == "Time" and parts[0].heading == "Lab"
    assert all(p.text in page.text and len(p.passage()) <= 16 for p in parts)
    assert " ".join(p.text for p in parts) == "One two three four five six. At noon."


def test_retrieval_and_duplicate_candidates() -> None:
    items = [
        Chunk("a", 1, "", text) for text in ("Blue pass", "blue  PASS", "blue badge", "garden")
    ]
    vectors = [[1, 0], [1, 0], [0.96, 0.28], [0, 1]]
    assert rank(scores_for([0, 1], vectors), 2) == [3, 2]
    assert list(duplicates(items, vectors)) == [
        (0, 1, "exact", 1.0),
        (0, 2, "possible", 0.96),
        (1, 2, "possible", 0.96),
    ]
    with pytest.raises(ValueError):
        rank([1], 0)


def test_replay_recall() -> None:
    rows = json.loads((ROOT / "search_scores.json").read_text(encoding="utf8"))
    queries = json.loads((ROOT / "queries.json").read_text(encoding="utf8"))
    items = [
        part
        for path in sorted(SAMPLES.glob("*.*"))
        for page in extract(path)
        for part in chunks(page, lambda text: True)
    ]
    assert len(rows) == 10
    for row, (question, source, prefix) in zip(rows, queries, strict=True):
        assert row["query"] == question and len(row["scores"]) == len(items)
        target = items[row["expected"]]
        assert target.source == source and target.text.startswith(prefix)
    assert hits(rows, 1) >= 8
    assert hits(rows, 5) / len(rows) >= 0.85
