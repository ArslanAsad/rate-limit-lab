# Repository Guidelines

## Project structure

RateLimitLab runs two FastAPI workers against one Redis instance. Start in `backend/app/main.py` for application startup and the rate-limited HTTP endpoint. Each algorithm has a Lua script in `backend/app/limiting/`, alongside its Python configuration in `engine.py`. The `backend/app/runs/` package owns preset definitions, API schemas, traffic generation, and Redis-backed run state.

Use `README.md` for current API behavior and `RateLimitLab_PRD.md` for product requirements. Integration tests live in `backend/tests/`. The CI workflow is `.github/workflows/limiter.yml`.

## Local development

Run `docker compose up -d --build --wait` from the repository root to build the backend and start both workers and Redis. Rebuild after source changes. Open `http://localhost:8101/docs` to submit a run and inspect its results. Worker B listens on port 8102. Use `docker compose logs worker-a worker-b` to inspect both processes and `docker compose down` to stop the stack.

## Coding conventions

Use four-space indentation, snake_case for Python functions and modules, and PascalCase for classes. Preserve hyphenated algorithm IDs in HTTP routes and underscored Lua filenames, as in `sliding-window` and `sliding_window.lua`. Keep quota checks and updates atomic in Redis and use Redis server time for enforcement. Generate traffic only against operator-configured internal origins.

## Testing

Use Python’s `unittest` and name test files and methods with the `test_` prefix. Run the five CI suites against the healthy Compose stack with default quotas.

```sh
docker compose exec -T worker-a python - -v < backend/tests/test_algorithms.py
python3 backend/tests/test_workers.py -v
docker compose exec -T worker-a python - -v < backend/tests/test_run_store.py
python3 backend/tests/test_runs.py -v
python3 backend/tests/test_run_recovery.py -v
```

For limiter changes, cover exact boundaries, concurrent decisions, and isolation across workers. For run changes, reconcile summary metrics with actual HTTP records and verify partial results after interruption.

## Commits and pull requests

Git history is unavailable in this workspace. Use a short imperative subject such as `Preserve partial results after worker loss`. In a pull request, explain the behavior change, link the relevant issue or PRD criterion when applicable, and list the tests run.
