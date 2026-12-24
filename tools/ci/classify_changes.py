#!/usr/bin/env python3
"""Derive the native build scope from the repository's CMake graph, without subprocesses or path lists."""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

VARIABLE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")
TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([^\s()]+)')
DOCUMENT_EXTENSIONS = {".md", ".rst", ".txt"}


def strip_comments(text: str) -> str:
    lines = []
    for line in text.splitlines():
        out = ""
        quoted = False
        escaped = False
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == '"' and not escaped:
                quoted = not quoted
            if ch == "#" and not quoted:
                break
            out += ch
            escaped = ch == "\\" and not escaped
            if ch != "\\":
                escaped = False
            i += 1
        lines.append(out)
    return "\n".join(lines)


def parse_commands(text: str) -> list[tuple[str, str]]:
    text = strip_comments(text)
    result: list[tuple[str, str]] = []
    i = 0
    n = len(text)
    while i < n:
        if not (text[i].isalpha() or text[i] == "_"):
            i += 1
            continue
        j = i + 1
        while j < n and (text[j].isalnum() or text[j] in "_-"):
            j += 1
        k = j
        while k < n and text[k] in " \t\r\n":
            k += 1
        if k >= n or text[k] != "(":
            i = j
            continue
        depth = 1
        q = k + 1
        quoted = False
        escaped = False
        while q < n and depth:
            ch = text[q]
            if ch == '"' and not escaped:
                quoted = not quoted
            elif not quoted and ch == "(":
                depth += 1
            elif not quoted and ch == ")":
                depth -= 1
                if depth == 0:
                    break
            escaped = ch == "\\" and not escaped
            if ch != "\\":
                escaped = False
            q += 1
        result.append((text[i:j].lower(), text[k + 1:q]))
        i = q + 1
    return result


def tokenize(args: str) -> list[str]:
    tokens: list[str] = []
    for match in TOKEN.finditer(args):
        token = match.group(1) if match.group(1) is not None else match.group(2)
        if token is not None:
            tokens.append(token.replace('\\"', '"').replace("\\\\", "\\"))
    return tokens


def expand(text: str, variables: dict[str, str], cmake_dir: Path, repo_root: Path) -> str | None:
    if "${" not in text:
        return text
    local = dict(variables)
    local.setdefault("CMAKE_SOURCE_DIR", str(repo_root))
    local.setdefault("PROJECT_SOURCE_DIR", str(repo_root))
    local["CMAKE_CURRENT_SOURCE_DIR"] = str(cmake_dir)
    local["CMAKE_CURRENT_LIST_DIR"] = str(cmake_dir)
    for _ in range(4):
        missing = False

        def replace(match: re.Match[str]) -> str:
            nonlocal missing
            name = match.group(1)
            if name in local:
                return local[name]
            missing = True
            return match.group(0)

        updated = VARIABLE.sub(replace, text)
        if updated == text:
            return None if missing else updated
        text = updated
    return None if VARIABLE.search(text) else text


def normalize_path(repo_root: Path, cmake_dir: Path, raw: str) -> str | None:
    cleaned = raw.strip().replace("\\", "/")
    if not cleaned or cleaned.startswith("-") or ";" in cleaned or any(c in cleaned for c in ("$", "<", ">", "@")):
        return None
    absolute = cleaned.startswith("/") or (len(cleaned) > 2 and cleaned[1] == ":" and cleaned[2] == "/")
    if absolute:
        candidate = os.path.normpath(cleaned)
    else:
        candidate = os.path.normpath(os.path.join(cmake_dir.as_posix(), cleaned))
    root = repo_root.as_posix().rstrip("/")
    candidate = candidate.replace("\\", "/")
    if candidate == root:
        return ""
    prefix = root + "/"
    if not candidate.startswith(prefix):
        return None
    return candidate[len(prefix):]


@dataclass
class BuildScope:
    repo_root: Path
    directories: set[str] = field(default_factory=set)
    files: set[str] = field(default_factory=set)
    globs: set[str] = field(default_factory=set)
    graph_files: set[str] = field(default_factory=set)
    trusted: bool = True

    def matches(self, relative: str) -> tuple[bool, str]:
        path = relative.strip().replace("\\", "/")
        while path.startswith("./"):
            path = path[2:]
        if not path:
            return True, "empty path"
        if not self.trusted:
            return True, "build graph unavailable"
        if path in self.files or path in self.graph_files:
            return True, "referenced build input"
        for directory in sorted(self.directories):
            prefix = directory.rstrip("/") + "/"
            if path == directory or path.startswith(prefix):
                return True, f"inside native build root {directory}"
        for pattern in sorted(self.globs):
            if fnmatch.fnmatchcase(path, pattern):
                return True, f"matches CMake glob {pattern}"
        if "/" not in path and Path(path).suffix.lower() in DOCUMENT_EXTENSIONS:
            return False, "root documentation file"
        if "/" in path:
            return False, "outside native build graph"
        return True, "unreferenced root file; conservative build"


def discover_build_scope(repo_root: Path) -> BuildScope:
    repo_root = repo_root.resolve()
    scope = BuildScope(repo_root=repo_root)
    entry = repo_root / "CMakeLists.txt"
    if not entry.is_file():
        scope.trusted = False
        return scope
    variables: dict[str, str] = {}
    cache: dict[Path, list[tuple[str, str]]] = {}

    def commands(path: Path) -> list[tuple[str, str]]:
        if path not in cache:
            try:
                cache[path] = parse_commands(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                cache[path] = []
        return cache[path]

    def is_under_root(rel: str) -> bool:
        return any(rel == r or rel.startswith(r.rstrip("/") + "/") for r in roots)

    queue: list[Path] = [entry]
    seen_cmake: set[Path] = set()
    roots: set[str] = set()
    queued: set[Path] = {entry}
    while queue:
        file = queue.pop(0)
        if file in seen_cmake or not file.is_file():
            continue
        seen_cmake.add(file)
        for name, args in commands(file):
            tokens = tokenize(args)
            if name == "set" and len(tokens) >= 2:
                expanded = expand(" ".join(tokens[1:]), variables, file.parent, repo_root)
                if expanded is not None:
                    variables[tokens[0]] = expanded
            elif name == "get_filename_component" and len(tokens) >= 2:
                expanded = expand(tokens[1], variables, file.parent, repo_root)
                if expanded is not None:
                    normalized = normalize_path(repo_root, file.parent, expanded)
                    if normalized:
                        variables[tokens[0]] = str(repo_root / normalized)
            elif name == "add_subdirectory" and tokens:
                expanded = expand(tokens[0], variables, file.parent, repo_root)
                if expanded is None:
                    continue
                resolved = normalize_path(repo_root, file.parent, expanded)
                normalized = resolved.rstrip("/") if resolved else ""
                if not normalized or is_under_root(normalized):
                    continue
                roots.add(normalized)
                target = repo_root / normalized
                if target.is_dir():
                    for base, dirs, names in os.walk(target):
                        if ".git" in dirs:
                            dirs.remove(".git")
                        base_path = Path(base)
                        for child_name in names:
                            if child_name == "CMakeLists.txt" or child_name.endswith(".cmake"):
                                child = base_path / child_name
                                if child not in queued:
                                    queued.add(child)
                                    queue.append(child)
                elif target.is_file() and target not in queued:
                    queued.add(target)
                    queue.append(target)
    scope.directories.update(roots)
    scope.graph_files.add(entry.relative_to(repo_root).as_posix())
    for file in seen_cmake:
        rel = file.relative_to(repo_root).as_posix()
        scope.graph_files.add(rel)
        for name, args in commands(file):
            if name in {"if", "elseif", "foreach", "while", "function", "macro"}:
                continue
            for token in tokenize(args):
                if "${" not in token and "/" not in token and "." not in token and not token.startswith(".."):
                    continue
                expanded = expand(token, variables, file.parent, repo_root)
                if expanded is None:
                    continue
                expanded = expanded.strip()
                if not expanded or any(ch.isspace() for ch in expanded) or ";" in expanded:
                    continue
                if any(ch in expanded for ch in "*?["):
                    rel = normalize_path(repo_root, file.parent, expanded)
                    if rel:
                        scope.globs.add(rel)
                    continue
                rel = normalize_path(repo_root, file.parent, expanded)
                if rel is None or rel == "":
                    continue
                try:
                    is_dir = (repo_root / rel).is_dir()
                except OSError:
                    is_dir = False
                if is_dir:
                    scope.directories.add(rel)
                    continue
                scope.files.add(rel)
                parent = Path(rel).parent.as_posix()
                if parent not in {".", ""}:
                    scope.directories.add(parent)
    for child in repo_root.iterdir():
        if not child.is_file() or child.name == ".git":
            continue
        try:
            data = child.read_text(encoding="utf-8", errors="ignore")[:20000]
        except OSError:
            continue
        if "[submodule " in data:
            scope.files.add(child.name)
            for line in data.splitlines():
                match = re.match(r"\s*path\s*=\s*(.+?)\s*$", line)
                if match:
                    rel = match.group(1).replace("\\", "/").strip("/")
                    if rel:
                        scope.directories.add(rel)
    return scope


def classify(changed: list[str], repo_root: Path, force_build: bool = False) -> tuple[bool, list[tuple[str, str, bool]]]:
    scope = discover_build_scope(repo_root)
    details: list[tuple[str, str, bool]] = []
    build = force_build
    for raw in changed:
        path = raw.strip().replace("\\", "/")
        if not path:
            continue
        if force_build:
            details.append((path, "forced build", True))
            continue
        matched, reason = scope.matches(path)
        details.append((path, reason, matched))
        build = build or matched
    if not changed:
        build = True
        details.append(("", "no changed paths; conservative build", True))
    return build, details


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--force-build", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    changed = [] if args.force_build or sys.stdin.isatty() else [line.strip() for line in sys.stdin.read().splitlines() if line.strip()]
    build, details = classify(changed, Path(args.repo_root), args.force_build)
    print(f"[classify-changes] client-build={str(build).lower()} changed={len(details)}")
    for path, reason, matched in details[:80]:
        print(f"  {'BUILD' if matched else 'SKIP '} {path or '(none)'}: {reason}")
    if len(details) > 80:
        print(f"  ... {len(details) - 80} more")
    output = os.environ.get("GITHUB_OUTPUT")
    if output and not args.dry_run:
        with Path(output).open("a", encoding="utf-8") as stream:
            stream.write(f"client-build={str(build).lower()}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
