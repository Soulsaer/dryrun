# Stage 1 · A student with short-term memory

A chat completion receives a list of messages. A conversation feels continuous because our Python process sends earlier messages again. Each repeated token contributes to the next request's input usage.

## Follow a turn

Run `python -m app.cli.chat --demo` inside the virtual environment. The offline script uses fixed test data, including token counts and example rates. It demonstrates the control flow without testing model quality. For live setup see the [README](../README.md).

1. In [the terminal](../app/cli/chat.py), a teacher enters one line. Try “A blue pass opens the lab. Which pass do you need?” followed by “When does it close?” A grounded student should say the second answer is missing.
2. [Chat.ask](../app/llm/chat.py) starts with a system instruction, adds any memory as user data, includes recent teacher and assistant messages, then appends the current user message.
3. [GroqProvider.stream](../app/llm/groq_provider.py) sends that list. Temperature controls sampling variation. The completion cap limits generated tokens, which can include reasoning. The SDK uses a 30-second timeout and at most one retry for eligible failures. We do not replay a partial stream.
4. The provider yields text fragments for immediate printing and usage when available. The final usage may arrive separately from text. Chat saves a complete question and answer together. Interrupted output can appear on screen without becoming part of memory.
5. When the window already holds four completed turns, a separate call summarizes the oldest pair with the previous summary before turn five. The old pair is removed only after a successful summary. The summary is hidden from the chat output. Both calls count toward the turn's usage.

The window counts turns, so one very long message can still exceed a model limit. Summaries can omit facts. The system prompt encourages grounding but cannot prevent prior knowledge or prompt injection. Stage 4 will add retrieval and evidence checks. Use fictional lessons only.

## Usage and cost

Read [Meter](../app/llm/chat.py). Estimated USD equals (prompt tokens × input rate + completion tokens × output rate) / 1,000,000. We use Decimal to avoid binary floating point rounding in currency calculations. Standard rates ignore caching discounts, free allowances and any unreported retry costs. A missing usage event leaves only known counts and marks the estimate unknown. A mismatched model disables the price calculation.

## Python through a PHP lens

| Python | Familiar PHP idea |
|---|---|
| `@dataclass(frozen=True)` | A readonly DTO with a generated constructor |
| `Protocol` | An interface checked by shape. A compatible class needn't declare implements. |
| `yield` | A PHP generator that pauses between streamed values |
| `Callable[[str], None]` | A callback accepting a string and returning nothing |
| `self.history[:2]` | array_slice of the first two messages |
| `finally` | Runs even if a request raises an exception |

## Interview questions

1. **Why send history each time?** The completion endpoint only sees the messages we give it for that call.
2. **Is a stream fragment one token?** No. Fragments can represent multiple tokens or only metadata. We use provider usage.
3. **Why summarize?** It retains some earlier context while limiting stored turns. It adds latency, cost and possible information loss.
4. **What makes the provider replaceable?** Chat consumes our Message and Usage types. The adapter translates the SDK response.
5. **Why keep an incomplete answer out of history?** A later question could treat a truncated statement as a complete claim.

## Exercise

Implement a /stats command that prints session usage without calling the provider. Test that the number of provider calls and saved messages stays unchanged.

## References

[Groq text generation](https://console.groq.com/docs/text-chat) · [Groq Python SDK](https://github.com/groq/groq-python) · [GPT OSS 20B pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b) · [Rate limits](https://console.groq.com/docs/rate-limits)
