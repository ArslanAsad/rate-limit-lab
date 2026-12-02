"""Verify Redis write retry, expiration and ownership invariants in a backend container."""
import os
import unittest
from uuid import uuid4

from redis.asyncio import Redis

from app.runs.config import SCENARIOS
from app.runs.store import ACTIVE, RETENTION, RunStore


class RunStoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_retry_deadline_and_late_writes(self):
        run = str(uuid4())
        owner = uuid4().hex
        config = SCENARIOS["basic"][2]
        async with Redis.from_url(os.environ["REDIS_URL"]) as redis:
            store = RunStore(redis)
            args = (run, config, owner, 90, "basic", run)
            self.assertEqual(await store.admit(*args), 0)
            self.assertEqual(await store.admit(*args), 0)
            self.assertEqual(await store.renew(run, owner), 1)
            row = {"request_id": "a"}
            for _ in range(2):
                self.assertEqual(await store.begin_attempt(run, owner, "a"), 1)
                self.assertEqual(await store.append(run, owner, row), 1)
            meta, rows, _ = await store.snapshot(run)
            self.assertEqual(meta["attempted"], "1")
            self.assertEqual(rows, [row])
            for suffix in ("", ":rows", ":attempts"):
                ttl = await redis.ttl("runs:" + run + suffix)
                self.assertTrue(0 < ttl <= RETENTION)
            # Move just this fixture's deadline into the past. A live owner
            # cannot renew its lease beyond that deadline or append afterward.
            await redis.hset("runs:" + run, "deadline", 1)
            await store.renew(run, owner)
            self.assertEqual(await store.begin_attempt(run, owner, "b"), 0)
            self.assertEqual(await store.finish(run, owner, "completed"), 0)
            self.assertIsNone(await redis.zscore(ACTIVE, run))
            meta, rows, _ = await store.snapshot(run)
            self.assertEqual(meta["status"], "failed")
            self.assertEqual(rows, [row])


if __name__ == "__main__":
    unittest.main()
