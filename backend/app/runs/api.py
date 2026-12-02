import asyncio
import json
import secrets
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request

from .config import Bucket, Custom, DEADLINE, Preset, SCENARIOS, Window
from .generator import execute
from .schemas import Created, Result, Page

router = APIRouter(prefix="/api")


@router.get("/algorithms")
async def algorithms():
    descriptions = {
        "fixed-window": "The entire allowance resets at an aligned time boundary.",
        "sliding-window": "Each accepted request occupies a slot for one rolling window.",
        "token-bucket": "Each request consumes one token. Tokens refill over time.",
    }
    return [{"id": name, "description": description,
             "fields": (Bucket if name == "token-bucket" else Window).model_json_schema()["properties"]}
            for name, description in descriptions.items()]


@router.get("/scenarios")
async def scenarios():
    return [{"id": key, "name": name, "description": description, "config": config}
            for key, (name, description, config) in SCENARIOS.items()]


@router.post("/tests", status_code=202, response_model=Created)
async def create(request: Request, body: Preset | Custom):
    state = request.app.state
    scenario = body.scenario_id if isinstance(body, Preset) else ""
    config = SCENARIOS[scenario][2] if scenario else body.config
    run = str(uuid4())
    secret = secrets.token_urlsafe(32)
    wait = await state.runs.admit(run, config, secret, DEADLINE, scenario, request.client.host)
    if wait:
        raise HTTPException(429, "Test creation limit reached", headers={"Retry-After": str((wait + 999) // 1000)})
    task = asyncio.create_task(execute(state, run, config, secret))
    state.tasks.add(task)
    task.add_done_callback(state.tasks.discard)
    url = f"/api/tests/{run}"
    return {"run_id": run, "status": "queued", "config": config,
            "status_url": url, "requests_url": url + "/requests"}


@router.get("/tests/{run_id}", response_model=Result)
async def result(request: Request, run_id: UUID):
    meta, rows, now = await request.app.state.runs.snapshot(str(run_id))
    if not meta:
        raise HTTPException(404, "Run missing or expired")
    config = json.loads(meta["config"])
    allowed = sum(200 <= (r["status"] or 0) < 300 for r in rows)
    rejected = sum(r["status"] == 429 for r in rows)
    latencies = [r["latency_ms"] for r in rows if r["status"] is not None]
    end = int(meta.get("ended", now))
    started = int(meta.get("started", meta["created"]))
    attempted = int(meta.get("attempted", 0))
    return {"run_id": run_id, "status": meta["status"], "scenario_id": meta["scenario"] or None,
            "config": config, "reason": meta.get("reason") or None,
            "created_ms": int(meta["created"]), "started_ms": int(meta["started"]) if "started" in meta else None,
            "ended_ms": end if "ended" in meta else None,
            "planned": config["clients"] * config["requests_per_client"], "attempted": attempted,
            "recorded": len(rows), "metrics": {
                "allowed": allowed, "rejected": rejected, "errors": len(rows) - allowed - rejected,
                "success_rate": allowed / attempted if attempted else 0,
                "rejection_rate": rejected / attempted if attempted else 0,
                "average_latency_ms": sum(latencies) / len(latencies) if latencies else None,
                "min_latency_ms": min(latencies, default=None), "max_latency_ms": max(latencies, default=None),
                "requests_per_second": len(rows) * 1000 / (end - started) if end > started else None,
            }}


@router.get("/tests/{run_id}/requests", response_model=Page)
async def records(request: Request, run_id: UUID, cursor: int = Query(0, ge=0, le=500),
                  limit: int = Query(50, ge=1, le=100)):
    meta, rows, _ = await request.app.state.runs.snapshot(str(run_id), cursor, cursor + limit - 1)
    if not meta:
        raise HTTPException(404, "Run missing or expired")
    return {"records": rows, "next_cursor": cursor + len(rows), "status": meta["status"]}


@router.delete("/tests/{run_id}", status_code=204)
async def cancel(request: Request, run_id: UUID):
    if not await request.app.state.runs.cancel(str(run_id)):
        raise HTTPException(404, "Run missing or expired")
