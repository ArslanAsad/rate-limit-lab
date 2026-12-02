import asyncio
import logging
import time
from itertools import count
from uuid import uuid4

import httpx

from .config import DEADLINE
from .store import LEASE_MS

logger = logging.getLogger(__name__)


class OwnershipLost(Exception):
    pass


async def execute(state, run, config, secret):
    store = state.runs
    sequence = count()
    path = f"/api/ratelimited/{config.algorithm}"

    async def heartbeat():
        while True:
            await asyncio.sleep(LEASE_MS / 3000)
            if not await store.renew(run, secret):
                raise OwnershipLost()

    async def send(start):
        errors = 0
        for index in sequence:
            if index >= config.total:
                break
            due = start + index * config.interval_ms / 1000
            await asyncio.sleep(max(0, due - time.monotonic()))
            request_id = uuid4().hex
            if not await store.begin_attempt(run, secret, request_id):
                raise OwnershipLost()
            client = f"client-{index % config.clients + 1}"
            origin = state.origins[index % len(state.origins)]
            row = dict(request_id=request_id, client_id=client, method="POST", endpoint=path,
                       timestamp_ms=time.time_ns() // 1_000_000, status=None, headers={}, body=None)
            before = time.perf_counter()
            try:
                response = await state.http.post(origin + path, headers={
                    "X-Run-Id": run, "X-Client-Id": client, "X-Run-Token": secret})
                row.update(status=response.status_code, headers=dict(response.headers),
                           body=response.text[:4096])
                if response.status_code != 429 and not response.is_success:
                    errors += 1
            except httpx.RequestError as error:
                row["error"] = type(error).__name__
                errors += 1
            row["latency_ms"] = round((time.perf_counter() - before) * 1000, 3)
            if not await store.append(run, secret, row):
                raise OwnershipLost()
        return errors

    try:
        if not await store.renew(run, secret):
            return
        async with asyncio.timeout(DEADLINE):
            async with asyncio.TaskGroup() as group:
                monitor = group.create_task(heartbeat())
                start = time.monotonic()
                senders = [group.create_task(send(start))
                           for _ in range(min(config.concurrency, config.total))]
                await asyncio.gather(*senders)
                monitor.cancel()
        errors = sum(task.result() for task in senders)
        await store.finish(run, secret, "failed" if errors else "completed",
                           f"{errors} requests failed" if errors else "")
    except asyncio.CancelledError:
        await store.finish(run, secret, "failed", "Run owner shut down")
        raise
    except ExceptionGroup as error:
        _, unexpected = error.split(OwnershipLost)
        if unexpected:
            logger.error("Request generator failed for run %s", run, exc_info=unexpected)
        await store.finish(run, secret, "failed", "Run interrupted")
    except Exception:
        logger.exception("Run %s failed", run)
        # The secret fences late writes after cancellation or lease loss.
        await store.finish(run, secret, "failed", "Run interrupted or deadline exceeded")
