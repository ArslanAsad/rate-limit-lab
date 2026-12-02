"""Black-box integration checks against the two local Compose worker ports."""
import json
import os
import threading
import time
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from uuid import uuid4


def call(worker, run_id, barrier=None, algorithm="fixed-window", client="shared"):
    default_port = 8101 if worker == "A" else 8102
    port = int(os.getenv(f"WORKER_{worker}_PORT", default_port))
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        if barrier is not None:
            barrier.wait(timeout=10)
        connection.request(
            "POST", f"/api/ratelimited/{algorithm}",
            headers={"X-Run-Id": run_id, "X-Client-Id": client},
        )
        with connection.getresponse() as response:
            return response.status, response.headers, json.load(response)
    finally:
        connection.close()


class WorkerTests(unittest.TestCase):
    def test_rolling_and_bucket_share_state_across_workers(self):
        run = str(uuid4())
        for name in ("sliding-window", "token-bucket"):
            with self.subTest(name=name):
                barrier = threading.Barrier(100)
                with ThreadPoolExecutor(max_workers=100) as pool:
                    started = time.monotonic()
                    futures = [pool.submit(call, "AB"[i % 2], run, barrier, name)
                               for i in range(100)]
                    rows = [future.result() for future in futures]
                    elapsed = time.monotonic() - started
                admitted = 0
                for status, headers, body in rows:
                    self.assertEqual(headers["X-RateLimit-Limit"], "10")
                    self.assertGreater(int(headers["X-RateLimit-Reset"]), 0)
                    remaining = int(headers["X-RateLimit-Remaining"])
                    if status == 200:
                        admitted += 1
                        self.assertIs(body["allowed"], True)
                        self.assertTrue(0 <= remaining < 10)
                        self.assertNotIn("Retry-After", headers)
                    else:
                        self.assertEqual(status, 429)
                        self.assertEqual(remaining, 0)
                        retry = int(headers["Retry-After"])
                        self.assertEqual(retry, body["detail"]["retry_after"])
                        self.assertTrue(1 <= retry <= (1 if name == "token-bucket" else 60))
                # A slow runner can earn tokens during the burst.
                upper = 10 + int(elapsed + 0.001) if name == "token-bucket" else 10
                self.assertTrue(10 <= admitted <= upper, (admitted, elapsed))
                for run_id, client in ((run, "independent"), (str(uuid4()), "shared")):
                    status, headers, _ = call("B", run_id, algorithm=name, client=client)
                    self.assertEqual(status, 200)
                    self.assertEqual(headers["X-RateLimit-Remaining"], "9")

    def test_shared_allowance_and_run_isolation(self):
        # Each worker receives 50 requests for each run. Interleave both runs
        # on the same client ID to expose accidental sharing between runs.
        for attempt in range(2):
            runs = [str(uuid4()), str(uuid4())]
            calls = [(worker, run) for _ in range(50)
                     for worker in ("A", "B") for run in runs]
            barrier = threading.Barrier(len(calls))
            with ThreadPoolExecutor(max_workers=len(calls)) as pool:
                pending = [(run, pool.submit(call, worker, run, barrier))
                           for worker, run in calls]
                results = [(run, future.result()) for run, future in pending]
            resets = {headers["X-RateLimit-Reset"] for _, (_, headers, _) in results}
            if len(resets) != 1 and attempt == 0:
                continue  # Legitimate rollover. Repeat with fresh run IDs.
            self.assertEqual(len(resets), 1)
            self.assertGreater(int(resets.pop()), 0)
            for run in runs:
                rows = [row for run_id, row in results if run_id == run]
                self.assertEqual(Counter(row[0] for row in rows), {200: 10, 429: 90})
                admitted = []
                for status, headers, body in rows:
                    self.assertEqual(headers["X-RateLimit-Limit"], "10")
                    remaining = int(headers["X-RateLimit-Remaining"])
                    if status == 200:
                        self.assertIs(body["allowed"], True)
                        admitted.append(remaining)
                        self.assertNotIn("Retry-After", headers)
                    else:
                        self.assertIs(body["detail"]["allowed"], False)
                        self.assertEqual(remaining, 0)
                        self.assertEqual(int(headers["Retry-After"]), body["detail"]["retry_after"])
                        self.assertTrue(1 <= body["detail"]["retry_after"] <= 60)
                self.assertEqual(sorted(admitted), list(range(10)))
            break


if __name__ == "__main__":
    unittest.main()
