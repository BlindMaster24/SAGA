#!/usr/bin/env python3
"""Validate and publish bundled Ayu translation packs.

The source of truth lives in Telegram/Resources/langs/ayu/<locale>.json.
Published packs are content-addressed by SHA-256 and referenced from a single
manifest, so the client can verify every download and prefer a newer revision
over a stale mirror without touching the bundled fallback.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SCHEMA = 1
CUSTOM_PREFIXES = ("ayu_", "lng_sleepy_")
PLURAL_FORMS = ("zero", "one", "two", "few", "many", "other")
MAX_PACK_SIZE = 256 * 1024
MAX_VALUE_SIZE = 8192
MAX_MANIFEST_SIZE = 64 * 1024
LOCALE_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
KEY_RE = re.compile(
    r"^(?:ayu_|lng_sleepy_)[A-Za-z0-9_]+"
    r"(?:#(?:zero|one|two|few|many|other))?$"
)


def is_custom_key(key: str) -> bool:
    return key.startswith(CUSTOM_PREFIXES)
LANG_LINE_RE = re.compile(r'^"([^"]+)"\s*=\s*"((?:\\.|[^"\\])*)"\s*;')
PLACEHOLDER_RE = re.compile(r"\{([A-Za-z0-9_]+)\}|%[0-9]+")
LEGACY_PLACEHOLDER_RE = re.compile(r"%[0-9]+\$[sd]")


class ValidationError(ValueError):
    pass


def _no_duplicate_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _unescape_lang_string(value: str) -> str:
    result = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            next_ch = value[i + 1]
            if next_ch == "n":
                result.append("\n")
            elif next_ch == '"':
                result.append('"')
            elif next_ch == "\\":
                result.append("\\")
            else:
                result.append(next_ch)
            i += 2
            continue
        result.append(ch)
        i += 1
    return "".join(result)


def parse_lang_strings(path: Path) -> dict[str, str]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ValidationError(f"cannot read {path}: {error}") from error
    result: dict[str, str] = {}
    for number, line in enumerate(raw.splitlines(), 1):
        match = LANG_LINE_RE.match(line)
        if match:
            key = match.group(1)
            if is_custom_key(key):
                if key in result:
                    raise ValidationError(f"{path}:{number}: duplicate key {key}")
                result[key] = _unescape_lang_string(match.group(2))
        elif any(line.lstrip().startswith(f'"{prefix}') for prefix in CUSTOM_PREFIXES):
            raise ValidationError(f"{path}:{number}: could not parse custom string")
    if not result:
        raise ValidationError(f"{path}: no custom strings found")
    return result


def _placeholders(value: str) -> list[str]:
    return sorted(re.findall(r"\{[A-Za-z0-9_]+\}|%[0-9]+", value))


def _validate_value(key: str, value: str, template: str, origin: str) -> None:
    if not value:
        raise ValidationError(f"{origin}: empty value for {key}")
    if len(value) > MAX_VALUE_SIZE or len(value.encode("utf-8")) > MAX_VALUE_SIZE:
        raise ValidationError(f"{origin}: value too long for {key}")
    if any((ord(ch) < 0x20 and ch not in "\n\r\t") or ord(ch) == 0x7F for ch in value):
        raise ValidationError(f"{origin}: control character in {key}")
    if LEGACY_PLACEHOLDER_RE.search(value):
        raise ValidationError(f"{origin}: legacy placeholder in {key}")
    if _placeholders(value) != _placeholders(template):
        raise ValidationError(f"{origin}: placeholders mismatch for {key}")


def _load_json_object(path: Path) -> dict:
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ValidationError(f"cannot read {path}: {error}") from error
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValidationError(f"{path}: UTF-8 BOM is not allowed")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValidationError(f"{path}: invalid UTF-8: {error}") from error
    try:
        value = json.loads(text, object_pairs_hook=_no_duplicate_object)
    except json.JSONDecodeError as error:
        raise ValidationError(f"{path}: invalid JSON: {error}") from error
    if not isinstance(value, dict):
        raise ValidationError(f"{path}: root must be a JSON object")
    return value


def validate_repo(root: Path) -> tuple[dict, dict[str, bytes]]:
    root = root.resolve()
    lang_path = root / "Telegram/Resources/langs/lang.strings"
    ayu_dir = root / "Telegram/Resources/langs/ayu"
    index_path = ayu_dir / "index.json"
    english = parse_lang_strings(lang_path)

    nonplural_keys = [key for key in english if "#" not in key]
    plural_bases = sorted({key.split("#", 1)[0] for key in english if "#" in key})
    plural_templates = {}
    for base in plural_bases:
        template = english.get(base + "#other")
        if template is None:
            template = next(
                (english[base + "#" + form] for form in PLURAL_FORMS
                 if base + "#" + form in english),
                None,
            )
        if template is None:
            raise ValidationError(f"plural base {base} has no English template")
        plural_templates[base] = template
        for key in nonplural_keys:
            if key == base:
                raise ValidationError(f"plural base {base} also appears without suffix")

    index = _load_json_object(index_path)
    if set(index.keys()) != {"schema", "locales"}:
        raise ValidationError(f"{index_path}: unexpected top-level fields")
    if index["schema"] != SCHEMA:
        raise ValidationError(f"{index_path}: unsupported schema {index['schema']!r}")
    locales_value = index["locales"]
    if not isinstance(locales_value, dict) or not locales_value:
        raise ValidationError(f"{index_path}: locales must be a non-empty object")
    if len(locales_value) > 64:
        raise ValidationError(f"{index_path}: too many locales")

    aliases_seen: dict[str, str] = {}
    locale_names: set[str] = set()
    locale_specs: dict[str, tuple[list[str], list[str]]] = {}
    for canonical, spec in locales_value.items():
        if not isinstance(canonical, str) or not LOCALE_RE.fullmatch(canonical):
            raise ValidationError(f"{index_path}: invalid locale id {canonical!r}")
        if not isinstance(spec, dict):
            raise ValidationError(f"{index_path}: locale {canonical} must be an object")
        if set(spec.keys()) != {"aliases", "plural"}:
            raise ValidationError(f"{index_path}: unexpected fields for {canonical}")
        aliases = spec["aliases"]
        plural = spec["plural"]
        if not isinstance(aliases, list) or not all(
            isinstance(alias, str) and LOCALE_RE.fullmatch(alias) for alias in aliases
        ):
            raise ValidationError(f"{index_path}: invalid aliases for {canonical}")
        if len(aliases) != len(set(aliases)):
            raise ValidationError(f"{index_path}: duplicate aliases for {canonical}")
        if not isinstance(plural, list) or not plural or not all(
            isinstance(form, str) and form in PLURAL_FORMS for form in plural
        ):
            raise ValidationError(f"{index_path}: invalid plural forms for {canonical}")
        if len(plural) != len(set(plural)):
            raise ValidationError(f"{index_path}: duplicate plural forms for {canonical}")
        locale_names.add(canonical)
        locale_specs[canonical] = (aliases, plural)

    for canonical, (aliases, _) in locale_specs.items():
        for alias in aliases:
            if alias in locale_names:
                raise ValidationError(f"{index_path}: alias {alias} collides with a locale")
            if alias in aliases_seen:
                raise ValidationError(
                    f"{index_path}: alias {alias} is already assigned to {aliases_seen[alias]}"
                )
            aliases_seen[alias] = canonical

    expected_files = {canonical + ".json" for canonical in locale_names}
    actual_files = {path.name for path in ayu_dir.glob("*.json") if path.name != "index.json"}
    if expected_files != actual_files:
        missing = sorted(expected_files - actual_files)
        extra = sorted(actual_files - expected_files)
        raise ValidationError(
            f"{ayu_dir}: locale files mismatch (missing={missing}, unexpected={extra})"
        )

    packs: dict[str, bytes] = {}
    for canonical in sorted(locale_names):
        path = ayu_dir / f"{canonical}.json"
        raw = path.read_bytes()
        if len(raw) > MAX_PACK_SIZE:
            raise ValidationError(f"{path}: pack exceeds {MAX_PACK_SIZE} bytes")
        data = _load_json_object(path)
        if not data:
            raise ValidationError(f"{path}: empty locale pack")
        allowed_plural = set(locale_specs[canonical][1])
        filled_keys: set[str] = set()
        for key, value in data.items():
            if not isinstance(key, str) or not KEY_RE.fullmatch(key):
                raise ValidationError(f"{path}: invalid key {key!r}")
            if not isinstance(value, str):
                raise ValidationError(f"{path}: value for {key} must be a string")
            if key not in english:
                if "#" not in key:
                    raise ValidationError(f"{path}: unknown key {key}")
                base, suffix = key.split("#", 1)
                if base not in plural_templates:
                    raise ValidationError(f"{path}: unknown plural base {base}")
                if suffix not in PLURAL_FORMS:
                    raise ValidationError(f"{path}: invalid plural suffix {suffix}")
                if suffix not in allowed_plural:
                    raise ValidationError(
                        f"{path}: plural form {suffix} not configured for {canonical}"
                    )
                template = plural_templates[base]
            else:
                if "#" in key and key.split("#", 1)[1] not in allowed_plural:
                    raise ValidationError(
                        f"{path}: plural form {key.split('#', 1)[1]} not configured for {canonical}"
                    )
                template = english[key]
            _validate_value(key, value, template, str(path))
            filled_keys.add(key)
        missing: list[str] = []
        for key in nonplural_keys:
            if key not in filled_keys:
                missing.append(key)
        for base in plural_bases:
            for form in locale_specs[canonical][1]:
                key = f"{base}#{form}"
                if key not in filled_keys:
                    missing.append(key)
        if missing:
            preview = ", ".join(missing[:10])
            suffix = "" if len(missing) <= 10 else f" (+{len(missing) - 10} more)"
            raise ValidationError(f"{path}: missing keys: {preview}{suffix}")
        packs[canonical] = raw
    return index, packs


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def publish(
    root: Path,
    channel_dir: Path,
    revision: int | None = None,
    source: str | None = None,
) -> dict:
    _index, packs = validate_repo(root)
    channel_dir = channel_dir.resolve()
    packs_dir = channel_dir / "packs"
    packs_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = channel_dir / "manifest.json"
    previous_revision = 0
    if manifest_path.exists():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(previous, dict) and isinstance(previous.get("revision"), int):
                previous_revision = previous["revision"]
        except (OSError, ValueError, TypeError):
            previous_revision = 0
    now_ms = int(_dt.datetime.now(_dt.timezone.utc).timestamp() * 1000)
    next_revision = revision if revision is not None else max(now_ms, previous_revision + 1)
    if next_revision <= previous_revision:
        raise ValidationError(
            f"revision {next_revision} must be greater than previous {previous_revision}"
        )
    locales = {}
    for canonical, raw in sorted(packs.items()):
        digest = hashlib.sha256(raw).hexdigest()
        pack_path = packs_dir / f"{digest}.json"
        if not pack_path.exists() or pack_path.read_bytes() != raw:
            _atomic_write(pack_path, raw)
        locales[canonical] = {
            "sha256": digest,
            "size": len(raw),
        }
    manifest = {
        "schema": SCHEMA,
        "revision": next_revision,
        "source": source or "",
        "generatedAt": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "locales": locales,
    }
    encoded = (json.dumps(manifest, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    if len(encoded) > MAX_MANIFEST_SIZE:
        raise ValidationError("manifest exceeds size limit")
    _atomic_write(manifest_path, encoded)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--channel-dir", type=Path, default=None)
    parser.add_argument("--revision", type=int, default=None)
    parser.add_argument("--source", default="")
    args = parser.parse_args(argv)
    try:
        if args.channel_dir is None:
            index, packs = validate_repo(args.root)
            strings = sum(
                len(json.loads(raw.decode("utf-8"))) for raw in packs.values()
            )
            print(
                f"Ayu languages: OK ({len(packs)} locale(s), {strings} strings, "
                f"index locales: {', '.join(sorted(index['locales']))})"
            )
        else:
            manifest = publish(args.root, args.channel_dir, args.revision, args.source)
            print(json.dumps(manifest, ensure_ascii=False, sort_keys=True))
    except ValidationError as error:
        print(f"Ayu languages: ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
