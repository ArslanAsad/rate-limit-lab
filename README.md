# RateLimitLab

Two FastAPI workers enforce Fixed Window, Sliding Window, and Token Bucket quotas against one Redis instance. Each algorithm tracks its own allowance for each run and client. The run API launches bounded HTTP traffic and stores measured results in Redis.

## Run and verify locally

Use Docker Compose and Python 3 with the default quotas for verification.

```sh
docker compose up -d --build --wait
docker compose exec -T worker-a python - -v < backend/tests/test_algorithms.py
python3 backend/tests/test_workers.py -v
docker compose exec -T worker-a python - -v < backend/tests/test_run_store.py
python3 backend/tests/test_runs.py -v
python3 backend/tests/test_run_recovery.py -v
```

Worker A listens on localhost port 8101 and worker B on 8102. Export WORKER_A_PORT and WORKER_B_PORT to change these ports for Compose and the HTTP tests. Redis is reachable only inside the Compose network. Stop the stack with `docker compose down`.

## Endpoints and quotas

Send a POST to `/api/ratelimited/{algorithm}` with an `X-Run-Id` UUID and an `X-Client-Id` of 1–64 ASCII letters, digits, underscores or hyphens. Each request uses Redis server time and one atomic Lua invocation.

| Algorithm path | Default quota | When more capacity becomes available |
|---|---|---|
| `fixed-window` | 10 requests per aligned 60 seconds | The entire allowance returns at the next window boundary. |
| `sliding-window` | 10 requests in the preceding 60 seconds | Each admission expires individually. Unique members preserve distinct requests within one millisecond. |
| `token-bucket` | Capacity 10, refill 1 token per second | Each request costs one token. Fractional credit accumulates until the bucket is full. |

Use identical quota settings on both workers. The shared environment in compose.yaml defines the limits. Sliding window duration is in whole seconds. Token refill accepts increments of 0.001 tokens/second. Apply configuration changes before starting a fresh run.

Successful and rejected responses include X-RateLimit-Limit, X-RateLimit-Remaining and X-RateLimit-Reset. Reset is the next increase in whole-request allowance, expressed as Unix seconds rounded up. A 429 includes Retry-After, the wait from this decision rounded up to whole seconds. Redis failures return 503. GET `/health` checks connectivity.

## Test coverage

The Redis suite replays concurrent decisions through independent Python models in the order Redis executed them. A deterministic clock in the test harness covers exact cutoffs, simultaneous requests, partial refill and long idle intervals. A separate real-clock test checks idle key expiration.

The HTTP suite directs requests to each worker, verifies shared quotas, independent identities, headers, and response bodies, and retains the milestone 1 fixed-window regression. The run API suite executes all four real presets, including the 68-second rolling demonstration. Recovery tests kill a disposable owner and simulate a transport failure. GitHub Actions runs the suites on pushes and pull requests.

## Run a test through the API

Submit a preset to either worker. The 202 response contains a run ID and relative polling URLs that work on both workers.

```sh
curl -sS http://localhost:8101/api/tests -H 'Content-Type: application/json' -d '{"scenario_id":"burst"}'
```

A custom configuration can be submitted in the same way. This example gives each of three clients its own two-token bucket.

```json
{"config":{"algorithm":"token-bucket","capacity":2,"refill_rate":0.5,"clients":3,"requests_per_client":8,"concurrency":6}}
```

| Route | Behavior |
|---|---|
| GET /api/algorithms | List algorithm descriptions and validated configuration fields. |
| GET /api/scenarios | List basic, burst, rolling, and distributed presets with exact configurations. |
| POST /api/tests | Create a run using a scenario ID or a custom configuration. |
| GET /api/tests/{run_id} | Read status, configuration, timestamps, planned/attempted/recorded counts, and measured metrics. |
| GET /api/tests/{run_id}/requests?cursor=0&limit=50 | Read records in completion order. Use next_cursor for the next poll. An empty page can precede later arrivals. |
| DELETE /api/tests/{run_id} | Cancel outstanding work and retain recorded results. Repeated cancellation preserves the terminal state. |

Open `http://localhost:8101/docs` for interactive API contracts. Custom settings use per-client limits by default. Set shared_key to true to share the algorithm allowance across clients in that run. interval_ms spaces consecutive dispatches across the whole run. Workers send requests round-robin to the operator-configured GENERATOR_ORIGINS and authenticate with a private per-run token. The direct-test route also accepts unmanaged IDs only when ALLOW_DIRECT_TESTS=1, as in local Compose.

## Run limits and recovery

Redis admits up to two active runs globally. Each run supports 500 planned requests, 30 simultaneous requests, a 90-second deadline, and a maximum dispatch span of 85 seconds. Run creation has a one-second cooldown per connecting peer IP. Set PLAYGROUND_ORIGINS to a comma-separated list of browser origins for cross-origin API access. The service returns 429 and Retry-After when admission is unavailable. Oversized configuration bodies return 413 and invalid configurations return 422.

Runs move from queued to running and finish as completed, failed, or cancelled. Each owner renews an eight-second Redis lease. Admission, result reads, and owner updates reclaim expired slots. Once ownership ends, Redis refuses further record writes for that run. Results expire about 15 minutes after admission. A missing or expired run returns 404.

Each recorded attempt includes its client ID, timestamp, latency, HTTP method, endpoint, response status, headers, and up to 4096 characters of response body. A transport failure has a null status and a separate error field. HTTP 429 is an expected observation. Transport failures and unexpected HTTP statuses mark the run failed. A cancelled or interrupted run can have more attempted requests than recorded responses.

Summary metrics use a consistent Redis snapshot of the metadata and at most 500 records. Success and rejection rates are fractions of attempted requests. HTTP latency statistics include attempts that received a response. Throughput counts recorded attempts per elapsed second. Missing latency samples or zero elapsed time produce null metrics.

## Use the playground

Run `docker compose up -d --build --wait` and open [the local playground](http://localhost:3100). Select a scenario and choose **Run test**. Filter request activity to **Rejected**, then choose **Inspect** to read the actual HTTP headers and response body. Edit a setting and choose **Run again** to compare outcomes. The rolling preset runs for about 68 seconds. Refreshing the tab resumes polling the current run.

The Next.js frontend lives in `frontend/`. For live frontend edits, run the Redis and worker services with Compose, then run `npm ci && npm run dev` in that directory with port 3100 available. The frontend proxies its API calls to worker A. Set `API_ORIGIN` before a standalone frontend build to use another backend. The Compose build uses the internal worker hostname.

With the Compose playground running, run `npm ci && npx playwright install chromium && npm test` from `frontend/` for browser integration checks. Use `PLAYGROUND_URL` to select another frontend address, or `CHROME_PATH` to use an installed Chrome executable.
