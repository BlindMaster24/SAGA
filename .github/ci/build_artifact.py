#!/usr/bin/env python3
"""Write safe build manifests and verify same-run release artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import plistlib
import re
import subprocess
import sys
import tarfile
import zipfile


MANIFEST = "build-manifest.json"
MACOS_INSTALLER = "SAGA-macos-arm64.dmg"
MACOS_DSYM = "SAGA-macos-arm64-dSYM.zip"
WINDOWS_SYMBOLS = "SAGA-windows-x64-pdb.zip"
LINUX_SYMBOLS = "SAGA-linux-x64-symbols.tar.xz"
PLATFORMS = {
    "linux-x64": ("SAGA-linux-x64.tar.xz", "tar.xz"),
    "macos-arm64": ("SAGA-macos-arm64.zip", "zip"),
    "windows-x64": ("SAGA-windows-x64.zip", "zip"),
}
MAX_MANIFEST_SIZE = 1024 * 1024
OPTIONAL_UNINITIALIZED_SUBMODULES = {
    "Telegram/ThirdParty/widget-sandbox/packages/ios/Sources/CQuickJS/quickjs/test262",
}


def command_output(command: list[str], cwd: Path | None = None, *,
                   return_codes: tuple[int, ...] = (0, 1)) -> str | None:
    try:
        result = subprocess.run(
            command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, check=False,
        )
    except (FileNotFoundError, OSError):
        return None
    if result.returncode not in return_codes:
        return None
    return result.stdout.strip() or None


def first_line(command: list[str], cwd: Path | None = None) -> str | None:
    output = command_output(command, cwd)
    return next((line.strip() for line in (output or "").splitlines() if line.strip()), None)


def cmake_values(repo_root: Path, build_dir: Path) -> dict[str, str]:
    for candidate in (build_dir / "CMakeCache.txt", build_dir.parent / "CMakeCache.txt"):
        if not candidate.is_file():
            continue
        result = {}
        for line in candidate.read_text(errors="replace").splitlines():
            if line.startswith(("#", "//")) or ":" not in line or "=" not in line:
                continue
            key, _, value = line.partition("=")
            result[key.partition(":")[0]] = value
        return result
    raise RuntimeError("CMakeCache.txt was not found for the build manifest.")


def qt_version(values: dict[str, str], requested: str | None) -> tuple[str, str]:
    for key in ("QT_VERSION", "Qt6Core_VERSION", "Qt5Core_VERSION", "Qt6_VERSION", "Qt5_VERSION"):
        value = values.get(key, "").strip()
        if re.fullmatch(r"\d+\.\d+(?:\.\d+)?", value):
            if requested and value != requested:
                raise RuntimeError(f"CMake selected Qt {value}, expected {requested}.")
            return value, f"CMakeCache:{key}"
    for key, value in values.items():
        match = re.search(r"(?:^|[/\\])Qt-(\d+\.\d+(?:\.\d+)?)(?:[/\\]|$)", value)
        if match:
            version = match.group(1)
            if requested and version != requested:
                raise RuntimeError(f"CMake selected Qt {version}, expected {requested}.")
            return version, f"CMakeCache:{key}"
    if requested:
        return requested, "CI_QT_VERSION"
    raise RuntimeError("Could not determine the Qt version.")


def submodule_revisions(repo_root: Path) -> list[dict[str, str | bool | None]]:
    revisions = []
    _read_submodules(repo_root, b"", revisions)
    return revisions


def _read_submodules(
        directory: Path,
        prefix: bytes,
        revisions: list[dict[str, str | bool | None]]) -> None:
    for path, expected in _parse_gitlinks(
            _git_output(directory, "ls-files", "--stage", "-z")):
        if (
            not path
            or path.startswith(b"/")
            or any(part in (b"", b".", b"..") for part in path.split(b"/"))
            or (os.name == "nt" and b"\\" in path)
        ):
            raise RuntimeError("Unsafe tracked submodule path.")
        full_path = prefix + (b"/" if prefix else b"") + path
        decoded_path = os.fsdecode(full_path)
        child = directory / os.fsdecode(path)
        optional = decoded_path in OPTIONAL_UNINITIALIZED_SUBMODULES
        if child.is_symlink():
            raise RuntimeError(f"Submodule is not initialized: {decoded_path}")
        if optional and (
                not child.exists()
                or (child.is_dir() and not any(child.iterdir()))):
            _record_uninitialized_submodule(revisions, decoded_path, expected)
            continue
        if not child.is_dir():
            raise RuntimeError(f"Submodule is not initialized: {decoded_path}")

        child_prefix = _git_output(child, "rev-parse", "--show-prefix").rstrip(b"\r\n")
        if child_prefix:
            raise RuntimeError(f"Submodule is not initialized: {decoded_path}")
        actual = _git_output(child, "rev-parse", "--verify", "HEAD^{commit}").strip()
        if not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", actual):
            raise RuntimeError(f"Could not read submodule revision: {decoded_path}")

        revisions.append({
            "path": decoded_path,
            "expected_sha": expected.decode("ascii"),
            "actual_sha": actual.decode("ascii"),
            "initialized": True,
            "gitlink_match": actual == expected,
        })
        _read_submodules(child, full_path, revisions)


def _record_uninitialized_submodule(
        revisions: list[dict[str, str | bool | None]],
        path: str,
        expected: bytes) -> None:
    revisions.append({
        "path": path,
        "expected_sha": expected.decode("ascii"),
        "actual_sha": None,
        "initialized": False,
        "gitlink_match": None,
    })


def _parse_gitlinks(output: bytes) -> list[tuple[bytes, bytes]]:
    if output and not output.endswith(b"\0"):
        raise RuntimeError("Could not safely parse tracked submodule paths.")
    entries = []
    seen = set()
    for record in output.split(b"\0"):
        if not record:
            continue
        header, separator, path = record.partition(b"\t")
        fields = header.split(b" ")
        if not separator or len(fields) != 3:
            raise RuntimeError("Could not safely parse tracked submodule path.")
        mode, revision, stage = fields
        if mode != b"160000":
            continue
        if not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", revision):
            raise RuntimeError("Could not safely parse tracked submodule revision.")
        if stage != b"0":
            raise RuntimeError(f"Submodule has an unresolved merge: {os.fsdecode(path)}")
        if path in seen:
            raise RuntimeError("Duplicate tracked submodule path.")
        seen.add(path)
        entries.append((path, revision))
    return entries


def _git_output(directory: Path, *arguments: str) -> bytes:
    result = subprocess.run(
        ["git", *arguments],
        cwd=directory,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("Could not read git submodule metadata.")
    return result.stdout


def submodule_tree_fingerprint(repo_root: Path) -> str:
    status = command_output(["git", "submodule", "status", "--recursive"], repo_root) or ""
    values = []
    for line in status.splitlines():
        match = re.match(r"^([ +\-U])([0-9a-f]{40})\s+(\S+)", line)
        if not match:
            continue
        _marker, revision, path = match.groups()
        tree = command_output(["git", "-C", path, "rev-parse", "HEAD^{tree}"], repo_root)
        values.append(f"{path}:{tree or revision}")
    return "\n".join(values)


def create_manifest(args: argparse.Namespace) -> None:
    repo_root = args.repo_root.resolve()
    build_dir = args.build_dir.resolve()
    actual_sha = command_output(["git", "rev-parse", "HEAD"], repo_root)
    source_sha = os.environ.get("GITHUB_SHA", "").strip() or actual_sha
    if not source_sha or not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise RuntimeError("The source commit SHA is missing or malformed.")
    if actual_sha and actual_sha != source_sha:
        raise RuntimeError("Checked out source does not match GITHUB_SHA.")

    cache = cmake_values(repo_root, build_dir)
    detected_qt, qt_source = qt_version(cache, args.qt_version)
    if args.platform == "windows-x64":
        compiler = command_output(["cl", "/Bv"], return_codes=(0, 1, 2))
    elif args.platform == "linux-x64":
        compiler = os.environ.get("CI_CONTAINER_CXX")
    else:
        compiler = command_output(["c++", "--version"])
    compiler_lines = [line.strip() for line in (compiler or "").splitlines() if line.strip()]
    toolchain = {
        "runner": {
            "os": os.environ.get("RUNNER_OS", platform.system()),
            "architecture": os.environ.get("RUNNER_ARCH", platform.machine()),
            "image": os.environ.get("ImageOS"),
        },
        "qt": {"version": detected_qt, "source": qt_source},
        "cmake": {
            "version": os.environ.get("CI_CONTAINER_CMAKE") if args.platform == "linux-x64" else first_line(["cmake", "--version"]),
            "generator": cache.get("CMAKE_GENERATOR"),
            "compiler_id": cache.get("CMAKE_CXX_COMPILER_ID"),
            "compiler_version": cache.get("CMAKE_CXX_COMPILER_VERSION"),
            "compiler_runtime": " | ".join(compiler_lines[:3]) or None,
            "osx_architectures": cache.get("CMAKE_OSX_ARCHITECTURES"),
        },
        "container_image": args.container_image or None,
        "windows_sdk": os.environ.get("WINDOWS_SDK_VERSION"),
        "visual_studio": os.environ.get("VisualStudioVersion"),
        "xcode": command_output(["xcodebuild", "-version"]) if args.platform == "macos-arm64" else None,
        "macos_sdk": first_line(["xcrun", "--show-sdk-version"]) if args.platform == "macos-arm64" else None,
    }
    manifest = {
        "schema_version": 1,
        "platform": args.platform,
        "source": {
            "commit": source_sha,
            "workflow_run_id": os.environ.get("GITHUB_RUN_ID", "local"),
            "workflow_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT", "1"),
        },
        "submodules": submodule_revisions(repo_root),
        "toolchain": toolchain,
        "package": {"archive": PLATFORMS[args.platform][0]},
    }
    output = args.output.resolve()
    if args.macos_bundle is not None:
        bundle = args.macos_bundle.resolve()
        if args.platform != "macos-arm64" or bundle.name != "SAGA.app":
            raise RuntimeError("Expected a macOS SAGA bundle for the removal inventory.")
        contents = bundle / "Contents"
        if output != contents / "Resources" / "BuildManifest.json" or not contents.is_dir():
            raise RuntimeError("The removal inventory must be sealed into the bundle manifest.")
        inventory = {"Contents/Resources/BuildManifest.json", "Contents/_CodeSignature/CodeResources"}
        for entry in contents.rglob("*"):
            if entry.is_symlink() or not (entry.is_file() or entry.is_dir()):
                raise RuntimeError("The removal inventory requires regular files and directories.")
            if entry.is_file():
                inventory.add(safe_member(entry.relative_to(bundle).as_posix()))
        if len(inventory) > 2048:
            raise RuntimeError("The removal inventory exceeds the supported file count.")
        manifest["package"]["removal_inventory"] = sorted(inventory)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {output.name} for {args.platform} at {source_sha}")


def safe_member(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise RuntimeError(f"Unsafe archive path: {name}")
    return path.as_posix()


def archive_members(archive: Path, platform_name: str) -> tuple[set[str], bytes]:
    if PLATFORMS[platform_name][1] == "zip":
        with zipfile.ZipFile(archive) as package:
            names = {safe_member(item.filename) for item in package.infolist() if not item.is_dir()}
            manifest_path = "SAGA.app/Contents/Resources/BuildManifest.json" if platform_name == "macos-arm64" else MANIFEST
            info = package.getinfo(manifest_path)
            if info.file_size > MAX_MANIFEST_SIZE:
                raise RuntimeError("Artifact manifest exceeds the 1 MiB safety limit.")
            manifest = package.read(info)
            return names, manifest
    with tarfile.open(archive, "r:xz") as package:
        names = {safe_member(item.name) for item in package.getmembers() if item.isfile()}
        info = package.getmember(MANIFEST)
        if not info.isfile() or info.size > MAX_MANIFEST_SIZE:
            raise RuntimeError("Linux artifact manifest is missing or too large.")
        stream = package.extractfile(info)
        if stream is None:
            raise RuntimeError("Could not read Linux artifact manifest.")
        return names, stream.read()


def verify_macos_version(archive: Path, expected: str) -> None:
    with zipfile.ZipFile(archive) as package:
        info = package.getinfo("SAGA.app/Contents/Info.plist")
        if info.file_size > MAX_MANIFEST_SIZE:
            raise RuntimeError("macOS Info.plist exceeds the 1 MiB safety limit.")
        try:
            plist = plistlib.loads(package.read(info))
        except (ValueError, plistlib.InvalidFileException) as error:
            raise RuntimeError("Invalid macOS Info.plist.") from error
    if not isinstance(plist, dict):
        raise RuntimeError("Invalid macOS Info.plist dictionary.")
    for field in ("CFBundleShortVersionString", "CFBundleVersion"):
        if plist.get(field) != expected:
            raise RuntimeError(f"macOS {field} differs from runtime version {expected}.")


def verify_package(
    archive: Path, platform_name: str, macos_version: str | None = None,
) -> dict[str, object]:
    if archive.name != PLATFORMS[platform_name][0]:
        raise RuntimeError(f"Expected artifact name {PLATFORMS[platform_name][0]}.")
    names, manifest_bytes = archive_members(archive, platform_name)
    if platform_name == "linux-x64":
        required = {"SAGA", "SAGARemovalHelper", MANIFEST, "LICENSE-SQLCipher.txt"}
        allowed = required | {"Updater"}
    elif platform_name == "windows-x64":
        required = {"SAGA.exe", "SAGARemovalHelper.exe", MANIFEST, "LICENSE-SQLCipher.txt"}
        allowed = required | {"Updater.exe", "modules/x64/d3d/d3dcompiler_47.dll"}
    else:
        required = {
            "SAGA.app/Contents/Info.plist",
            "SAGA.app/Contents/Resources/Telegram.rcc",
            "SAGA.app/Contents/Helpers/SAGARemovalHelper",
            "SAGA.app/Contents/Resources/SAGA.icns",
            "SAGA.app/Contents/Resources/BuildManifest.json",
            "SAGA.app/Contents/Resources/LICENSE-SQLCipher.txt",
        }
        if not any(name.startswith("SAGA.app/Contents/MacOS/") for name in names):
            raise RuntimeError("macOS archive is missing the app executable.")
        allowed = {
            name for name in names
            if name.startswith("SAGA.app/") or name.startswith("__MACOSX/")
        }
    missing = required - names
    if missing:
        raise RuntimeError("Artifact is missing required files: " + ", ".join(sorted(missing)))
    if platform_name != "macos-arm64":
        unexpected = names - allowed
        if unexpected:
            raise RuntimeError("Unexpected artifact files: " + ", ".join(sorted(unexpected)[:8]))
    try:
        manifest = json.loads(manifest_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("Artifact manifest is not valid JSON.") from error
    if manifest.get("schema_version") != 1 or manifest.get("platform") != platform_name:
        raise RuntimeError("Artifact manifest does not match its platform.")
    if macos_version is not None:
        if platform_name != "macos-arm64" or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", macos_version):
            raise RuntimeError("Expected a numeric three-component macOS bundle version.")
        verify_macos_version(archive, macos_version)
    package = manifest.get("package", {})
    if platform_name == "macos-arm64" and isinstance(package, dict) and "removal_inventory" in package:
        inventory = package["removal_inventory"]
        if not isinstance(inventory, list) or len(inventory) > 2048 or any(
            not isinstance(file, str) or not file.startswith("Contents/") or safe_member(file) != file
            for file in inventory
        ):
            raise RuntimeError("Invalid removal inventory for the macOS bundle.")
        actual = {name.removeprefix("SAGA.app/") for name in names if name.startswith("SAGA.app/")}
        if len(inventory) != len(actual) or set(inventory) != actual:
            raise RuntimeError("The macOS bundle differs from its removal inventory.")
    return manifest


def macho_uuids(data: bytes) -> set[str]:
    if len(data) < 28:
        return set()
    slices = []
    if data[:4] in (b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe"):
        slices.append((data, "little"))
    elif data[:4] in (b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf"):
        slices.append((data, "big"))
    elif data[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
        fat64 = data[:4] == b"\xca\xfe\xba\xbf"
        count = int.from_bytes(data[4:8], "big")
        if count > 64:
            return set()
        offset = 8
        entry_size = 32 if fat64 else 20
        for _ in range(count):
            if offset + entry_size > len(data):
                return set()
            if fat64:
                start = int.from_bytes(data[offset + 8:offset + 16], "big")
                size = int.from_bytes(data[offset + 16:offset + 24], "big")
            else:
                start = int.from_bytes(data[offset + 8:offset + 12], "big")
                size = int.from_bytes(data[offset + 12:offset + 16], "big")
            if start + size > len(data):
                return set()
            slices.append((data[start:start + size], "little"))
            offset += entry_size
    else:
        return set()
    result = set()
    for chunk, byteorder in slices:
        if len(chunk) < 28:
            continue
        magic = int.from_bytes(chunk[:4], byteorder)
        if magic not in (0xfeedface, 0xfeedfacf):
            continue
        header_size = 32 if magic == 0xfeedfacf else 28
        if len(chunk) < header_size:
            continue
        commands = int.from_bytes(chunk[16:20], byteorder)
        offset = header_size
        for _ in range(commands):
            if offset + 8 > len(chunk):
                break
            command = int.from_bytes(chunk[offset:offset + 4], byteorder)
            command_size = int.from_bytes(chunk[offset + 4:offset + 8], byteorder)
            if command_size < 8 or offset + command_size > len(chunk):
                break
            if command == 0x1b and command_size >= 24:
                result.add(chunk[offset + 8:offset + 24].hex().upper())
            offset += command_size
    return result


def verify_macos_dsym(app_archive: Path, dsym_archive: Path, checksum_path: Path) -> None:
    if not dsym_archive.is_file() or not dsym_archive.stat().st_size:
        raise RuntimeError(f"Release artifact is missing: {MACOS_DSYM}")
    digest = hashlib.sha256()
    with dsym_archive.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if not checksum_path.is_file() or checksum_path.read_text(encoding="ascii").strip() != digest.hexdigest():
        raise RuntimeError("The macOS dSYM archive does not match the checksum from the build job.")
    with zipfile.ZipFile(app_archive) as package:
        try:
            executable = package.read("SAGA.app/Contents/MacOS/SAGA")
        except KeyError as error:
            raise RuntimeError("The macOS package is missing its executable.") from error
    expected = macho_uuids(executable)
    if not expected:
        raise RuntimeError("Could not read a UUID from the macOS executable.")
    dwarf_member = "SAGA.app.dSYM/Contents/Resources/DWARF/SAGA"
    with zipfile.ZipFile(dsym_archive) as package:
        names = set()
        for info in package.infolist():
            if info.is_dir():
                continue
            if not safe_member(info.filename):
                raise RuntimeError("The macOS dSYM archive contains an unsafe path.")
            names.add(info.filename)
        if "SAGA.app.dSYM/Contents/Info.plist" not in names or dwarf_member not in names:
            raise RuntimeError("The macOS dSYM archive is missing its dSYM bundle.")
        if macho_uuids(package.read(dwarf_member)) & expected == set():
            raise RuntimeError("The macOS dSYM does not match the built executable UUID.")


def _verify_symbol_checksum(archive: Path, checksum_path: Path, label: str) -> None:
    if not archive.is_file() or not archive.stat().st_size:
        raise RuntimeError(f"Release artifact is missing: {archive.name}")
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if not checksum_path.is_file() or checksum_path.read_text(encoding="ascii").strip() != digest.hexdigest():
        raise RuntimeError(f"The {label} archive does not match the checksum from the build job.")


def _zip_read_basename(path: Path, basename: str) -> bytes:
    with zipfile.ZipFile(path) as package:
        matches = []
        for info in package.infolist():
            if info.is_dir():
                continue
            if not safe_member(info.filename):
                raise RuntimeError("The archive contains an unsafe path.")
            if info.filename.rsplit("/", 1)[-1] == basename:
                matches.append(info)
        if len(matches) != 1:
            raise RuntimeError(f"The archive must contain exactly one {basename}.")
        return package.read(matches[0])


def _tar_read_basename(path: Path, basename: str) -> bytes:
    with tarfile.open(path, "r:xz") as package:
        matches = []
        for member in package.getmembers():
            if not member.isfile():
                continue
            safe_member(member.name)
            if member.name.rsplit("/", 1)[-1] == basename:
                matches.append(member)
        if len(matches) != 1:
            raise RuntimeError(f"The archive must contain exactly one {basename}.")
        file = package.extractfile(matches[0])
        if file is None:
            raise RuntimeError(f"Could not read {basename} from the archive.")
        return file.read()


def elf_build_id(data: bytes) -> str:
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] not in (1, 2):
        return ""
    byteorder = "little" if data[5] == 1 else "big"
    shoff = int.from_bytes(data[40:48], byteorder)
    shentsize = int.from_bytes(data[58:60], byteorder)
    shnum = int.from_bytes(data[60:62], byteorder)
    if shentsize < 64 or shoff + shnum * shentsize > len(data):
        return ""
    for index in range(shnum):
        base = shoff + index * shentsize
        if int.from_bytes(data[base + 4:base + 8], byteorder) != 7:
            continue
        offset = int.from_bytes(data[base + 24:base + 32], byteorder)
        size = int.from_bytes(data[base + 32:base + 40], byteorder)
        if offset + size > len(data):
            continue
        notes = data[offset:offset + size]
        position = 0
        while position + 12 <= len(notes):
            namesz = int.from_bytes(notes[position:position + 4], byteorder)
            descsz = int.from_bytes(notes[position + 4:position + 8], byteorder)
            kind = int.from_bytes(notes[position + 8:position + 12], byteorder)
            position += 12
            name_end = position + namesz
            desc_start = (name_end + 3) & ~3
            desc_end = desc_start + descsz
            if desc_end > len(notes):
                break
            name = notes[position:name_end].rstrip(b"\0")
            if kind == 3 and name == b"GNU":
                return notes[desc_start:desc_end].hex().upper()
            position = (desc_end + 3) & ~3
    return ""


def pe_codeview(data: bytes) -> tuple[str, int] | None:
    if len(data) < 64 or data[:2] != b"MZ":
        return None
    pe_offset = int.from_bytes(data[0x3c:0x40], "little")
    if pe_offset + 24 > len(data) or data[pe_offset:pe_offset + 4] != b"PE\0\0":
        return None
    coff = pe_offset + 4
    sections_count = int.from_bytes(data[coff + 2:coff + 4], "little")
    optional_size = int.from_bytes(data[coff + 16:coff + 18], "little")
    optional = coff + 20
    if optional + optional_size > len(data):
        return None
    magic = int.from_bytes(data[optional:optional + 2], "little")
    if magic == 0x20b:
        directories = optional + 112
    elif magic == 0x10b:
        directories = optional + 96
    else:
        return None
    if directories + 7 * 8 > optional + optional_size:
        return None
    debug_rva = int.from_bytes(data[directories + 48:directories + 52], "little")
    debug_size = int.from_bytes(data[directories + 52:directories + 56], "little")
    if not debug_rva or debug_size < 28:
        return None
    sections = []
    table = optional + optional_size
    for index in range(sections_count):
        base = table + index * 40
        if base + 40 > len(data):
            return None
        virtual_size = int.from_bytes(data[base + 8:base + 12], "little")
        virtual_address = int.from_bytes(data[base + 12:base + 16], "little")
        raw_size = int.from_bytes(data[base + 16:base + 20], "little")
        raw_offset = int.from_bytes(data[base + 20:base + 24], "little")
        sections.append((virtual_address, max(virtual_size, raw_size), raw_offset))
    debug_offset = None
    for virtual_address, size, raw_offset in sections:
        if virtual_address <= debug_rva < virtual_address + size:
            debug_offset = raw_offset + (debug_rva - virtual_address)
            break
    if debug_offset is None:
        return None
    for index in range(debug_size // 28):
        base = debug_offset + index * 28
        if base + 28 > len(data):
            break
        kind = int.from_bytes(data[base + 12:base + 16], "little")
        size = int.from_bytes(data[base + 16:base + 20], "little")
        pointer = int.from_bytes(data[base + 24:base + 28], "little")
        if (kind == 2 and pointer and size >= 24
                and pointer + size <= len(data)
                and data[pointer:pointer + 4] == b"RSDS"):
            guid = data[pointer + 4:pointer + 20].hex().upper()
            age = int.from_bytes(data[pointer + 20:pointer + 24], "little")
            return guid, age
    return None


def pdb_guid_age(data: bytes) -> tuple[str, int] | None:
    magic = b"Microsoft C/C++ MSF 7.00\r\n\x1aDS\0\0\0"
    if len(data) < 60 or data[:len(magic)] != magic:
        return None
    block_size = int.from_bytes(data[32:36], "little")
    num_blocks = int.from_bytes(data[40:44], "little")
    directory_bytes = int.from_bytes(data[44:48], "little")
    block_map = int.from_bytes(data[52:56], "little")
    if block_size < 512 or block_size > (1 << 20) or num_blocks == 0:
        return None
    directory_block_count = (directory_bytes + block_size - 1) // block_size
    if directory_block_count == 0 or directory_block_count * 4 > block_size:
        return None
    if (block_map + 1) * block_size > len(data):
        return None
    map_offset = block_map * block_size
    directory_blocks = [
        int.from_bytes(data[map_offset + 4 * index:map_offset + 4 * index + 4], "little")
        for index in range(directory_block_count)
    ]
    if any(block >= num_blocks for block in directory_blocks):
        return None
    directory = bytearray()
    for block in directory_blocks:
        start = block * block_size
        if start + block_size > len(data):
            return None
        directory.extend(data[start:start + block_size])
    directory = bytes(directory[:directory_bytes])
    if len(directory) < 8:
        return None
    streams = int.from_bytes(directory[:4], "little")
    if streams < 2:
        return None
    position = 4
    if position + streams * 4 > len(directory):
        return None
    sizes = [
        int.from_bytes(directory[position + 4 * index:position + 4 * index + 4], "little")
        for index in range(streams)
    ]
    position += streams * 4
    block_counts = [
        (size + block_size - 1) // block_size if size else 0
        for size in sizes
    ]
    if position + 4 * sum(block_counts[:2]) > len(directory):
        return None
    position += 4 * block_counts[0]
    stream_blocks = [
        int.from_bytes(directory[position + 4 * index:position + 4 * index + 4], "little")
        for index in range(block_counts[1])
    ]
    if any(block >= num_blocks for block in stream_blocks):
        return None
    stream = bytearray()
    for block in stream_blocks:
        start = block * block_size
        if start + block_size > len(data):
            return None
        stream.extend(data[start:start + block_size])
    stream = bytes(stream[:sizes[1]])
    if len(stream) < 28:
        return None
    age = int.from_bytes(stream[8:12], "little")
    guid = stream[12:28].hex().upper()
    return guid, age


def verify_linux_symbols(app_archive: Path, symbols_archive: Path, checksum_path: Path) -> None:
    _verify_symbol_checksum(symbols_archive, checksum_path, "symbols")
    names = ("SAGA", "SAGARemovalHelper", "Updater")
    for name in names:
        executable = _tar_read_basename(app_archive, name)
        debug = _tar_read_basename(symbols_archive, f"{name}.debug")
        executable_id = elf_build_id(executable)
        if not executable_id or executable_id != elf_build_id(debug):
            raise RuntimeError(f"The Linux debug symbols for {name} do not match the built executable.")


def verify_windows_symbols(app_archive: Path, symbols_archive: Path, checksum_path: Path) -> None:
    _verify_symbol_checksum(symbols_archive, checksum_path, "symbols")
    executable = pe_codeview(_zip_read_basename(app_archive, "SAGA.exe"))
    if executable is None:
        raise RuntimeError("Could not read the CodeView record from SAGA.exe.")
    symbols = pdb_guid_age(_zip_read_basename(symbols_archive, "SAGA.pdb"))
    if symbols is None:
        raise RuntimeError("Could not read the PDB stream from SAGA.pdb.")
    if executable != symbols:
        raise RuntimeError("SAGA.pdb does not match SAGA.exe.")


def verify_release(args: argparse.Namespace) -> None:
    archives = [path for path in args.directory.resolve().rglob("*") if path.is_file() and path.name in {
        spec[0] for spec in PLATFORMS.values()
    }]
    if len(archives) != len(PLATFORMS):
        raise RuntimeError("Release requires exactly one archive for each of the three platforms.")
    by_name = {path.name: path for path in archives}
    if len(by_name) != len(archives):
        raise RuntimeError("Duplicate platform archive found in downloaded artifacts.")
    if not str(args.run_attempt).isdecimal() or int(args.run_attempt) < 1:
        raise RuntimeError("Release run attempt must be a positive integer.")
    current_attempt = int(args.run_attempt)
    expected = {
        "commit": args.source_sha,
        "workflow_run_id": str(args.run_id),
    }
    for platform_name, (filename, _kind) in PLATFORMS.items():
        if filename not in by_name:
            raise RuntimeError(f"Release artifact is missing: {filename}")
        manifest = verify_package(by_name[filename], platform_name)
        source = manifest.get("source", {})
        for key, value in expected.items():
            if str(source.get(key, "")) != value:
                raise RuntimeError(f"{filename} does not match this run's {key}.")
        attempt = source.get("workflow_run_attempt", "")
        if (not str(attempt).isdecimal()
                or not 1 <= int(attempt) <= current_attempt):
            raise RuntimeError(f"{filename} does not match this run's workflow_run_attempt.")
    macos_package = by_name[PLATFORMS["macos-arm64"][0]].parent
    installer = macos_package / MACOS_INSTALLER
    checksum = macos_package / f"{MACOS_INSTALLER}.sha256"
    digest = hashlib.sha256()
    with installer.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if checksum.read_text(encoding="ascii").strip() != digest.hexdigest():
        raise RuntimeError("The macOS installer does not match the checksum from the build job.")
    verify_macos_dsym(
        by_name[PLATFORMS["macos-arm64"][0]],
        macos_package / MACOS_DSYM,
        macos_package / f"{MACOS_DSYM}.sha256",
    )
    linux_package = by_name[PLATFORMS["linux-x64"][0]].parent
    verify_linux_symbols(
        by_name[PLATFORMS["linux-x64"][0]],
        linux_package / LINUX_SYMBOLS,
        linux_package / f"{LINUX_SYMBOLS}.sha256",
    )
    windows_package = by_name[PLATFORMS["windows-x64"][0]].parent
    verify_windows_symbols(
        by_name[PLATFORMS["windows-x64"][0]],
        windows_package / WINDOWS_SYMBOLS,
        windows_package / f"{WINDOWS_SYMBOLS}.sha256",
    )
    print("Verified all three packages came from this workflow run and source SHA.")


def cache_key(args: argparse.Namespace) -> None:
    repo_root = args.repo_root.resolve()
    digest = hashlib.sha256()
    digest.update(args.platform.encode())
    digest.update(os.environ.get("CI_QT_VERSION", "6.11.2").encode())
    digest.update(os.environ.get("WINDOWS_SDK_VERSION", "").encode())
    digest.update(os.environ.get("ImageOS", "").encode())
    digest.update(os.environ.get("RUNNER_OS", "").encode())
    digest.update(os.environ.get("RUNNER_ARCH", "").encode())
    inputs = [".gitmodules"]
    if args.platform == "linux-x64":
        inputs += ["Telegram/build/docker/centos_env", "Telegram/build/prepare/patches"]
    else:
        inputs += ["Telegram/build/prepare", "Telegram/build/qt_version.py"]
        inputs += ["Telegram/build/docker/centos_env/wallet-engine-serde.patch"]
        inputs += ["Telegram/build/sync_ayu_submodules.py"]
    # Use tracked paths, but hash the rendered Dockerfile from the working tree.
    files = subprocess.check_output(["git", "ls-files", "-z", "--", *inputs], cwd=repo_root)
    for name in sorted(set(files.split(b"\0")) - {b""}):
        path = repo_root / os.fsdecode(name)
        if not path.is_file():
            continue
        digest.update(name)
        digest.update(path.read_bytes())
    if args.platform != "linux-x64":
        digest.update(submodule_tree_fingerprint(repo_root).encode())
    tool_versions = ["cmake --version", "ninja --version"]
    if args.platform == "macos-arm64":
        digest.update(os.environ.get("CI_MACOS_MINIMUM", "").encode())
        tool_versions += [
            "xcrun --sdk macosx clang++ --version",
            "xcodebuild -version",
            "xcrun --sdk macosx --show-sdk-version",
            "xcrun --sdk macosx --show-sdk-build-version",
        ]
    elif args.platform == "windows-x64":
        compiler = command_output(["cl", "/Bv"], repo_root, return_codes=(0, 1, 2))
        if not compiler or not re.search(r"\b\d+\.\d+\.\d+", compiler):
            raise RuntimeError("Could not identify the MSVC version for the dependency cache.")
        digest.update(compiler.encode())
        digest.update(os.environ.get("VCToolsVersion", "").encode())
        tool_versions += ["where cmake"]
    else:
        tool_versions += ["docker version --format {{.Server.Version}}"]
    for command in tool_versions:
        digest.update(command.encode())
        digest.update((command_output(command.split(), repo_root) or "missing").encode())
    value = digest.hexdigest()
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a") as file:
            file.write(f"key={value}\n")
    print(value)


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="write a package build manifest")
    create.add_argument("--platform", choices=sorted(PLATFORMS), required=True)
    create.add_argument("--repo-root", type=Path, required=True)
    create.add_argument("--build-dir", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--qt-version")
    create.add_argument("--container-image")
    create.add_argument("--macos-bundle", type=Path)
    create.set_defaults(function=create_manifest)
    package = commands.add_parser("verify-package", help="check archive structure and manifest")
    package.add_argument("--platform", choices=sorted(PLATFORMS), required=True)
    package.add_argument("--archive", type=Path, required=True)
    package.add_argument("--macos-version", help="Expected version in both macOS Info.plist keys.")
    package.set_defaults(function=lambda args: verify_package(
        args.archive.resolve(), args.platform, args.macos_version,
    ))
    release = commands.add_parser("verify-release", help="check complete same-run package set")
    release.add_argument("--directory", type=Path, required=True)
    release.add_argument("--source-sha", required=True)
    release.add_argument("--run-id", required=True)
    release.add_argument("--run-attempt", required=True)
    release.set_defaults(function=verify_release)
    cache = commands.add_parser("cache-key", help="calculate an input-sensitive cache key")
    cache.add_argument("--platform", choices=sorted(PLATFORMS), required=True)
    cache.add_argument("--repo-root", type=Path, required=True)
    cache.set_defaults(function=cache_key)
    return root


def main() -> int:
    try:
        args = parser().parse_args()
        args.function(args)
    except (OSError, RuntimeError, subprocess.CalledProcessError, tarfile.TarError, zipfile.BadZipFile, KeyError) as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
