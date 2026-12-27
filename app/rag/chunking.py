import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from app.rag.extraction import Page


@dataclass(frozen=True)
class Chunk:
    source: str
    page: int
    heading: str
    text: str

    def passage(self) -> str:
        return f"{self.heading}\n{self.text}".strip()


def split(text: str, fits: Callable[[str], bool]) -> Iterator[str]:
    """Prefer natural breaks. Always preserve a contiguous source span."""
    if fits(text):
        yield text
        return
    if len(text) == 1:
        raise ValueError("Heading or character exceeds the embedding limit.")
    mid = len(text) // 2
    for separator in ("\n", ". ", " "):
        cut = text.rfind(separator, mid // 2, mid + mid // 2)
        if cut >= 0 and 0 < cut + len(separator) < len(text):
            mid = cut + len(separator)
            break
    for part in (text[:mid], text[mid:]):
        if part.strip():
            yield from split(part.strip(), fits)


def chunks(page: Page, fits: Callable[[str], bool]) -> Iterator[Chunk]:
    heading = ""
    for block in re.split(r"\n[ \t\r]*\n|(?m:^(?=#{1,6}\s))", page.text):
        block = block.strip()
        if not block:
            continue
        title = re.match(r"^#{1,6}[ \t]+([^\n]+)", block)
        if title:
            heading = title[1].strip()
            if not fits(heading):
                raise ValueError("Shorten the lesson heading.")
            block = block[title.end() :].strip()
        if block:

            def within_limit(body: str, title_text: str = heading) -> bool:
                return fits(f"{title_text}\n{body}".strip())

            for body in split(block, within_limit):
                yield Chunk(page.source, page.number, heading, body)
