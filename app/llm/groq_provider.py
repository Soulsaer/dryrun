from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict

import groq
import httpx

from app.llm.base import ChatError, Message, Usage
from app.llm.settings import ChatSettings


class GroqProvider:
    def __init__(self, client: groq.Groq, model: str):
        self.client = client
        self.model = model

    def stream(
        self, messages: list[Message], *, temperature: float, limit: int
    ) -> Iterator[str | Usage]:
        finished = False
        try:
            with self.client.chat.completions.create(
                model=self.model,
                messages=[asdict(message) for message in messages],
                temperature=temperature,
                max_completion_tokens=limit,
                stream=True,
            ) as events:
                for event in events:
                    usage = event.usage or (event.x_groq and event.x_groq.usage)
                    if usage:
                        yield Usage(usage.prompt_tokens, usage.completion_tokens)
                    if not event.choices:
                        continue
                    choice = event.choices[0]
                    if choice.delta.content:
                        yield choice.delta.content
                    if choice.finish_reason == "length":
                        raise ChatError("Output limit reached. Increase CHAT_MAX_TOKENS.")
                    finished |= choice.finish_reason == "stop"
        except groq.AuthenticationError:
            raise ChatError("Check GROQ_API_KEY in .env.") from None
        except groq.RateLimitError:
            raise ChatError("Groq rate limit reached. Wait before retrying.") from None
        except groq.APIStatusError as exc:
            raise ChatError(
                f"Groq HTTP {exc.status_code}. Check model and request limits."
            ) from None
        except (groq.GroqError, httpx.HTTPError, OSError, ValueError):
            raise ChatError("Groq request failed. Check connectivity and retry.") from None
        if not finished:
            raise ChatError("Stream ended before the response finished.")


@contextmanager
def live_provider(settings: ChatSettings) -> Iterator[GroqProvider]:
    with groq.Groq(
        api_key=settings.groq_api_key.get_secret_value().strip(),
        timeout=30.0,
        max_retries=1,
    ) as client:
        yield GroqProvider(client, settings.groq_model)
