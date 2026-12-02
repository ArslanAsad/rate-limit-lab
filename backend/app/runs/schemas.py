from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from .config import Config

Status = Literal["queued", "running", "completed", "failed", "cancelled"]


class Created(BaseModel):
    run_id: UUID
    status: Status
    config: Config
    status_url: str
    requests_url: str


class Metrics(BaseModel):
    allowed: int
    rejected: int
    errors: int
    success_rate: float
    rejection_rate: float
    average_latency_ms: float | None
    min_latency_ms: float | None
    max_latency_ms: float | None
    requests_per_second: float | None


class Result(BaseModel):
    run_id: UUID
    status: Status
    config: Config
    scenario_id: str | None
    reason: str | None
    created_ms: int
    started_ms: int | None
    ended_ms: int | None
    planned: int
    attempted: int
    recorded: int
    metrics: Metrics


class Record(BaseModel):
    request_id: str
    client_id: str
    method: str
    endpoint: str
    timestamp_ms: int
    status: int | None
    headers: dict[str, str]
    body: str | None
    latency_ms: float
    error: str | None = None


class Page(BaseModel):
    status: Status
    records: list[Record]
    next_cursor: int
