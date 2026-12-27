import json
from collections.abc import Iterator
from decimal import Decimal

import groq
import httpx
import pytest

from app.llm.base import ChatError, Message, Usage
from app.llm.chat import Chat, Meter
from app.llm.groq_provider import GroqProvider
from app.llm.settings import ChatSettings


class Recorder:
    def __init__(self) -> None:
        self.calls: list[list[Message]] = []
        self.fail = False

    def stream(
        self, messages: list[Message], *, temperature: float, limit: int
    ) -> Iterator[str | Usage]:
        self.calls.append(messages)
        yield "partial"
        if self.fail:
            raise ChatError("disconnected")
        yield " response"
        yield Usage(10, 5)


def test_sliding_window_and_cost() -> None:
    provider = Recorder()
    chat = Chat(provider, 2, 0.2, 128)
    output = []
    for text in ("first", "second", "third"):
        chat.ask(text, output.append)
    assert output == ["partial", " response"] * 3
    assert [m.role for m in provider.calls[1]] == ["system", "user", "assistant", "user"]
    assert "first" in provider.calls[2][-1].content
    assert "first" not in str(provider.calls[3])
    assert "partial response" in provider.calls[3][1].content
    assert [m.content for m in chat.history[::2]] == ["second", "third"]
    assert chat.turn == Meter(20, 10)
    assert chat.total == Meter(40, 20)
    assert "$0.00008000" in chat.total.display((Decimal(1), Decimal(2)))


def test_incomplete_summary_preserves_memory() -> None:
    provider = Recorder()
    chat = Chat(provider, 1, 0, 100)
    chat.ask("original", print)
    provider.fail = True
    with pytest.raises(ChatError):
        chat.ask("another", print)
    assert chat.history[0].content == "original"
    assert chat.summary == ""
    assert chat.total.missing == 1
    assert "unknown" in chat.total.display((Decimal(1), Decimal(2)))


def test_model_change_disables_estimate() -> None:
    settings = ChatSettings(
        groq_model="new", price_model="old", input_usd_per_million=1, output_usd_per_million=2
    )
    assert settings.rates is None
    assert "unknown" in Meter(10, 5).display(settings.rates)


@pytest.mark.parametrize("legacy", [True, False])
def test_sdk_stream_without_network(legacy: bool) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] and body["model"] == "test"
        assert body["temperature"] == 0.2 and body["max_completion_tokens"] == 128
        assert body["messages"][-1] == {"role": "user", "content": "hello"}
        usage = {"prompt_tokens": 12, "completion_tokens": 1, "total_tokens": 13}
        events = [
            {"choices": [{"index": 0, "delta": {"content": "Hi"}}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            {"choices": [], **({"x_groq": {"usage": usage}} if legacy else {"usage": usage})},
        ]
        data = "".join(f"data: {json.dumps(e)}\n\n" for e in events)
        return httpx.Response(
            200, text=data + "data: [DONE]\n\n", headers={"Content-Type": "text/event-stream"}
        )

    with groq.Groq(
        api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(respond))
    ) as client:
        chat = Chat(GroqProvider(client, "test"), 2, 0.2, 128)
        chat.ask("hello", print)
    assert chat.total == Meter(12, 1)
    assert chat.history[-1] == Message("assistant", "Hi")


def test_sdk_error_hides_details() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(401, text="private error"))
    with groq.Groq(api_key="test", http_client=httpx.Client(transport=transport)) as client:
        chat = Chat(GroqProvider(client, "test"), 2, 0.2, 128)
        with pytest.raises(ChatError, match="GROQ_API_KEY") as error:
            chat.ask("test", print)
    assert "private" not in str(error.value)
    assert not chat.history
