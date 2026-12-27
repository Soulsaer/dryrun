# DryRun

DryRun aims to help teachers find gaps in a lesson before students take a quiz. The planned workflow tests questions against retrieved lesson passages, checks citations and lets teachers review changes before a full re-test.

**Stage 0** provides a running FastAPI service, PostgreSQL and automated health checks. No model keys, student data or paid services are needed.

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

Stages 1–4 add terminal chat, failure classification, semantic search and an upload-to-report MVP. Publish the MVP before adding agents, checkpoints, budgets, approval and re-testing. No lesson evaluations have run yet. Future AI personas simulate reading strategies. A verified quotation alone cannot establish that a model used or understood it.
