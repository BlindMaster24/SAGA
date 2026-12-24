#!/usr/bin/env python3
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("watch_ci", ROOT / "tools" / "ci" / "watch_ci.py")
watch_ci = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(watch_ci)


def job(job_id, name, status, conclusion):
    return {"id": job_id, "name": name, "status": status, "conclusion": conclusion}


class WatchCiTests(unittest.TestCase):
    def test_capacity_markers(self):
        self.assertTrue(watch_ci.is_capacity_message("The job was not acquired by Runner of type hosted even after multiple attempts"))
        self.assertTrue(watch_ci.is_capacity_message("Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."))
        self.assertFalse(watch_ci.is_capacity_message("The process 'cmake' failed with exit code 1"))

    def test_classify_capacity_cancelled(self):
        jobs = [
            job(1, "source preflight", "completed", "success"),
            job(2, "linux-x64", "completed", "success"),
            job(3, "macos-arm64", "completed", "cancelled"),
            job(4, "windows-x64", "in_progress", None),
        ]
        annotations = {3: [{"message": "The job was not acquired by Runner of type hosted even after multiple attempts"}]}
        buckets = watch_ci.classify_jobs(jobs, annotations)
        self.assertEqual([j["name"] for j in buckets["capacity_cancelled"]], ["macos-arm64"])
        self.assertEqual(len(buckets["pending"]), 1)
        self.assertEqual(len(buckets["successful"]), 2)

    def test_plan_retries_capacity_only(self):
        jobs = [job(3, "macos-arm64", "completed", "cancelled")]
        annotations = {3: [{"message": "The job was not acquired by Runner of type hosted"}]}
        self.assertEqual(watch_ci.plan_action(jobs, annotations, 1, 3), "rerun_capacity")
        self.assertEqual(watch_ci.plan_action(jobs, annotations, 3, 3), "capacity_exhausted")
        self.assertEqual(watch_ci.plan_action(jobs, {3: []}, 1, 3), "cancelled")

    def test_plan_does_not_rerun_real_failure(self):
        jobs = [job(2, "windows-x64", "completed", "failure")]
        self.assertEqual(watch_ci.plan_action(jobs, {}, 1, 3), "report_failure")

    def test_pending_and_success(self):
        pending = [job(1, "linux", "in_progress", None)]
        self.assertEqual(watch_ci.plan_action(pending, {}, 1, 3), "pending")
        success = [job(1, "linux", "completed", "success"), job(2, "docs", "completed", "skipped")]
        self.assertEqual(watch_ci.plan_action(success, {}, 1, 3), "success")


if __name__ == "__main__":
    unittest.main(verbosity=2)
