# Stage 0 · Is the API ready?

A server can accept HTTP requests while its database is offline. Separating these two checks lets us identify which part failed. Restarting a healthy web server during a database outage rarely helps.

## Follow a request

1. Uvicorn loads the object named `app` in `app/main.py`. The module creates a Settings instance at import time. Restart the process after changing settings.
2. FastAPI matches GET /health to the function decorated with `@app.get("/health")`. It serializes the returned dictionary as JSON.
3. GET /health/ready calls `database_ready` in `app/db/health.py`. Psycopg opens a connection and runs SELECT 1. The connection context closes on exit. This small probe verifies credentials and query execution. It cannot tell us whether future application tables exist.
4. A driver error yields HTTP 503 and a generic response. The connection timeout and query timeout are separate. Neither guarantees a deadline for the entire HTTP request.
5. Compose uses the service name db and port 5432 inside its network. Windows reaches the same database through 127.0.0.1 on port 55432. The API uses a synchronous function because our database call blocks. FastAPI runs synchronous handlers in a thread pool.

## From PHP to Python

| Python | PHP comparison |
|---|---|
| `def health() -> dict[str, str]:` | A function returning an associative array of strings. Python type hints alone do not enforce types at runtime. |
| Indented block | Curly braces define the same boundary in PHP. |
| `@app.get(...)` | Similar to a Symfony route attribute. The decorator runs when the module loads. |
| `with psycopg.connect(...) as connection:` | Like using try/finally to guarantee cleanup around PDO work. |
| `except psycopg.Error:` | Like catching a specific PDOException. |
| `pyproject.toml` and `uv.lock` | Similar to composer.json and composer.lock. The virtual environment isolates installed packages. |

Pydantic Settings parses environment strings into typed values and validates port ranges. SecretStr masks ordinary display. The driver still needs the actual password, so never log connection arguments.

## Reading the tests

Open `tests/test_health.py`. The first test uses pytest's monkeypatch fixture to temporarily replace the database connection with a function that raises an error. The second isolates the successful HTTP response. The third requires an actual database. CI enables it and also calls the container over HTTP. TestClient alone cannot catch an incorrect Docker port mapping.

## Interview practice

1. **Why two endpoints?** Liveness checks whether the service answers. Readiness checks whether it can do database-backed work.
2. **Why return 503?** It tells a client or load balancer the service is temporarily unavailable.
3. **Why commit a lockfile?** It records exact dependency resolutions, including indirect dependencies. A locked sync rejects inconsistent project metadata.
4. **Why use both simulated and integration tests?** Simulations reproduce failures cheaply. Integration tests catch errors in drivers, credentials and networking.
5. **Why use a context manager?** It performs cleanup even if execution exits the block through an exception.

## Your exercise

Add a test for an invalid POSTGRES_PORT of 70000. Use monkeypatch.setenv, construct a fresh Settings instance and assert that Pydantic raises ValidationError. Explain why changing the environment after importing the app does not update the existing instance.

## Official references

[FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Starlette TestClient](https://starlette.dev/testclient/) · [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Psycopg](https://www.psycopg.org/psycopg3/docs/basic/usage.html) · [Docker startup order](https://docs.docker.com/compose/how-tos/startup-order/) · [uv with GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/) · [Ruff](https://docs.astral.sh/ruff/tutorial/) · [pytest monkeypatch](https://docs.pytest.org/en/stable/how-to/monkeypatch.html)
