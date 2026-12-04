import asyncio
import json
import os
import secrets
from decimal import Decimal
from urllib.parse import urlsplit

import httpx
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import BlockingConnectionPool, Redis
from redis.exceptions import RedisError

from .limiting.engine import CLOCK, Policy, algorithm_source, policies
from .runs.api import router
from .runs.store import RETENTION, RunStore
from .runs.body_limit import RunBodyLimit


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.policies = policies()
    # Queue excess Redis operations so a cold burst does not open a socket
    # for every sender. HTTP requests still use the configured concurrency.
    pool = BlockingConnectionPool.from_url(
        os.environ["REDIS_URL"],
        max_connections=8,
        timeout=5,
        socket_timeout=4,
        socket_connect_timeout=4,
    )
    async with Redis.from_pool(pool) as redis:
        app.state.redis = redis
        app.state.scripts = {
            name: redis.register_script(CLOCK + algorithm_source(name))
            for name in app.state.policies
        }
        # Managed requests stop at the run deadline. Their limiter keys need
        # never outlive the result retention period, even for very slow refill.
        app.state.managed_scripts = {
            name: redis.register_script(
                CLOCK + "local function decide()\n" + algorithm_source(name)
                + f"end\nlocal d = decide()\nredis.call('EXPIRE', KEYS[1], {RETENTION}, 'LT')\nreturn d"
            ) for name in app.state.policies
        }
        app.state.runs = RunStore(redis)
        app.state.tasks = set()
        origins = os.getenv("GENERATOR_ORIGINS", "http://127.0.0.1:8000").split(",")
        app.state.origins = [origin.strip().rstrip("/") for origin in origins]
        for origin in app.state.origins:
            url = urlsplit(origin)
            if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.path or url.query or url.fragment:
                raise ValueError("GENERATOR_ORIGINS requires HTTP origins without paths or credentials")
        async with httpx.AsyncClient(timeout=5, trust_env=False, follow_redirects=False,
                                     limits=httpx.Limits(max_connections=60)) as http:
            app.state.http = http
            try:
                yield
            finally:
                tasks = list(app.state.tasks)
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="RateLimitLab", lifespan=lifespan)


app.include_router(router)
app.add_middleware(RunBodyLimit)
origins = [value.strip() for value in os.getenv("PLAYGROUND_ORIGINS", "").split(",") if value.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "DELETE"],
                       allow_headers=["Content-Type"], expose_headers=["Retry-After"])


@app.exception_handler(RedisError)
async def unavailable(request: Request, exc: RedisError):
    return JSONResponse({"detail": "Rate limiter unavailable"}, status_code=503)


@app.get("/health")
async def health(request: Request):
    await request.app.state.redis.ping()
    return {"status": "ready"}


async def enforce_limit(
    algorithm: str,
    request: Request,
    response: Response,
    x_run_id: Annotated[UUID, Header()],
    x_client_id: Annotated[str, Header(pattern=r"^[A-Za-z0-9_-]{1,64}$")],
):
    state = request.app.state
    policy = state.policies.get(algorithm)
    if policy is None:
        raise HTTPException(status_code=404, detail="Unknown algorithm")
    config_raw, secret, status = await state.redis.hmget(f"runs:{x_run_id}", "config", "secret", "status")
    token = request.headers.get("X-Run-Token", "").encode()
    if config_raw or token:
        if status != b"running" or not secret or not secrets.compare_digest(secret, token):
            raise HTTPException(403, "Inactive or unauthorized run")
        config = json.loads(config_raw)
        if algorithm != config["algorithm"]:
            raise HTTPException(409, "Algorithm differs from run configuration")
        if algorithm == "token-bucket":
            policy = Policy(config["capacity"], int(Decimal(config["refill_rate"]) * 1000))
        else:
            policy = Policy(config["limit"], config["window_seconds"])
        if config["shared_key"]:
            x_client_id = "shared"
    elif os.getenv("ALLOW_DIRECT_TESTS", "0") != "1":
        raise HTTPException(403, "A managed run is required")
    key = f"ratelimit:{x_run_id}:{algorithm}:{x_client_id}"
    args = [policy.limit, policy.parameter]
    if algorithm == "sliding-window":
        args.append(uuid4().hex)
    scripts = state.managed_scripts if config_raw else state.scripts
    allowed, remaining, reset_ms, now_ms = await scripts[algorithm](keys=[key], args=args)
    reset = (reset_ms + 999) // 1000
    headers = {
        "X-RateLimit-Limit": str(policy.limit),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset),
    }
    if allowed:
        response.headers.update(headers)
        return
    retry = (reset_ms - now_ms + 999) // 1000
    headers["Retry-After"] = str(retry)
    raise HTTPException(
        status_code=429,
        detail={"allowed": False, "message": "Window allowance exhausted" if algorithm != "token-bucket" else "Bucket empty", "retry_after": retry},
        headers=headers,
    )


@app.post("/api/ratelimited/{algorithm}", dependencies=[Depends(enforce_limit)])
async def limited():
    return {"allowed": True}
