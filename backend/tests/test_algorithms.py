"""Run inside a backend container with its real Redis connection."""
import math
import os
import time
import unittest
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from unittest.mock import patch
from uuid import uuid4

from redis import Redis

from app.limiting.engine import CLOCK, algorithm_source, policies


class WindowModel:
    def __init__(self, algorithm, limit, seconds):
        self.algorithm = algorithm
        self.limit = limit
        self.window = seconds * 1000
        self.admissions = deque()

    def decide(self, now):
        start = now // self.window * self.window
        while self.admissions:
            first = self.admissions[0]
            expired = first < start if self.algorithm == "fixed-window" else first + self.window <= now
            if not expired:
                break
            self.admissions.popleft()
        allowed = len(self.admissions) < self.limit
        if allowed:
            self.admissions.append(now)
        reset = (start if self.algorithm == "fixed-window" else self.admissions[0]) + self.window
        return [int(allowed), self.limit - len(self.admissions), reset, now]


class BucketModel:
    def __init__(self, capacity, rate):
        self.capacity = capacity
        self.rate = Fraction(rate, 1_000_000)  # tokens per millisecond
        self.tokens = Fraction(capacity)
        self.previous = None

    def decide(self, now):
        if self.previous is not None:
            self.tokens = min(self.capacity, self.tokens + (now - self.previous) * self.rate)
        self.previous = now
        allowed = self.tokens >= 1
        self.tokens -= int(allowed)
        whole = int(self.tokens)
        next_time = now + math.ceil((whole + 1 - self.tokens) / self.rate)
        return [int(allowed), whole, next_time, now]


class Algorithms(unittest.TestCase):
    def setUp(self):
        self.redis = Redis.from_url(os.environ["REDIS_URL"])
        self.addCleanup(self.redis.close)

    def test_identical_timestamps_boundaries_and_recovery(self):
        # Keep synthetic time ahead of Redis wall time so absolute TTLs cannot
        # expire between steps. Only the test replaces the clock prelude.
        seconds, _ = self.redis.time()
        start = (seconds + 10) * 1000
        for name, parameter in (("fixed-window", 1), ("sliding-window", 1), ("token-bucket", 2500)):
            with self.subTest(name=name):
                model = BucketModel(3, parameter) if name == "token-bucket" else WindowModel(name, 3, parameter)
                script = self.redis.register_script("local now = tonumber(ARGV[4])\n" + algorithm_source(name))
                key = uuid4().hex
                for offset in (0, 0, 200, 200, 399, 400, 401, 999, 1000, 1000, 1000, 1199, 1200, 9000, 9000):
                    now = start + offset
                    actual = script(keys=[key], args=[3, parameter, uuid4().hex, now])
                    self.assertEqual(actual, model.decide(now), (name, offset))
                self.assertGreater(self.redis.pttl(key), 0)

    def test_concurrent_decisions_match_redis_order(self):
        for name, parameter in (("fixed-window", 60), ("sliding-window", 60), ("token-bucket", 1750)):
            with self.subTest(name=name):
                model = BucketModel(10, parameter) if name == "token-bucket" else WindowModel(name, 10, parameter)
                # Allocate order and compute the production decision in the
                # same Lua invocation. No tracing keys exist in the HTTP path.
                source = CLOCK + "local function decide()\n" + algorithm_source(name) + """
end
local decision = decide()
local sequence = redis.call('INCR', KEYS[2])
redis.call('EXPIRE', KEYS[2], 60)
return {sequence, decision}
"""
                script = self.redis.register_script(source)
                key = uuid4().hex

                def request(_):
                    return script(keys=[key, key + ":seq"], args=[10, parameter, uuid4().hex])

                with ThreadPoolExecutor(max_workers=16) as pool:
                    results = sorted(pool.map(request, range(100)))
                for expected_sequence, (sequence, decision) in enumerate(results, 1):
                    self.assertEqual(sequence, expected_sequence)
                    self.assertEqual(decision, model.decide(decision[3]))

    def test_idle_keys_expire_and_full_allowance_returns(self):
        for name, parameter in (("sliding-window", 1), ("token-bucket", 2000)):
            with self.subTest(name=name):
                script = self.redis.register_script(CLOCK + algorithm_source(name))
                key = uuid4().hex

                def decide():
                    return script(keys=[key], args=[2, parameter, uuid4().hex])

                self.assertEqual(decide()[:2], [1, 1])
                self.assertEqual(decide()[:2], [1, 0])
                self.assertEqual(decide()[:2], [0, 0])
                deadline = time.monotonic() + 3
                while self.redis.exists(key) and time.monotonic() < deadline:
                    time.sleep(0.025)
                self.assertFalse(self.redis.exists(key))
                self.assertEqual(decide()[:2], [1, 1])

    def test_invalid_configuration(self):
        for name, value in (("SLIDING_WINDOW_LIMIT", "1.5"), ("FIXED_WINDOW_SECONDS", "0"),
                            ("TOKEN_BUCKET_CAPACITY", "-1"), ("TOKEN_BUCKET_REFILL_RATE", "0.0001"),
                            ("TOKEN_BUCKET_REFILL_RATE", "NaN")):
            with self.subTest(name=name, value=value), patch.dict(os.environ, {name: value}):
                with self.assertRaisesRegex(ValueError, name):
                    policies()


if __name__ == "__main__":
    unittest.main()
