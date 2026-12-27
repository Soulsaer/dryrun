import os

import torch
from transformers import AutoModelForCausalLM, AutoModelForSequenceClassification, AutoTokenizer

from app.agents.classifier import HYPOTHESES, LABELS, LETTERS, Failure, prompt


def load(method: str):
    model_id = os.environ[f"{method}_MODEL"]
    revision = os.environ[f"{method}_REVISION"]
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
    factory = AutoModelForCausalLM if method == "PROMPT" else AutoModelForSequenceClassification
    model = factory.from_pretrained(
        model_id, revision=revision, use_safetensors=True, dtype=torch.float32
    ).eval()
    return model, tokenizer


class NLI:
    def __init__(self) -> None:
        self.model, self.tokenizer = load("NLI")
        self.entailment = self.model.config.label2id["entailment"]

    @torch.inference_mode()
    def __call__(self, case: Failure) -> str:
        pairs = self.tokenizer(
            [case.evidence()] * len(LABELS), list(HYPOTHESES), padding=True, return_tensors="pt"
        )
        scores = self.model(**pairs).logits[:, self.entailment]
        return LABELS[int(scores.argmax())]


class Prompt:
    def __init__(self, *, examples: bool = False) -> None:
        self.examples = examples
        self.model, self.tokenizer = load("PROMPT")
        ids = [self.tokenizer.encode(letter, add_special_tokens=False) for letter in LETTERS]
        if any(len(seq) != 1 for seq in ids):
            raise ValueError("This tokenizer needs single-token A/B/C/D choices")
        self.choices = [seq[0] for seq in ids]

    @torch.inference_mode()
    def __call__(self, case: Failure) -> str:
        inputs = self.tokenizer.apply_chat_template(
            prompt(case, examples=self.examples),
            add_generation_prompt=True,
            return_dict=True,
            return_tensors="pt",
        )
        # Compare the four allowed next tokens without generating free-form text.
        scores = self.model(**inputs, logits_to_keep=1, use_cache=False).logits[0, -1, self.choices]
        return LABELS[int(scores.argmax())]
