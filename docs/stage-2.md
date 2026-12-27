# Stage 2 · Why did the quiz answer fail?

A wrong answer alone cannot tell us what to fix. If the teacher asks for a fare that never appears in the lesson, repeating the lesson won't help. If the fare is stated clearly and the student supplies a different number, the failure may belong to the model.

## The four diagnoses

| Code | Category | Example |
|---|---|---|
| A | Missing content | A ferry lesson gives the pier but omits the price. |
| B | Unclear wording | Two return deadlines conflict. |
| C | Bad question | A question assumes a sole winner after a tie. |
| D | Model error | The lesson explicitly says Gate C and the student says Gate B. |

This experiment assumes a failure has already been flagged. There is no correct-answer class. The answer key is visible to the diagnostic model only. It is evidence to inspect because the key itself may be wrong.

## Follow the Python

1. [The data](../app/evals/failures.json) contains eight development cases and four held-out cases. Each split has equal representation of the four labels. Labels are authored for this exercise and have no independent teacher review.
2. [Failure](../app/agents/classifier.py) takes four strings. Its evidence method serializes just those fields. Both methods see exactly the same evidence and four possible explanations. Neither sees a reference diagnosis, ID or split.
3. [NLI](../app/llm/local_classifier.py) pairs the evidence, called a premise, with each possible explanation, called a hypothesis. Natural language inference predicts entailment, contradiction or neutrality for each pair. We look up the entailment column by name and take its highest raw score across the four pairs. This is zero-shot because we train on no DryRun examples and provide no worked examples.
4. The prompt approach gives a local instruction model a multiple-choice question. Its chat template converts role messages to tokens. We compare the next-token scores for A, B, C and D. We check that each letter is one token. No free-form response needs parsing.
5. [The evaluator](../app/evals/classify.py) compares each prediction with its reference and increments one confusion matrix cell. Rows represent actual labels and columns represent predictions. The diagonal counts correct predictions. Accuracy is the diagonal sum divided by the number of cases.

A logit is a raw model score. Picking the highest score always chooses a category, even if the evidence is insufficient. These scores are not calibrated probabilities. Because both model and method change, this comparison cannot isolate the effect of prompting alone.

## Run it

From the repository root use the commands in the [README](../README.md). Replay uses stored answers without loading either model. A fresh run downloads the pinned public weights on first use. The loader uses CPU inference, six threads and no gradient tracking. Timing includes tokenization and prediction but excludes downloads and model loading.

## PHP comparisons

| Python | PHP comparison |
|---|---|
| `@dataclass(frozen=True)` | A readonly DTO |
| `zip(..., strict=True)` | Iterate parallel arrays and fail if lengths differ |
| `__call__` | PHP's __invoke method |
| `matrix[i][j] += 1` | Increment a nested array cell |
| `scores.argmax()` | Find the index of the largest value, similar to array_search(max(...), ...) |

## Interview practice

1. **What is zero-shot classification?** Selecting labels without task-specific training examples. Pretraining still matters.
2. **Why inspect the confusion matrix?** A classifier that always chooses the same category can get 25% accuracy on this balanced set while missing three categories completely.
3. **Why withhold the diagnosis?** Including it in the model input would leak the answer being evaluated.
4. **Why can NLI struggle with missing content?** The absence of a fact often makes a statement neutral. A model trained for entailment may fail to infer that a lesson is incomplete.
5. **What does replay test?** It checks scoring, coverage and stored results. It cannot detect changes in live model behaviour. Rerun inference manually after model or prompt changes.

## Exercise

Write a function that computes recall for each category from the matrix. Divide the diagonal cell by its row sum. Decide how to represent an empty row, then write a test for it.

## References

[DeBERTa NLI model](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall) · [Qwen instruction model](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) · [Chat templates](https://huggingface.co/docs/transformers/chat_templating) · [uv with PyTorch](https://docs.astral.sh/uv/guides/integration/pytorch/)

## Follow-up experiment

After the two constant baselines, I added four separate examples to the prompt, one for each category. Qwen selected two different categories but still scored 2/8 on development cases in 36.19 seconds. Both correct predictions were missing content. The held-out cases were excluded from this follow-up. Replay with `python -m app.evals.classify --method fewshot --replay`. No classifier is recommended for automatic lesson changes.
