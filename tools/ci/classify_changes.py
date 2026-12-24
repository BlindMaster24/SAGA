#!/usr/bin/env python3
"""Decide whether a push/PR needs the expensive native client builds."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

NON_CLIENT_PREFIXES = (
    "docs/",
    ".github/",
    ".opencode/",
    ".claude/",
    "tasks/",
    "tools/",
)
NON_CLIENT_FILES = {
    "README.md",
    "README-RU.md",
    "AGENTS.md",
    "REVIEW.md",
    ".gitignore",
    ".clang-tidy",
}


def needs_client_build(paths: list[str]) -> bool:
    if not paths:
        return True
    for raw in paths:
        path = raw.strip().replace("\\", "/")
        while path.startswith("./"):
            path = path[2:]
        if not path:
            continue
        if path in NON_CLIENT_FILES or any(path.startswith(prefix) for prefix in NON_CLIENT_PREFIXES):
            continue
        return True
    return False


def git_output(args: list[str], check: bool = True) -> str:
    proc = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout if proc.returncode == 0 else ""


def ensure_commit(base: str, head: str) -> bool:
    if not base or not head or set(base) == {"0"}:
        return False
    if subprocess.run(["git", "cat-file", "-e", f"{base}^{{commit}}"], capture_output=True).returncode != 0:
        subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", base], capture_output=True, text=True)
    return subprocess.run(["git", "cat-file", "-e", f"{base}^{{commit}}"], capture_output=True).returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-name", required=True)
    parser.add_argument("--base-sha", default="")
    parser.add_argument("--head-sha", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    build = True
    reason = ""
    changed: list[str] = []
    if args.event_name in {"push", "pull_request"}:
        if ensure_commit(args.base_sha, args.head_sha):
            out = git_output(["diff", "--name-only", args.base_sha, args.head_sha], check=False)
            changed = [line.strip() for line in out.splitlines() if line.strip()]
            build = needs_client_build(changed)
            reason = "client paths changed" if build else "only docs/CI/agent/tooling paths changed"
        else:
            reason = "base commit unavailable; conservatively building client"
    else:
        reason = "manual/non-push event builds selected platforms"
    print(f"[classify-changes] client-build={str(build).lower()} reason={reason} files={len(changed)}")
    for name in changed[:60]:
        print(f"  {name}")
    if len(changed) > 60:
        print(f"  ... {len(changed) - 60} more")
    output = Path(__import__("os").environ.get("GITHUB_OUTPUT", "")) if __import__("os").environ.get("GITHUB_OUTPUT") else None
    if output and not args.dry_run:
        with output.open("a", encoding="utf-8") as stream:
            stream.write(f"client-build={str(build).lower()}\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"[classify-changes] {exc}", file=sys.stderr)
        raise SystemExit(1)
