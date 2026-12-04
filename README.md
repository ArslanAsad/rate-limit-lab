# RateLimitLab

![Next.js](https://img.shields.io/badge/NEXT.JS-111827?style=for-the-badge) ![TypeScript](https://img.shields.io/badge/TYPESCRIPT-3178C6?style=for-the-badge) ![Python](https://img.shields.io/badge/PYTHON-306998?style=for-the-badge) ![FastAPI](https://img.shields.io/badge/FASTAPI-00796B?style=for-the-badge) ![Redis](https://img.shields.io/badge/REDIS-B91C1C?style=for-the-badge) ![Lua](https://img.shields.io/badge/LUA-2C2D72?style=for-the-badge) ![Docker Compose](https://img.shields.io/badge/DOCKER%20COMPOSE-1565C0?style=for-the-badge) ![Playwright](https://img.shields.io/badge/PLAYWRIGHT-216B39?style=for-the-badge)

RateLimitLab is an interactive playground for learning how API rate limiting works. Configure a policy, send real HTTP traffic, and inspect which requests pass, which receive HTTP 429, and when capacity returns.

## Live demo

[Open RateLimitLab](https://rate-limit-lab-wine.vercel.app). Try **Burst traffic** and inspect a rejected request to see its response body and retry headers.

The demo runs on Vercel Hobby, two independently deployed Render Free web services, and one shared Upstash Redis Free database. Render can put idle services to sleep. If the first run fails after a period of inactivity, give both workers time to start and run the preset again.

## Why I built it

When I started learning system design, I implemented Fixed Window, Sliding Window, and Token Bucket to understand how each algorithm makes a decision. I then built a frontend around those implementations so other learners could see the differences firsthand. The playground makes it easy to change one setting, rerun the same traffic pattern, and connect the resulting chart to an individual HTTP response.

## Try it locally

Requires Docker with Compose.

```sh
docker compose up -d --build --wait
```

Open the playground, select **Burst traffic**, and choose **Run test**. Filter the request feed to **Rejected** and inspect a response to see its status, headers, and body. Change the bucket capacity and run the test again to see how the initial allowance changes. [Local playground](http://localhost:3100)

| Preset | What to look for |
| --- | --- |
| Basic limiting | A fixed allowance fills and resets at an aligned boundary. |
| Burst traffic | A full token bucket absorbs an immediate burst. |
| Rolling window | During the roughly 68-second run, older admissions expire and capacity returns. |
| Distributed clients | Five clients consume a shared allowance across two workers. |

Stop the stack with `docker compose down`.

## How it works

```mermaid
flowchart LR
    UI["Next.js playground"] --> API["FastAPI run API"]
    API --> Generator["Bounded HTTP generator"]
    Generator --> A["FastAPI worker A"]
    Generator --> B["FastAPI worker B"]
    A --> Redis["Shared Redis"]
    B --> Redis
    Generator --> Redis
    API --> Redis
```

The API validates the configuration and reserves a slot in Redis. The generator sends real HTTP requests round-robin to the configured worker origins. Each worker uses Redis server time and an atomic Lua script to check and update the allowance. Atomic execution prevents two workers from spending the same remaining slot or token. Keys scope the allowance to a run, algorithm, and client. A shared-key run maps its clients to one allowance.

The generator records the responses it receives. The browser polls for metrics and paginated request records, including latency, status, headers, and body. Either worker can serve results from Redis. Refreshing the tab resumes polling the current run.

### Algorithm implementations

| Algorithm | Redis state and behavior |
| --- | --- |
| Fixed Window | A counter tracks admissions until the next aligned boundary. Traffic near a boundary can consume two windows' allowances in quick succession. |
| Sliding Window | A sorted set holds admitted requests by timestamp. Each admission expires individually, and unique members keep simultaneous requests distinct. |
| Token Bucket | A hash stores token credit and the last refill time. Each admission spends one token, and fractional credit accrues up to the configured capacity. |

The rate-limited endpoint returns `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset`. A 429 also includes `Retry-After` in whole seconds. Redis failures return HTTP 503.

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

## Development and verification

Start Redis and the backend workers with `docker compose up -d --build --wait worker-a worker-b`. Then run `npm ci && npm run dev` in `frontend/` with port 3100 available. The frontend proxies API requests to worker A. Set `API_ORIGIN` before building to use a different backend.

With the Compose stack healthy and default quotas configured, run the backend suites from the repository root using Python 3.

```sh
docker compose exec -T worker-a python - -v < backend/tests/test_algorithms.py
python3 backend/tests/test_workers.py -v
docker compose exec -T worker-a python - -v < backend/tests/test_run_store.py
python3 backend/tests/test_runs.py -v
python3 backend/tests/test_run_recovery.py -v
```

The backend suites compare concurrent Lua decisions with independent Python models, exercise HTTP requests across two workers, and verify isolation, result accuracy, and recovery after worker loss.

Run `npm ci && npx playwright install chromium && npm test` in `frontend/` with the playground running. The browser suite covers preset runs, inspection, reruns, polling recovery, cancellation, and pagination. Use `PLAYGROUND_URL` to test another frontend address or `CHROME_PATH` to use an installed Chrome executable. [GitHub Actions workflow](.github/workflows/limiter.yml)

## Deployment configuration

- **Vercel Hobby** uses the Next.js framework preset and the `frontend` root directory. Set `API_ORIGIN` to worker A's public HTTPS origin before building.
- **Render Free** runs two Docker web services. For each service, set the root to `backend`, the Dockerfile path to `./Dockerfile`, the build context to `.`, and the health check path to `/health`. Use the image's default command and set `PORT=8000`.
- **Both workers** use the same Upstash read/write TCP TLS URL in `REDIS_URL`, the same comma-separated pair of public worker origins in `GENERATOR_ORIGINS`, and `ALLOW_DIRECT_TESTS=0`. Keep credentials in Render's environment settings. Leave `PLAYGROUND_ORIGINS` unset for the same-origin Vercel proxy.

To check distributed enforcement, run **Distributed clients**, compare the completed run and request records through both workers, and look for rate-limited requests in both Render access logs during that run. If all 50 requests land in one fixed window, the shared policy admits 10 and rejects 40.
