from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_REQUESTS = 500
MAX_CONCURRENCY = 30
DEADLINE = 90


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Traffic(StrictModel):
    clients: int = Field(5, ge=1, le=50, strict=True)
    requests_per_client: int = Field(20, ge=1, le=500, strict=True)
    concurrency: int = Field(10, ge=1, le=MAX_CONCURRENCY, strict=True)
    interval_ms: int = Field(0, ge=0, le=60000, strict=True)
    shared_key: bool = False

    @property
    def total(self):
        return self.clients * self.requests_per_client

    @model_validator(mode="after")
    def bounded(self):
        if self.total > MAX_REQUESTS:
            raise ValueError("A run supports at most 500 requests")
        if (self.total - 1) * self.interval_ms > (DEADLINE - 5) * 1000:
            raise ValueError("The schedule must finish dispatching within 85 seconds")
        return self


class Window(Traffic):
    algorithm: Literal["fixed-window", "sliding-window"]
    limit: int = Field(10, ge=1, le=500, strict=True)
    window_seconds: int = Field(60, ge=1, le=300, strict=True)


class Bucket(Traffic):
    algorithm: Literal["token-bucket"]
    capacity: int = Field(10, ge=1, le=500, strict=True)
    refill_rate: Decimal = Field(Decimal(1), ge=Decimal("0.001"), le=500, decimal_places=3)


Config = Annotated[Window | Bucket, Field(discriminator="algorithm")]


class Preset(StrictModel):
    scenario_id: Literal["basic", "burst", "rolling", "distributed"]


class Custom(StrictModel):
    config: Config


SCENARIOS = {
    "basic": ("Basic Rate Limiting", "Exhaust one allowance within a fixed window.",
              Window(algorithm="fixed-window", clients=1, requests_per_client=30)),
    "burst": ("Burst Traffic", "Send 30 simultaneous requests to a bucket holding 10 tokens.",
              Bucket(algorithm="token-bucket", clients=1, requests_per_client=30, concurrency=30)),
    "rolling": ("Rolling Window", "Send a request every two seconds and watch slots reopen after 60 seconds.",
                Window(algorithm="sliding-window", clients=1, requests_per_client=35, interval_ms=2000)),
    "distributed": ("Distributed Clients", "Five clients on two workers consume one shared allowance.",
                    Window(algorithm="fixed-window", clients=5, requests_per_client=10, shared_key=True)),
}
