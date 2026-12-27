# DryRun

DryRun aims to help teachers find gaps in a lesson before students take a quiz. The planned workflow tests questions against retrieved lesson passages, checks citations and lets teachers review changes before a full re-test.

**Stage 3** adds local semantic search and duplicate review. No Groq key or running database is needed for search.

## Search your first lesson

From the repository root use uv 0.14.0. On this Windows machine replace `uv` with `.\.tools\bin\uv.exe` if needed. The first run downloads CPU dependencies and MiniLM. The model ID and pinned revision are in models.env.

```powershell
uv run --locked --extra search --env-file models.env python -m app.cli.search "Where do banana skins go?" --duplicates
uv run --locked --extra search --env-file models.env python -m app.cli.search "Can I keep my book longer?" examples/lessons/library.md --top 1
```

Omit filenames to search three sample lessons. Pass one or more local PDF, Markdown or TXT paths after the query for your own examples. Use UTF-8 text or text-based PDFs only. Limits are 5 MiB and 200,000 extracted characters per file, 100 PDF pages and 500 total chunks. Use trusted local files while the PDF parser runs in-process. The CLI skips blank pages and cannot read scans, images or encrypted PDFs.

On the 15 sample passages, MiniLM retrieved the designated passage first for 8/10 questions and in the top three and top five for 10/10. The two misses at rank one concerned lost library cards and borrowing limits. The test set is small and each question has one labelled target. Duplicate review found one repeated paragraph and one paraphrase at 0.874 cosine similarity. No files were edited.

```powershell
uv run --locked --extra search --env-file models.env python -m app.evals.search
python -m app.evals.search --replay
```

The first command runs inference. Add `--record` only to replace the recorded scores. The second replays them with Python 3.13. CI requires Recall@1 of at least 80% and Recall@5 of at least 85%. See [Stage 3 notes](docs/stage-3.md).

## Compare failure diagnoses

Replay the actual recorded labels with Python 3.13 from the repository root. This command needs no downloads, credentials or running services.

```powershell
python -m app.evals.classify --replay
```

Run fresh CPU inference with uv. The first run downloads optional packages and around 3.4 GB of public model weights. Allow several GB more RAM for loading the prompt model. Models and revisions come from models.env. Use `--method nli` or `--method prompt` to run one side. Use `--record` only when deliberately replacing the corresponding predictions.

```powershell
uv run --locked --extra classify --env-file models.env python -m app.evals.classify
```

### Local evaluation

| Method | Correct | Dev | Held out | Inference for 12 cases |
|---|---|---|---|---|
| Qwen2.5 1.5B Instruct, zero-shot prompt | 3/12 (25%) | 2/8 | 1/4 | 26.93 s |
| DeBERTa v3 xsmall, zero-shot NLI | 3/12 (25%) | 2/8 | 1/4 | 1.92 s |

Each model picked one category every time. Qwen chose model error and DeBERTa chose unclear wording. Neither beats a constant guess on this balanced set. These are separate CPU runs without API fees, excluding setup and loading. Timings depend on hardware. Treat both as experimental baselines. A follow-up with four demonstrations runs on development cases only via `--method fewshot`.

CI replays both baseline files and requires at least 3 correct predictions out of 12 per method, the constant-guess floor. This regression check does not qualify a model for teacher-facing use. Fresh inference is manual. See [Stage 2 notes](docs/stage-2.md).

## Try the student chat

From the repository root with uv installed, run the offline walkthrough. Replies, counts and prices are simulated.

```powershell
uv run --locked python -m app.cli.chat --demo
```

For live chat, verify your [Groq free limits](https://console.groq.com/settings/limits) first. Paid accounts may incur charges. Copy .env.example to .env only if .env is absent. Add a [Groq key](https://console.groq.com/keys) locally and review GROQ_MODEL and the [standard rates](https://console.groq.com/docs/model/openai/gpt-oss-20b). Keep .env private. The local terminal reads this file directly. Docker is optional for chat.

```powershell
uv run --locked python -m app.cli.chat
```

Send one line at a time. Use fictional examples because messages and summaries go to Groq. Try “A blue pass opens the lab. Which pass do you need?” then “When does it close?” Use /reset to clear memory and /quit to leave. Usage includes summary calls. Estimates use configured standard prices and may differ from billing.

[Stage 1 tutorial and exercise](docs/stage-1.md)

## Start locally

From the repository root with Docker Compose and Linux containers, run

```sh
docker compose up --build -d --wait
```

On this Windows setup Docker Engine runs inside Ubuntu. From PowerShell use

```powershell
wsl -d Ubuntu --exec docker compose up --build -d --wait
```

Open [interactive docs](http://127.0.0.1:8000/docs), [health](http://127.0.0.1:8000/health) or [readiness](http://127.0.0.1:8000/health/ready). Stop with `docker compose down` using the same WSL prefix if needed. The database volume persists.

Ports default to 8000 and 55432 on loopback. Copy `.env.example` to `.env` for overrides before the first launch. PostgreSQL initializes credentials only on a new volume. The shared development password is public. Keep this setup local and use only test data.

## Develop

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.14.0. On this workstation you can use `.\.tools\bin\uv.exe` in place of `uv`. With the Compose stack running, use PowerShell to run

```powershell
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
$env:TEST_POSTGRES = "1"
uv run --locked pytest -W error -q
```

Without TEST_POSTGRES=1 the database integration test is skipped. For live edits run `uv run uvicorn app.main:app --reload --port 8001`. This starts a separate API connected to the same local database.

## What runs today

```mermaid
flowchart LR
  Client --> FastAPI
  FastAPI -->|/health| Process[Process status]
  FastAPI -->|/health/ready| Psycopg -->|SELECT 1| PostgreSQL
```

[Stage 0 tutorial](docs/stage-0.md) · [CI](.github/workflows/ci.yml) · [MIT](LICENSE)

## Roadmap and limitations

Stage 4 adds a persistent vector index and an upload-to-report MVP. Publish the MVP before adding agents, checkpoints, budgets, approval and re-testing. Full lesson evaluation is pending. Future AI personas simulate reading strategies. A verified quotation alone cannot establish that a model used or understood it.
