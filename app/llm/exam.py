import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from functools import lru_cache
from time import perf_counter

from app.db import store
from app.llm.base import ChatError, Message, Provider, Usage
from app.llm.groq_provider import live_provider
from app.llm.settings import ChatSettings


@lru_cache(maxsize=1)
def local_model():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.set_num_threads(4)
    name = os.environ["STUDENT_MODEL"]
    revision = os.environ["STUDENT_REVISION"]
    tokenizer = AutoTokenizer.from_pretrained(name, revision=revision)
    model = AutoModelForCausalLM.from_pretrained(
        name, revision=revision, use_safetensors=True, dtype=torch.float32
    ).eval()
    return tokenizer, model


def local(messages: list[Message], options: str) -> tuple[str, Usage]:
    import torch

    tokenizer, model = local_model()
    inputs = tokenizer.apply_chat_template(
        [asdict(m) for m in messages],
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=True,
    )
    count = inputs.input_ids.shape[1]
    with torch.inference_mode():
        if options:
            ids = [tokenizer.encode(letter, add_special_tokens=False)[0] for letter in options]
            scores = model(**inputs, logits_to_keep=1, use_cache=False).logits[0, -1, ids]
            if options == "YN":
                index = int(scores.argmax())
            else:
                index = int(torch.multinomial((scores / 0.6).softmax(0), 1).item())
            return options[index], Usage(count, 1)
        output = model.generate(
            **inputs,
            max_new_tokens=24,
            do_sample=True,
            temperature=0.6,
            pad_token_id=tokenizer.eos_token_id,
        )
        tokens = output[0, count:]
        return tokenizer.decode(tokens, skip_special_tokens=True).strip(), Usage(count, len(tokens))


class Examiner:
    def __init__(self, run: str, provider: Provider | None, settings: ChatSettings):
        self.run = run
        self.provider = provider
        self.settings = settings

    def call(self, purpose: str, messages: list[Message], options: str = "") -> str:
        start = perf_counter()
        usage = None
        cost = None
        try:
            if self.provider is None:
                answer, usage = local(messages, options)
                cost = 0
            else:
                parts = []
                for item in self.provider.stream(
                    messages,
                    temperature=0 if options == "YN" else 0.6,
                    limit=self.settings.chat_max_tokens,
                ):
                    if isinstance(item, Usage):
                        usage = item
                    else:
                        parts.append(item)
                answer = "".join(parts).strip()
                if usage and self.settings.rates:
                    a, b = self.settings.rates
                    cost = (usage.prompt * a + usage.completion * b) / 1_000_000
            if not answer or (options and (len(answer) != 1 or answer not in options)):
                raise ChatError("Invalid model response. Expected a short answer or single choice.")
            return answer
        finally:
            store.query(
                "INSERT INTO llm_call VALUES(%s,%s,%s,%s,%s,%s)",
                self.run,
                purpose,
                round((perf_counter() - start) * 1000),
                usage.prompt if usage else None,
                usage.completion if usage else None,
                cost,
            )


@contextmanager
def examiner(run: str, mode: str) -> Iterator[Examiner]:
    settings = ChatSettings()
    if mode == "local":
        yield Examiner(run, None, settings)
    else:
        with live_provider(settings) as provider:
            yield Examiner(run, provider, settings)
