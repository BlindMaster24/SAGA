from argparse import Namespace
from hashlib import sha256
import io
import json
import plistlib
import struct
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from build_artifact import (
    LINUX_SYMBOLS,
    MACOS_DSYM,
    MACOS_INSTALLER,
    PLATFORMS,
    WINDOWS_SYMBOLS,
    _parse_gitlinks,
    elf_build_id,
    macho_uuids,
    pdb_guid_age,
    pe_codeview,
    submodule_revisions,
    verify_linux_symbols,
    verify_macos_dsym,
    verify_macos_version,
    verify_package,
    verify_release,
    verify_windows_symbols,
)


def _macho(uuid_bytes: bytes) -> bytes:
    header = (0xfeedfacf).to_bytes(4, "little") + bytes(12) + (1).to_bytes(4, "little")
    header += (24).to_bytes(4, "little") + bytes(8)
    command = (0x1b).to_bytes(4, "little") + (24).to_bytes(4, "little") + uuid_bytes
    return header + command


def _write_dsym_fixture(path: Path, uuid_bytes: bytes) -> None:
    with ZipFile(path, "w") as package:
        package.writestr("SAGA.app.dSYM/Contents/Info.plist", b"plist")
        package.writestr(
            "SAGA.app.dSYM/Contents/Resources/DWARF/SAGA",
            _macho(uuid_bytes),
        )


def _elf(build_id: bytes) -> bytes:
    note = struct.pack("<III", 4, len(build_id), 3) + b"GNU\0" + build_id
    note += bytes((-len(note)) % 4)
    shoff = 64 + len(note)
    header = bytearray(64)
    header[:4] = b"\x7fELF"
    header[4] = 2
    header[5] = 1
    header[6] = 1
    header[40:48] = shoff.to_bytes(8, "little")
    header[58:60] = (64).to_bytes(2, "little")
    header[60:62] = (2).to_bytes(2, "little")
    sections = bytearray(128)
    sections[64 + 4:64 + 8] = (7).to_bytes(4, "little")
    sections[64 + 24:64 + 32] = (64).to_bytes(8, "little")
    sections[64 + 32:64 + 40] = (len(note)).to_bytes(8, "little")
    return bytes(header) + note + bytes(sections)


def _pe(guid_bytes: bytes, age: int) -> bytes:
    optional_size = 240
    coff = struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, optional_size, 0x22)
    optional = bytearray(optional_size)
    optional[0:2] = (0x20b).to_bytes(2, "little")
    optional[112 + 48:112 + 52] = (0x2000).to_bytes(4, "little")
    optional[112 + 52:112 + 56] = (28).to_bytes(4, "little")
    section = bytearray(40)
    section[8:12] = (0x3000).to_bytes(4, "little")
    section[12:16] = (0x1000).to_bytes(4, "little")
    section[16:20] = (0x1200).to_bytes(4, "little")
    section[20:24] = (0x200).to_bytes(4, "little")
    data = bytearray(b"MZ" + bytes(0x3e))
    data[0x3c:0x40] = (0x40).to_bytes(4, "little")
    data.extend(b"PE\0\0" + coff + optional + section)
    data.extend(bytes(0x200 - len(data)))
    debug = bytearray(28)
    debug[12:16] = (2).to_bytes(4, "little")
    debug[16:20] = (24).to_bytes(4, "little")
    debug[20:24] = (0x2100).to_bytes(4, "little")
    debug[24:28] = (0x1300).to_bytes(4, "little")
    data.extend(bytes(0x1200 - len(data)))
    data.extend(debug)
    data.extend(bytes(0x1300 - len(data)))
    data.extend(b"RSDS" + guid_bytes + age.to_bytes(4, "little"))
    return bytes(data)


def _pdb(guid_bytes: bytes, age: int) -> bytes:
    block = 4096
    data = bytearray(block * 4)
    data[:32] = b"Microsoft C/C++ MSF 7.00\r\n\x1aDS\0\0\0"
    data[32:36] = block.to_bytes(4, "little")
    data[36:40] = (1).to_bytes(4, "little")
    data[40:44] = (4).to_bytes(4, "little")
    data[44:48] = (16).to_bytes(4, "little")
    data[52:56] = (3).to_bytes(4, "little")
    directory = (2).to_bytes(4, "little") + (0).to_bytes(4, "little") + (28).to_bytes(4, "little") + (2).to_bytes(4, "little")
    data[block:block + len(directory)] = directory
    stream = (0).to_bytes(4, "little") + (0).to_bytes(4, "little") + age.to_bytes(4, "little") + guid_bytes
    data[block * 2:block * 2 + len(stream)] = stream
    data[block * 3:block * 3 + 4] = (1).to_bytes(4, "little")
    return bytes(data)


def _tar_xz(path: Path, files: dict[str, bytes]) -> None:
    with tarfile.open(path, "w:xz") as archive:
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))


def _hash_file(path: Path) -> None:
    (path.parent / f"{path.name}.sha256").write_text(sha256(path.read_bytes()).hexdigest() + "\n")


def _write_release_fixtures(root: Path) -> None:
    executable_id = bytes(range(16))
    debug_id = bytes(range(1, 17))
    macos_archive = root / PLATFORMS["macos-arm64"][0]
    with ZipFile(macos_archive, "w") as package:
        package.writestr("SAGA.app/Contents/MacOS/SAGA", _macho(executable_id))
    dsym = root / MACOS_DSYM
    _write_dsym_fixture(dsym, executable_id)
    _hash_file(dsym)
    linux_archive = root / PLATFORMS["linux-x64"][0]
    _tar_xz(linux_archive, {name: _elf(debug_id) for name in ("SAGA", "SAGARemovalHelper", "Updater")})
    linux_symbols = root / LINUX_SYMBOLS
    _tar_xz(linux_symbols, {f"{name}.debug": _elf(debug_id) for name in ("SAGA", "SAGARemovalHelper", "Updater")})
    _hash_file(linux_symbols)
    windows_archive = root / PLATFORMS["windows-x64"][0]
    with ZipFile(windows_archive, "w") as package:
        package.writestr("SAGA.exe", _pe(executable_id, 3))
    windows_symbols = root / WINDOWS_SYMBOLS
    with ZipFile(windows_symbols, "w") as package:
        package.writestr("SAGA.pdb", _pdb(executable_id, 3))
    _hash_file(windows_symbols)


class ReleaseInstallerTests(unittest.TestCase):
    def test_removal_inventory_covers_only_bundle_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / PLATFORMS["macos-arm64"][0]
            files = [
                "Contents/Info.plist", "Contents/MacOS/SAGA",
                "Contents/Helpers/SAGARemovalHelper", "Contents/Resources/Telegram.rcc",
                "Contents/Resources/SAGA.icns", "Contents/Resources/LICENSE-SQLCipher.txt",
                "Contents/_CodeSignature/CodeResources",
            ]
            manifest = "Contents/Resources/BuildManifest.json"
            with ZipFile(archive, "w") as package:
                for file in files:
                    package.writestr("SAGA.app/" + file, b"fixture")
                package.writestr("SAGA.app/" + manifest, json.dumps({
                    "schema_version": 1, "platform": "macos-arm64",
                    "package": {"removal_inventory": files + [manifest]},
                }))
            verify_package(archive, "macos-arm64")
            with ZipFile(archive, "a") as package:
                package.writestr("SAGA.app/Contents/Resources/local-export.txt", b"private")
            with self.assertRaisesRegex(RuntimeError, "differs from its removal inventory"):
                verify_package(archive, "macos-arm64")

    def test_requires_native_icon_in_the_macos_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / PLATFORMS["macos-arm64"][0]
            with ZipFile(archive, "w") as package:
                package.writestr("SAGA.app/Contents/Info.plist", b"plist")
                package.writestr("SAGA.app/Contents/MacOS/SAGA", b"binary")
                package.writestr("SAGA.app/Contents/Resources/Telegram.rcc", b"resources")
                package.writestr("SAGA.app/Contents/Helpers/SAGARemovalHelper", b"helper")
                package.writestr("SAGA.app/Contents/Resources/LICENSE-SQLCipher.txt", b"license")
                package.writestr(
                    "SAGA.app/Contents/Resources/BuildManifest.json",
                    json.dumps({"schema_version": 1, "platform": "macos-arm64"}),
                )
            with self.assertRaisesRegex(RuntimeError, r"SAGA\.icns"):
                verify_package(archive, "macos-arm64")

            with ZipFile(archive, "a") as package:
                package.writestr("SAGA.app/Contents/Resources/SAGA.icns", b"icns")
            self.assertEqual(verify_package(archive, "macos-arm64")["platform"], "macos-arm64")

    def test_checks_both_macos_version_fields_independently(self):
        matches = {"CFBundleShortVersionString": "7.5.2", "CFBundleVersion": "7.5.2"}
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / PLATFORMS["macos-arm64"][0]
            for wrong in (None, "CFBundleShortVersionString", "CFBundleVersion"):
                plist = matches.copy()
                if wrong:
                    plist[wrong] = "7.4.3"
                with ZipFile(archive, "w") as package:
                    package.writestr("SAGA.app/Contents/Info.plist", plistlib.dumps(plist))
                if wrong:
                    with self.subTest(field=wrong):
                        with self.assertRaisesRegex(RuntimeError, wrong):
                            verify_macos_version(archive, "7.5.2")
                else:
                    verify_macos_version(archive, "7.5.2")

    def test_requires_the_dmg_verified_by_the_mac_build(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = {"commit": "a" * 40, "workflow_run_id": "42", "workflow_run_attempt": "1"}
            args = Namespace(directory=root, source_sha=source["commit"], run_id="42", run_attempt="1")
            _write_release_fixtures(root)
            with patch("build_artifact.verify_package", return_value={"source": source}):
                with self.assertRaises(FileNotFoundError):
                    verify_release(args)

                installer = root / MACOS_INSTALLER
                installer.write_bytes(b"verified disk image")
                (root / f"{MACOS_INSTALLER}.sha256").write_text(
                    sha256(installer.read_bytes()).hexdigest() + "\n",
                )
                verify_release(args)

                installer.write_bytes(b"different disk image")
                with self.assertRaisesRegex(RuntimeError, "does not match the checksum"):
                    verify_release(args)

    def test_requires_macos_dsym_matching_the_executable_uuid(self):
        self.assertEqual({bytes(range(16)).hex().upper()}, macho_uuids(_macho(bytes(range(16)))))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / PLATFORMS["macos-arm64"][0]
            with ZipFile(archive, "w") as package:
                package.writestr("SAGA.app/Contents/MacOS/SAGA", _macho(bytes(range(16))))
            dsym = root / MACOS_DSYM
            checksum = root / f"{MACOS_DSYM}.sha256"
            _write_dsym_fixture(dsym, bytes(range(1, 17)))
            checksum.write_text(sha256(dsym.read_bytes()).hexdigest() + "\n")
            with self.assertRaisesRegex(RuntimeError, "does not match the built executable UUID"):
                verify_macos_dsym(archive, dsym, checksum)
            _write_dsym_fixture(dsym, bytes(range(16)))
            checksum.write_text(sha256(dsym.read_bytes()).hexdigest() + "\n")
            verify_macos_dsym(archive, dsym, checksum)
            checksum.write_text(("0" * 64) + "\n")
            with self.assertRaisesRegex(RuntimeError, "does not match the checksum"):
                verify_macos_dsym(archive, dsym, checksum)


    def test_release_accepts_artifacts_from_earlier_attempts_of_same_run(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _write_release_fixtures(root)
            installer = root / MACOS_INSTALLER
            installer.write_bytes(b"verified disk image")
            (root / f"{MACOS_INSTALLER}.sha256").write_text(
                sha256(installer.read_bytes()).hexdigest() + "\n",
            )
            base = {"commit": "a" * 40, "workflow_run_id": "42"}
            args = Namespace(
                directory=root,
                source_sha=base["commit"],
                run_id="42",
                run_attempt="6",
            )
            with patch(
                "build_artifact.verify_package",
                return_value={"source": {**base, "workflow_run_attempt": "1"}},
            ):
                verify_release(args)
            with patch(
                "build_artifact.verify_package",
                return_value={"source": {**base, "workflow_run_attempt": "7"}},
            ):
                with self.assertRaisesRegex(RuntimeError, "workflow_run_attempt"):
                    verify_release(args)


    def test_linux_and_windows_symbols_must_match_binaries(self):
        build_id = bytes(range(16))
        self.assertEqual(build_id.hex().upper(), elf_build_id(_elf(build_id)))
        self.assertEqual(("00112233445566778899AABBCCDDEEFF", 3), pe_codeview(_pe(bytes.fromhex("00112233445566778899aabbccddeeff"), 3)))
        self.assertEqual(("00112233445566778899AABBCCDDEEFF", 3), pdb_guid_age(_pdb(bytes.fromhex("00112233445566778899aabbccddeeff"), 3)))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = root / PLATFORMS["linux-x64"][0]
            _tar_xz(app, {name: _elf(build_id) for name in ("SAGA", "SAGARemovalHelper", "Updater")})
            symbols = root / LINUX_SYMBOLS
            wrong = bytes(range(1, 17))
            _tar_xz(symbols, {f"{name}.debug": _elf(wrong) for name in ("SAGA", "SAGARemovalHelper", "Updater")})
            _hash_file(symbols)
            checksum = root / f"{LINUX_SYMBOLS}.sha256"
            with self.assertRaisesRegex(RuntimeError, "Linux debug symbols for SAGA"):
                verify_linux_symbols(app, symbols, checksum)
            _tar_xz(symbols, {f"{name}.debug": _elf(build_id) for name in ("SAGA", "SAGARemovalHelper", "Updater")})
            _hash_file(symbols)
            verify_linux_symbols(app, symbols, checksum)

            windows_app = root / PLATFORMS["windows-x64"][0]
            with ZipFile(windows_app, "w") as package:
                package.writestr("SAGA.exe", _pe(build_id, 3))
            pdb = root / WINDOWS_SYMBOLS
            with ZipFile(pdb, "w") as package:
                package.writestr("SAGA.pdb", _pdb(wrong, 3))
            _hash_file(pdb)
            pdb_checksum = root / f"{WINDOWS_SYMBOLS}.sha256"
            with self.assertRaisesRegex(RuntimeError, "does not match SAGA.exe"):
                verify_windows_symbols(windows_app, pdb, pdb_checksum)
            with ZipFile(pdb, "w") as package:
                package.writestr("SAGA.pdb", _pdb(build_id, 3))
            _hash_file(pdb)
            verify_windows_symbols(windows_app, pdb, pdb_checksum)


class SubmoduleRevisionTests(unittest.TestCase):
    def test_parses_paths_with_spaces_and_parentheses_from_nul_records(self):
        sha = b"1" * 40
        output = b"160000 " + sha + b" 0\tlibraries/source (mirror)\0"

        self.assertEqual(_parse_gitlinks(output), [(b"libraries/source (mirror)", sha)])

    def test_rejects_malformed_trailing_git_index_record(self):
        sha = b"a" * 40
        output = b"160000 " + sha + b" 0\tvalid/path\0trailing garbage"

        with self.assertRaisesRegex(RuntimeError, "Could not safely parse tracked submodule paths"):
            _parse_gitlinks(output)

    def test_rejects_conflicted_gitlink_stages(self):
        sha = b"a" * 40
        other = b"b" * 40
        output = (
            b"160000 " + sha + b" 1\tmodule\0"
            b"160000 " + other + b" 2\tmodule\0"
        )

        with self.assertRaisesRegex(RuntimeError, "unresolved merge"):
            _parse_gitlinks(output)

    def test_reads_recursive_gitlinks_and_effective_dirty_revision(self):
        with tempfile.TemporaryDirectory(prefix="artifact-submodules-") as temporary:
            root = Path(temporary) / "root"
            outer_source = Path(temporary) / "outer-source"
            inner_source = Path(temporary) / "inner-source"
            _init_repo(inner_source, "inner")
            _init_repo(outer_source, "outer")
            _git(outer_source, "-c", "protocol.file.allow=always", "submodule",
                "add", "-q", str(inner_source), "nested (helper)")
            _git(outer_source, "add", ".gitmodules", "nested (helper)")
            _git(outer_source, "commit", "-qm", "add nested submodule")

            _init_repo(root, "root")
            _git(root, "-c", "protocol.file.allow=always", "submodule", "add", "-q",
                str(outer_source), "modules/outer (source)")
            _git(root, "add", ".gitmodules", "modules/outer (source)")
            _git(root, "commit", "-qm", "add outer submodule")
            _git(root, "-c", "protocol.file.allow=always", "submodule", "update",
                "--init", "--recursive")

            clean = submodule_revisions(root)
            self.assertEqual(
                {entry["path"] for entry in clean},
                {
                    "modules/outer (source)",
                    "modules/outer (source)/nested (helper)",
                },
            )
            self.assertTrue(all(entry["gitlink_match"] for entry in clean))

            checked_out_outer = root / "modules/outer (source)"
            _git(checked_out_outer, "config", "user.name", "CI Test")
            _git(checked_out_outer, "config", "user.email", "ci-test@example.invalid")
            (checked_out_outer / "change.txt").write_text("advanced\n")
            _git(checked_out_outer, "add", "change.txt")
            _git(checked_out_outer, "commit", "-qm", "advance checked-out submodule")

            dirty = submodule_revisions(root)
            dirty_outer = next(
                entry for entry in dirty
                if entry["path"] == "modules/outer (source)")
            clean_outer = next(
                entry for entry in clean
                if entry["path"] == "modules/outer (source)")
            self.assertFalse(dirty_outer["gitlink_match"])
            self.assertNotEqual(dirty_outer["actual_sha"], clean_outer["actual_sha"])

    def test_rejects_uninitialized_path_that_resolves_to_parent_repo(self):
        with tempfile.TemporaryDirectory(prefix="artifact-submodule-missing-") as temporary:
            root = Path(temporary) / "root"
            child_source = Path(temporary) / "child-source"
            _init_repo(child_source, "child")
            _init_repo(root, "root")
            _git(root, "-c", "protocol.file.allow=always", "submodule", "add", "-q",
                str(child_source), "modules/child")
            _git(root, "add", ".gitmodules", "modules/child")
            _git(root, "commit", "-qm", "add submodule")
            uninitialized = Path(temporary) / "uninitialized"
            subprocess.run(
                ["git", "clone", "-q", "--no-recurse-submodules", str(root), str(uninitialized)],
                check=True,
                stderr=subprocess.PIPE,
            )
            (uninitialized / "modules/child").mkdir(parents=True, exist_ok=True)

            with self.assertRaisesRegex(RuntimeError, "Submodule is not initialized"):
                submodule_revisions(uninitialized)

    def test_records_only_the_known_uninitialized_test262_gitlink(self):
        with tempfile.TemporaryDirectory(prefix="artifact-optional-submodule-") as temporary:
            root = Path(temporary) / "root"
            widget_source = Path(temporary) / "widget-source"
            quickjs_source = Path(temporary) / "quickjs-source"
            test262_source = Path(temporary) / "test262-source"
            path = "Telegram/ThirdParty/widget-sandbox/packages/ios/Sources/CQuickJS/quickjs/test262"

            _init_repo(test262_source, "test262")
            _init_repo(quickjs_source, "quickjs")
            _git(quickjs_source, "-c", "protocol.file.allow=always", "submodule",
                "add", "-q", str(test262_source), "test262")
            _git(quickjs_source, "config", "-f", ".gitmodules",
                "submodule.test262.update", "none")
            _git(quickjs_source, "-c", "protocol.file.allow=always", "submodule",
                "add", "-q", str(test262_source), "required")
            _git(quickjs_source, "add", ".gitmodules", "test262", "required")
            _git(quickjs_source, "commit", "-qm", "add test suite and required fixture")

            _init_repo(widget_source, "widget-sandbox")
            quickjs_path = "packages/ios/Sources/CQuickJS/quickjs"
            _git(widget_source, "-c", "protocol.file.allow=always", "submodule",
                "add", "-q", str(quickjs_source), quickjs_path)
            _git(widget_source, "add", ".gitmodules", quickjs_path)
            _git(widget_source, "commit", "-qm", "add QuickJS")

            _init_repo(root, "root")
            widget_path = "Telegram/ThirdParty/widget-sandbox"
            _git(root, "-c", "protocol.file.allow=always", "submodule",
                "add", "-q", str(widget_source), widget_path)
            _git(root, "add", ".gitmodules", widget_path)
            _git(root, "commit", "-qm", "add widget sandbox")
            _git(root, "-c", "protocol.file.allow=always", "submodule", "update",
                "--init", "--", widget_path)
            _git(root / widget_path, "-c", "protocol.file.allow=always", "submodule",
                "update", "--init", "--", quickjs_path)
            quickjs_checkout = root / widget_path / quickjs_path
            _git(quickjs_checkout, "-c", "protocol.file.allow=always", "submodule",
                "update", "--init", "--", "required")

            entry = next(item for item in submodule_revisions(root) if item["path"] == path)
            expected = _git(quickjs_source, "ls-tree", "HEAD", "test262").split()[2]
            self.assertEqual(entry, {
                "path": path,
                "expected_sha": expected,
                "actual_sha": None,
                "initialized": False,
                "gitlink_match": None,
            })

            _git(quickjs_checkout, "submodule", "deinit", "-f", "--", "required")
            with self.assertRaisesRegex(RuntimeError, "Submodule is not initialized"):
                submodule_revisions(root)


def _git(directory: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(directory), *arguments],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        command = " ".join(arguments)
        raise RuntimeError(f"git {command} failed: {result.stderr.strip()}")
    return result.stdout


def _init_repo(directory: Path, name: str) -> None:
    directory.mkdir(parents=True)
    _git(directory, "init", "-q")
    _git(directory, "config", "user.name", "CI Test")
    _git(directory, "config", "user.email", "ci-test@example.invalid")
    (directory / "README").write_text(name + "\n")
    _git(directory, "add", "README")
    _git(directory, "commit", "-qm", "initial")


if __name__ == "__main__":
    unittest.main()
