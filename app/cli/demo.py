from collections.abc import Callable, Iterator
from decimal import Decimal

from app.llm.base import Message, Usage
from app.llm.chat import Chat


class Script:
    def __init__(self) -> None:
        self.events = iter(
            [
                ("I need a blue pass.", Usage(80, 6)),
                ("A blue pass opens the lab.", Usage(70, 8)),
                ("The lesson doesn't say when the lab closes.", Usage(95, 11)),
            ]
        )

    def stream(
        self, messages: list[Message], *, temperature: float, limit: int
    ) -> Iterator[str | Usage]:
        answer, usage = next(self.events)
        for word in answer.split():
            yield word + " "
        yield usage


def demo(turn: Callable[[Chat, str, tuple[Decimal, Decimal]], None]) -> None:
    print("OFFLINE simulation. All replies, tokens and prices are test fixtures. No API calls.")
    chat = Chat(Script(), window=1, temperature=0, limit=128)
    for question in ("A blue pass opens the lab. What do you need?", "When does it close?"):
        print(f"Teacher> {question}")
        if chat.history:
            print("[The next turn includes a summary call.]")
        turn(chat, question, (Decimal(1), Decimal(2)))
