# Stage 4 · From a lesson to a report

A quiz failure can come from the lesson, retrieval, the student, the key or the grader. DryRun makes the evidence available for review. Its findings are hypotheses.

## Follow one request

1. [FastAPI routes](../app/api/workflow.py) accept a file and pass it to [lesson services](../app/services/lessons.py). The teacher checks the extracted pages. Confirmation writes a version and its passages. A quiz edit makes a new row with a pointer to the previous quiz.
2. [Indexing](../app/rag/index.py) gives each passage a stable ID derived from the version, ordinal, page and text. A new upload gets a new version. We store text in PostgreSQL and normalized vectors in a persistent Chroma collection. Retrieval filters by version and then looks up the returned IDs in that version's PostgreSQL records.
3. [The runner](../app/services/runs.py) starts a background job. It retrieves up to three passages per question. Careful sees up to three, Skimmer one and Beginner two. The no-lesson baseline receives the question alone. Each strategy gets two or three independent calls. This is an extractive RAG experiment. The student chooses a passage by letter or abstains. The baseline generates a short answer freely, which makes direct comparisons imperfect.
4. [Student and grader prompts](../app/agents/exam.py) have separate inputs. The student function has no key parameter. Quotes come directly from the selected passage. The verifier checks the ID and text within the supplied set. Presence cannot show what the model relied on. A whole paragraph can contain both the key and a contradiction.
5. [The model adapter](../app/llm/exam.py) uses local next-token scores for restricted choices, or streams through the existing Groq wrapper. A grader verdict becomes a typed boolean. A positive verdict requires a reference phrase match and, for lesson answers, valid evidence. The check ignores case and punctuation and maps English zero through twelve to digits. It can reject valid paraphrases or accept a negated phrase. Use short factual reference phrases.
6. Each answer and call is persisted independently. HTMX refreshes progress every two seconds. API clients can use the event stream. The report groups attempts per reader and question. Any correct baseline attempt raises a flag. Binary population standard deviation measures score spread in percentage points. Two observations provide little statistical confidence.

## PHP comparisons

| Python | PHP analogue |
|---|---|
| FastAPI BackgroundTasks | A post-response callback. There is no durable queue yet. |
| psycopg parameter tuples | PDO prepared statement arguments |
| with connect() | A transaction scope with automatic commit or rollback |
| Pydantic BaseModel | A validated DTO |
| Jinja template | An autoescaped Twig view |

## Interview questions

1. **Why use two databases?** PostgreSQL relates versions, attempts and grades. Chroma indexes semantic similarity. The version filter prevents retrieval from another lesson.
2. **How do you avoid answer leakage?** Give the student only a question, instructions and retrieved text. Pass the key separately to the grader. Inspect the serialized calls in a regression test.
3. **Why test without the lesson?** A correct guess or prior knowledge weakens the evidence that the lesson enabled success.
4. **Why repeat a question?** Sampling can change a model's selection. A single failure could disappear on the next call.
5. **What can a verified quote prove?** That the exact text occurred in a supplied passage. The quote might still be irrelevant or contradictory.

## Exercise

Add a report badge when the grader accepts an answer but the reference check rejects it. Test it with the observed answer “three” and reference “six books”. Keep both original decisions in the database.

## References

[Chroma collections](https://docs.trychroma.com/docs/collections/manage-collections) · [Chroma queries](https://docs.trychroma.com/docs/querying-collections/query-and-get) · [FastAPI background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) · [HTMX](https://htmx.org/docs/)
