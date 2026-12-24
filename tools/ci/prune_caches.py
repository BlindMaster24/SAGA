#!/usr/bin/env python3
"""Prune stale GitHub Actions caches for SAGA without touching active ones."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from typing import Any


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def format_gib(value: int) -> str:
    return f"{value / (1024 ** 3):.2f} GiB"


def select_caches(
    caches: list[dict[str, Any]],
    *,
    now: datetime | None = None,
    keep_windows: int = 1,
    keep_buildx: int = 1,
    keep_ccache: int = 2,
    ccache_max_age_days: int = 14,
    keep_macos: int = 1,
    branch_max_age_days: int = 7,
) -> tuple[list[dict[str, Any]], list[tuple[dict[str, Any], str]]]:
    now = now or datetime.now(timezone.utc)
    keep: list[dict[str, Any]] = []
    delete: list[tuple[dict[str, Any], str]] = []

    def newest_first(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(items, key=lambda c: (parse_time(c["createdAt"]), int(c["id"])), reverse=True)

    def apply_limit(items: list[dict[str, Any]], limit: int, reason: str) -> None:
        ordered = newest_first(items)
        keep.extend(ordered[:limit])
        delete.extend((c, reason) for c in ordered[limit:])

    dev = [c for c in caches if c.get("ref") == "refs/heads/dev"]
    other = [c for c in caches if c.get("ref") != "refs/heads/dev"]
    cutoff = now - timedelta(days=branch_max_age_days)
    recent_other: list[dict[str, Any]] = []
    for cache in other:
        if parse_time(cache["createdAt"]) < cutoff:
            delete.append((cache, f"non-dev cache older than {branch_max_age_days} days"))
        else:
            keep.append(cache)

    def in_group(prefix: str) -> list[dict[str, Any]]:
        return [c for c in dev if str(c.get("key", "")).startswith(prefix)]

    apply_limit(in_group("windows-x64-libraries-v2-"), keep_windows, "superseded Windows libraries cache")
    apply_limit(in_group("windows-x64-third-party-"), keep_windows, "superseded Windows third-party cache")
    apply_limit(in_group("linux-x64-buildx-"), keep_buildx, "superseded Linux Docker cache")
    apply_limit(in_group("macos-arm64-libraries-v3-"), keep_macos, "superseded macOS libraries cache")

    ccache = in_group("linux-x64-ccache-v1-")
    ccache_cutoff = now - timedelta(days=ccache_max_age_days)
    fresh_ccache = [c for c in ccache if parse_time(c["createdAt"]) >= ccache_cutoff]
    for cache in ccache:
        if cache not in fresh_ccache:
            delete.append((cache, f"Linux compiler cache older than {ccache_max_age_days} days"))
    apply_limit(fresh_ccache, keep_ccache, "extra Linux compiler cache period")

    grouped = {
        "windows-x64-libraries-v2-", "windows-x64-third-party-", "linux-x64-buildx-",
        "macos-arm64-libraries-v3-", "linux-x64-ccache-v1-",
    }
    for cache in dev:
        if not any(str(cache.get("key", "")).startswith(p) for p in grouped):
            keep.append(cache)
    return keep, delete


def gh_json(args: list[str]) -> Any:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"gh {' '.join(args)} failed")
    return json.loads(proc.stdout or "null")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="BlindMaster24/SAGA")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keep-windows", type=int, default=1)
    parser.add_argument("--keep-buildx", type=int, default=1)
    parser.add_argument("--keep-ccache", type=int, default=2)
    parser.add_argument("--ccache-max-age-days", type=int, default=14)
    parser.add_argument("--keep-macos", type=int, default=1)
    parser.add_argument("--branch-max-age-days", type=int, default=7)
    args = parser.parse_args(argv)
    try:
        caches = gh_json(["cache", "list", "--repo", args.repo, "--limit", "1000", "--json", "id,key,ref,sizeInBytes,createdAt,lastAccessedAt"])
        keep, delete = select_caches(
            caches, keep_windows=args.keep_windows, keep_buildx=args.keep_buildx,
            keep_ccache=args.keep_ccache, ccache_max_age_days=args.ccache_max_age_days,
            keep_macos=args.keep_macos, branch_max_age_days=args.branch_max_age_days,
        )
        before = sum(int(c.get("sizeInBytes", 0)) for c in caches)
        removed = sum(int(c.get("sizeInBytes", 0)) for c, _ in delete)
        print(f"[cache-prune] total={format_gib(before)} keep={len(keep)} delete={len(delete)} reclaim={format_gib(removed)}")
        failed = 0
        for cache, reason in delete:
            print(f"[cache-prune] {'would delete' if args.dry_run else 'deleting'} id={cache['id']} {format_gib(int(cache.get('sizeInBytes', 0)))} {cache.get('key')} ref={cache.get('ref')} reason={reason}")
            if args.dry_run:
                continue
            proc = subprocess.run(["gh", "cache", "delete", str(cache["id"]), "--repo", args.repo], capture_output=True, text=True, encoding="utf-8", errors="replace")
            if proc.returncode != 0:
                failed += 1
                print(f"[cache-prune] delete failed: {proc.stderr.strip()[:300]}", file=sys.stderr)
        return 1 if failed else 0
    except Exception as exc:
        print(f"[cache-prune] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
