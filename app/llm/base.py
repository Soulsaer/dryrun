from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Usage:
    prompt: int
    completion: int


class ChatError(Exception):
    """A safe error for the terminal."""


class Provider(Protocol):
    def stream(
        self, messages: list[Message], *, temperature: float, limit: int
    ) -> Iterator[str | Usage]: ...
