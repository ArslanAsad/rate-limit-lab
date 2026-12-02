"""HTTP integration tests against the local two-worker Compose stack."""
import json
import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from uuid import uuid4


def api(method, path, body=None, worker="A", headers=None):
    port = int(os.getenv(f"WORKER_{worker}_PORT", 8101 if worker == "A" else 8102))
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, body=json.dumps(body) if body is not None else None,
                     headers={"Content-Type": "application/json", **(headers or {})})
        response = conn.getresponse()
        raw = response.read()
        return response.status, json.loads(raw) if raw else None, response.headers
    finally:
        conn.close()


class RunTests(unittest.TestCase):
    def launch(self, body, worker="A"):
        for _ in range(4):
            status, run, headers = api("POST", "/api/tests", body, worker)
            if status != 429:
                self.assertEqual(status, 202, run)
                return run
            time.sleep(int(headers["Retry-After"]) + 0.05)
        self.fail("No capacity after waiting for cooldown")

    def result(self, run, until, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status, data, _ = api("GET", run["status_url"], worker="B")
            self.assertEqual(status, 200)
            if until(data):
                return data
            time.sleep(0.15)
        self.fail(f"Timed out waiting for run: {data}")

    def complete(self, run, timeout=5):
        result = self.result(run, lambda r: r["status"] in {"completed", "failed"}, timeout)
        self.assertEqual(result["status"], "completed", result["reason"])
        rows = []
        while len(rows) < result["planned"]:
            code, page, _ = api("GET", run["requests_url"] + f"?limit=7&cursor={len(rows)}", worker="B")
            self.assertEqual(code, 200)
            self.assertTrue(page["records"])
            rows.extend(page["records"])
            self.assertEqual(len(rows), page["next_cursor"])
        self.assertEqual(len({r["request_id"] for r in rows}), result["planned"])
        self.assertEqual(result["attempted"], len(rows))
        self.assertEqual(result["recorded"], len(rows))
        metrics = result["metrics"]
        self.assertEqual(metrics["errors"], 0)
        self.assertEqual(metrics["allowed"], sum(r["status"] == 200 for r in rows))
        self.assertEqual(metrics["rejected"], sum(r["status"] == 429 for r in rows))
        latencies = [r["latency_ms"] for r in rows]
        self.assertAlmostEqual(metrics["average_latency_ms"], sum(latencies) / len(rows))
        self.assertEqual(metrics["min_latency_ms"], min(latencies))
        self.assertEqual(metrics["max_latency_ms"], max(latencies))
        self.assertEqual(metrics["success_rate"], metrics["allowed"] / len(rows))
        self.assertEqual(metrics["rejection_rate"], metrics["rejected"] / len(rows))
        self.assertAlmostEqual(metrics["requests_per_second"], len(rows) * 1000 / (result["ended_ms"] - result["started_ms"]))
        for r in rows:
            self.assertEqual(r["method"], "POST")
            self.assertEqual(r["endpoint"], "/api/ratelimited/" + result["config"]["algorithm"])
            self.assertGreaterEqual(r["latency_ms"], 0)
            body = json.loads(r["body"])
            if r["status"] == 429:
                self.assertEqual(body["detail"]["retry_after"], int(r["headers"]["retry-after"]))
            else:
                self.assertTrue(body["allowed"])
        return result, rows

    def test_all_presets_and_progress(self):
        _, scenarios, _ = api("GET", "/api/scenarios")
        self.assertEqual({s["id"] for s in scenarios}, {"basic", "burst", "rolling", "distributed"})
        rolling = self.launch({"scenario_id": "rolling"})
        self.addCleanup(api, "DELETE", rolling["status_url"])
        self.result(rolling, lambda r: r["status"] == "running" and 0 < r["recorded"] < r["planned"])
        for name in ("basic", "burst", "distributed"):
            run = self.launch({"scenario_id": name}, worker="B")
            result, rows = self.complete(run)
            self.assertEqual(result["scenario_id"], name)
            self.assertGreaterEqual(result["metrics"]["allowed"], 10)
            self.assertGreater(result["metrics"]["rejected"], 0)
            self.assertEqual(len({r["client_id"] for r in rows}), 5 if name == "distributed" else 1)
        result, rows = self.complete(rolling, timeout=80)
        self.assertGreater(result["metrics"]["allowed"], 10)
        self.assertGreater(result["metrics"]["rejected"], 0)
        self.assertGreaterEqual(max(r["timestamp_ms"] for r in rows) - min(r["timestamp_ms"] for r in rows), 60000)

    def test_custom_per_client_policy(self):
        run = self.launch({"config": {"algorithm": "token-bucket", "capacity": 2, "refill_rate": "0.01",
                                     "clients": 3, "requests_per_client": 5, "concurrency": 9}})
        result, rows = self.complete(run)
        self.assertEqual(result["metrics"]["allowed"], 6)
        self.assertTrue(all(r["headers"]["x-ratelimit-limit"] == "2" for r in rows))

    def test_admission_cancel_and_reuse(self):
        first = self.launch({"scenario_id": "rolling"})
        self.addCleanup(api, "DELETE", first["status_url"])
        status, _, _ = api("POST", "/api/tests", {"scenario_id": "rolling"})
        self.assertEqual(status, 429)
        self.result(first, lambda r: r["recorded"] > 0)
        time.sleep(1.05)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda w: api("POST", "/api/tests", {"scenario_id": "rolling"}, w), "AB"))
        self.assertEqual(sorted(r[0] for r in replies), [202, 429])
        second = next(r[1] for r in replies if r[0] == 202)
        self.addCleanup(api, "DELETE", second["status_url"])
        time.sleep(1.05)
        self.assertEqual(api("POST", "/api/tests", {"scenario_id": "basic"})[0], 429)
        self.assertEqual(api("POST", "/api/ratelimited/sliding-window", headers={
            "X-Run-Id": first["run_id"], "X-Client-Id": "client-1"})[0], 403)
        self.assertEqual(api("DELETE", first["status_url"], worker="B")[0], 204)
        partial = self.result(first, lambda r: r["status"] == "cancelled")
        self.assertTrue(0 < partial["recorded"] < partial["planned"])
        self.complete(self.launch({"scenario_id": "basic"}))
        self.assertEqual(api("GET", first["status_url"])[1]["recorded"], partial["recorded"])

    def test_invalid_configs_and_unknown_runs(self):
        for config in ({"url": "https://example.com"}, {"concurrency": 31},
                       {"clients": 50, "requests_per_client": 11}, {"interval_ms": 60000}):
            self.assertEqual(api("POST", "/api/tests", {"config": {"algorithm": "token-bucket", **config}})[0], 422)
        self.assertEqual(api("POST", "/api/tests", {"scenario_id": "missing"})[0], 422)
        self.assertEqual(api("POST", "/api/tests", {"padding": "x" * 8300})[0], 413)
        self.assertEqual(api("GET", "/api/tests/" + str(uuid4()))[0], 404)


if __name__ == "__main__":
    unittest.main()
