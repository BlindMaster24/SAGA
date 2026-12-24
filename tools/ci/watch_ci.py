#!/usr/bin/env python3
"""Watch SAGA GitHub Actions runs and heal transient runner-capacity cancellations.

The script is intentionally conservative: it only auto-reruns jobs whose
annotations prove that GitHub failed to acquire a hosted runner. Real build or
test failures are saved to a log file and reported for a human/agent fix; the
script never edits code or reruns a cancelled run caused by concurrency.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from typing import Any
from urllib.parse import quote

CAPACITY_MARKERS = (
    "not acquired by Runner",
    "Due to capacity constraints",
    "jobs targeting macOS arm64 runners may experience longer queue times",
)
TERMINAL_FAILURE_CONCLUSIONS = {
    "failure",
    "timed_out",
    "startup_failure",
    "action_required",
}
PENDING_STATUSES = {"queued", "in_progress", "waiting", "pending", "requested"}


class WatchError(RuntimeError):
    pass


def is_capacity_message(message: str) -> bool:
    lowered = message.lower()
    return any(marker.lower() in lowered for marker in CAPACITY_MARKERS)


def classify_jobs(
    jobs: list[dict[str, Any]],
    annotations_by_job: dict[int, list[dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {
        "capacity_cancelled": [],
        "failed": [],
        "cancelled": [],
        "successful": [],
        "pending": [],
        "other": [],
    }
    for job in jobs:
        job_id = int(job.get("id") or job.get("databaseId") or 0)
        conclusion = str(job.get("conclusion") or "").lower()
        status = str(job.get("status") or "").lower()
        annotations = annotations_by_job.get(job_id, [])
        if conclusion in {"success", "skipped"}:
            result["successful"].append(job)
        elif conclusion in TERMINAL_FAILURE_CONCLUSIONS:
            result["failed"].append(job)
        elif conclusion == "cancelled":
            if any(is_capacity_message(str(a.get("message", ""))) for a in annotations):
                result["capacity_cancelled"].append(job)
            else:
                result["cancelled"].append(job)
        elif status in PENDING_STATUSES or not conclusion:
            result["pending"].append(job)
        else:
            result["other"].append(job)
    return result


def plan_action(
    jobs: list[dict[str, Any]],
    annotations_by_job: dict[int, list[dict[str, Any]]],
    attempt: int,
    max_attempts: int,
) -> str:
    buckets = classify_jobs(jobs, annotations_by_job)
    if buckets["pending"]:
        return "pending"
    if buckets["failed"]:
        return "report_failure"
    if buckets["cancelled"]:
        return "cancelled"
    if buckets["capacity_cancelled"]:
        return "rerun_capacity" if attempt < max_attempts else "capacity_exhausted"
    if buckets["other"]:
        return "report_failure"
    if not jobs:
        return "pending"
    return "success"


def gh_json(args: list[str]) -> Any:
    proc = subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if proc.returncode != 0:
        raise WatchError(proc.stderr.strip() or f"gh {' '.join(args)} failed ({proc.returncode})")
    try:
        return json.loads(proc.stdout or "null")
    except json.JSONDecodeError as exc:
        raise WatchError(f"invalid JSON from gh: {exc}") from exc


def gh_run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def latest_run_id(repo: str, workflow: str, branch: str) -> int | None:
    branch_q = quote(branch, safe="")
    data = gh_json([
        "api",
        f"repos/{repo}/actions/workflows/{quote(workflow, safe='')}/runs?branch={branch_q}&per_page=1",
    ])
    runs = data.get("workflow_runs", [])
    return int(runs[0]["id"]) if runs else None


def get_run(repo: str, run_id: int) -> dict[str, Any]:
    return gh_json(["api", f"repos/{repo}/actions/runs/{run_id}"])


def get_jobs(repo: str, run_id: int) -> list[dict[str, Any]]:
    data = gh_json(["api", f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100"])
    return list(data.get("jobs", []))


def get_annotations(repo: str, job_id: int) -> list[dict[str, Any]]:
    try:
        data = gh_json(["api", f"repos/{repo}/check-runs/{job_id}/annotations"])
        return list(data) if isinstance(data, list) else []
    except WatchError:
        return []


def collect_annotations(
    repo: str, jobs: list[dict[str, Any]]
) -> dict[int, list[dict[str, Any]]]:
    result: dict[int, list[dict[str, Any]]] = {}
    for job in jobs:
        conclusion = str(job.get("conclusion") or "").lower()
        if conclusion in {"success", "skipped"}:
            continue
        job_id = int(job.get("id") or 0)
        if job_id:
            result[job_id] = get_annotations(repo, job_id)
    return result


def job_names(jobs: list[dict[str, Any]]) -> str:
    return ", ".join(
        f"{job.get('name', '?')} ({job.get('status', '?')}/{job.get('conclusion') or '-'})"
        for job in jobs
    ) or "none"


def download_failed_log(repo: str, run_id: int, log_dir: str) -> str:
    from pathlib import Path

    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"run-{run_id}-failed.log"
    proc = gh_run(["run", "view", str(run_id), "--repo", repo, "--log-failed"])
    path.write_text(proc.stdout + proc.stderr, encoding="utf-8", errors="replace")
    return str(path)


def rerun_jobs(repo: str, run_id: int, jobs: list[dict[str, Any]]) -> int:
    failed = 0
    for job in jobs:
        job_id = int(job.get("id") or job.get("databaseId") or 0)
        if not job_id:
            continue
        print(f"[ci-watch] rerunning capacity-cancelled job {job.get('name')} (id={job_id})")
        proc = gh_run(["run", "rerun", str(run_id), "--repo", repo, "--job", str(job_id)])
        if proc.returncode != 0:
            failed += 1
            print(f"[ci-watch] rerun failed: {(proc.stderr or proc.stdout).strip()[:500]}")
        else:
            print(f"[ci-watch] rerun requested for {job.get('name')}")
    return failed


def print_status(run_id: int, run: dict[str, Any], jobs: list[dict[str, Any]]) -> None:
    pending = [j for j in jobs if str(j.get("status") or "").lower() in PENDING_STATUSES]
    print(
        f"[ci-watch] run {run_id} status={run.get('status')} conclusion={run.get('conclusion') or '-'} "
        f"attempt={run.get('run_attempt')} active={job_names(pending)}"
    )


def watch(args: argparse.Namespace) -> int:
    started = time.monotonic()
    run_id = args.run_id or latest_run_id(args.repo, args.workflow, args.branch)
    if not run_id:
        print("[ci-watch] no workflow run found", file=sys.stderr)
        return 4
    if args.skip_if_not_latest:
        latest = latest_run_id(args.repo, args.workflow, args.branch)
        if latest and latest != run_id:
            print(f"[ci-watch] run {run_id} is not latest ({latest}); skipping old run")
            return 0
    print(f"[ci-watch] following https://github.com/{args.repo}/actions/runs/{run_id}")
    last_summary = ""
    while True:
        if time.monotonic() - started > args.timeout:
            print(f"[ci-watch] timeout after {args.timeout}s for run {run_id}", file=sys.stderr)
            return 3
        try:
            run = get_run(args.repo, run_id)
            jobs = get_jobs(args.repo, run_id)
        except WatchError as exc:
            print(f"[ci-watch] GitHub API error: {exc}", file=sys.stderr)
            if args.heal_only:
                return 0
            time.sleep(min(args.interval, 60))
            continue
        status = str(run.get("status") or "").lower()
        if status != "completed" or any(str(j.get("status") or "").lower() in PENDING_STATUSES for j in jobs):
            summary = status + "|" + ",".join(
                f"{j.get('name')}:{j.get('status')}" for j in jobs
            )
            if summary != last_summary:
                print_status(run_id, run, jobs)
                last_summary = summary
            if args.heal_only:
                return 0
            time.sleep(args.interval)
            continue
        annotations = collect_annotations(args.repo, jobs)
        attempt = int(run.get("run_attempt") or 1)
        buckets = classify_jobs(jobs, annotations)
        action = plan_action(jobs, annotations, attempt, args.max_attempts)
        if action == "rerun_capacity":
            if not args.auto_rerun_cancelled:
                print(f"[ci-watch] capacity-cancelled jobs: {job_names(buckets['capacity_cancelled'])}")
                return 2
            failures = rerun_jobs(args.repo, run_id, buckets["capacity_cancelled"])
            if failures:
                time.sleep(max(args.interval, 15))
                current = get_run(args.repo, run_id)
                current_attempt = int(current.get("run_attempt") or 1)
                if str(current.get("status") or "").lower() != "completed" or current_attempt > attempt:
                    last_summary = ""
                    continue
                return 2
            if args.heal_only:
                return 0
            time.sleep(max(args.interval, 15))
            last_summary = ""
            continue
        if action == "success":
            print(f"[ci-watch] run {run_id} succeeded")
            return 0
        if action == "report_failure":
            path = download_failed_log(args.repo, run_id, args.log_dir)
            print(f"[ci-watch] run {run_id} has real failures: {job_names(buckets['failed'])}")
            print(f"[ci-watch] failed log saved to {path}")
            if args.heal_only:
                print("[ci-watch] not rerunning a real failure; fix the code/tests first")
                return 0
            return 2
        if action == "capacity_exhausted":
            print(
                f"[ci-watch] runner capacity cancelled {job_names(buckets['capacity_cancelled'])} "
                f"and max attempts ({args.max_attempts}) reached"
            )
            return 0 if args.heal_only else 2
        if action == "cancelled":
            print(f"[ci-watch] run {run_id} was cancelled (not a runner-capacity cancellation): {job_names(buckets['cancelled'])}")
            return 0 if args.heal_only else 1
        print(f"[ci-watch] run {run_id} ended in an unknown state; buckets={ {k: len(v) for k, v in buckets.items()} }")
        return 0 if args.heal_only else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="BlindMaster24/SAGA")
    parser.add_argument("--workflow", default="build.yml")
    parser.add_argument("--branch", default="dev")
    parser.add_argument("--run-id", type=int)
    parser.add_argument("--interval", type=int, default=30, help="poll interval in seconds")
    parser.add_argument("--timeout", type=int, default=7200, help="stop after this many seconds")
    parser.add_argument("--log-dir", default="out/ci-watch")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--auto-rerun-cancelled", action="store_true")
    parser.add_argument("--heal-only", action="store_true", help="inspect once (used by workflow_run autoheal)")
    parser.add_argument("--skip-if-not-latest", action="store_true", help="heal-only: skip if a newer run exists")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return watch(args)
    except WatchError as exc:
        print(f"[ci-watch] {exc}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
