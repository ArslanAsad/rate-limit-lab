"""Fault injection uses disposable owner containers on the local Compose network."""
import os
import subprocess
import time
import unittest
from unittest.mock import patch

from test_runs import api


class RecoveryTests(unittest.TestCase):
    def owner(self, *options):
        container = subprocess.check_output(
            ["docker", "compose", "run", "-d", "--no-deps", "-p", "127.0.0.1::8000",
             *options, "worker-a"], text=True).strip().splitlines()[-1]
        self.addCleanup(subprocess.run, ["docker", "rm", "-f", container], capture_output=True)
        address = subprocess.check_output(["docker", "port", container, "8000/tcp"], text=True)
        override = patch.dict(os.environ, {"WORKER_OWNER_PORT": address.strip().split(":")[-1]})
        override.start()
        self.addCleanup(override.stop)
        for _ in range(50):
            try:
                if api("GET", "/health", worker="OWNER")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.1)
        else:
            self.fail("Disposable worker did not become ready")
        return container

    def launch(self, worker, scenario):
        for _ in range(3):
            status, run, headers = api("POST", "/api/tests", {"scenario_id": scenario}, worker)
            if status != 429:
                self.assertEqual(status, 202)
                self.addCleanup(api, "DELETE", run["status_url"])
                return run["status_url"]
            time.sleep(int(headers["Retry-After"]) + 0.1)
        self.fail("Run admission failed")

    def wait_for(self, path, predicate):
        for _ in range(80):
            status, result, _ = api("GET", path, worker="B")
            self.assertEqual(status, 200)
            if predicate(result):
                return result
            time.sleep(0.2)
        self.fail(f"Run condition timed out: {result}")

    def test_owner_loss_releases_occupied_slot(self):
        owner = self.owner()
        interrupted = self.launch("OWNER", "rolling")
        self.wait_for(interrupted, lambda r: r["recorded"] > 0)
        self.launch("A", "rolling")  # Occupy the other slot throughout recovery.
        subprocess.run(["docker", "kill", owner], check=True, capture_output=True)
        partial = self.wait_for(interrupted, lambda r: r["status"] == "failed")
        self.assertIn("owner", partial["reason"])
        self.assertTrue(0 < partial["recorded"] < partial["planned"])
        next_run = self.launch("B", "basic")
        self.wait_for(next_run, lambda r: r["status"] == "completed")

    def test_transport_failures_are_inspectable(self):
        self.owner("-e", "GENERATOR_ORIGINS=http://127.0.0.1:1")
        path = self.launch("OWNER", "basic")
        data = self.wait_for(path, lambda r: r["status"] == "failed")
        self.assertEqual(data["metrics"]["errors"], data["planned"])
        self.assertEqual(data["metrics"]["rejected"], 0)
        self.assertIsNone(data["metrics"]["average_latency_ms"])
        _, page, _ = api("GET", path + "/requests", worker="B")
        self.assertEqual(len(page["records"]), data["planned"])
        for record in page["records"]:
            self.assertIsNone(record["status"])
            self.assertIsNone(record["body"])
            self.assertEqual(record["error"], "ConnectError")


if __name__ == "__main__":
    unittest.main()
