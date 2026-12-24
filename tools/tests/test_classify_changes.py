#!/usr/bin/env python3
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("classify_changes", ROOT / "tools" / "ci" / "classify_changes.py")
mod = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mod
assert SPEC.loader
SPEC.loader.exec_module(mod)


class ClassifyTests(unittest.TestCase):
    def test_no_subprocess_dependency(self):
        source = (ROOT / "tools" / "ci" / "classify_changes.py").read_text(encoding="utf-8")
        self.assertNotIn("import subprocess", source)
        self.assertNotIn("subprocess.", source)

    def test_actual_repo_cmake_graph(self):
        scope = mod.discover_build_scope(ROOT)
        self.assertTrue(scope.trusted)
        for path in (
            "Telegram/SourceFiles/core/application.cpp",
            "Telegram/Resources/langs/lang.strings",
            "cmake/options.cmake",
            "CMakeLists.txt",
            "lib/xdg/com.blindmaster24.saga.desktop",
            "lib/xdg/com.blindmaster24.saga.service",
            "changelog.txt",
            ".gitmodules",
        ):
            matched, reason = scope.matches(path)
            self.assertTrue(matched, f"{path}: {reason}")
        for path in (
            "README.md",
            "README-RU.md",
            "AGENTS.md",
            "REVIEW.md",
            "docs/releasing.md",
            ".github/workflows/build.yml",
            ".github/ci/prune_caches.py",
            ".opencode/README.md",
            "tasks/README.md",
            "tools/ci/classify_changes.py",
            "tools/tests/test_classify_changes.py",
        ):
            matched, reason = scope.matches(path)
            self.assertFalse(matched, f"{path}: {reason}")

    def test_synthetic_cmake_graph(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "CMakeLists.txt").write_text(
                'project(Demo LANGUAGES CXX)\n'
                'set(ENGINE_ROOT "engine")\n'
                'add_subdirectory(${ENGINE_ROOT})\n'
                'include(shared/options.cmake)\n'
                'configure_file("assets/app.conf" "${CMAKE_BINARY_DIR}/app.conf" @ONLY)\n'
                'file(GLOB EXTRA "data/*.json")\n',
                encoding="utf-8",
            )
            (root / "engine").mkdir()
            (root / "engine/CMakeLists.txt").write_text("add_executable(app main.cpp)\n", encoding="utf-8")
            (root / "engine/main.cpp").write_text("int main() { return 0; }\n", encoding="utf-8")
            (root / "shared").mkdir()
            (root / "shared/options.cmake").write_text("set(OPTION ON)\n", encoding="utf-8")
            (root / "assets").mkdir()
            (root / "assets/app.conf").write_text("key=value\n", encoding="utf-8")
            (root / "data").mkdir()
            (root / "data/locale.json").write_text("{}\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs/readme.md").write_text("docs\n", encoding="utf-8")
            (root / ".github").mkdir()
            (root / ".github/build.yml").write_text("name: x\n", encoding="utf-8")
            (root / "README.md").write_text("docs\n", encoding="utf-8")
            (root / ".gitmodules").write_text('[submodule "engine/sub"]\n\tpath = engine/sub\n', encoding="utf-8")
            scope = mod.discover_build_scope(root)
            self.assertTrue(scope.trusted)
            for path in (
                "CMakeLists.txt", "engine/main.cpp", "engine/CMakeLists.txt",
                "shared/options.cmake", "assets/app.conf", "data/locale.json",
                ".gitmodules", "engine/sub/file.cpp",
            ):
                matched, reason = scope.matches(path)
                self.assertTrue(matched, f"{path}: {reason}")
            for path in ("docs/readme.md", ".github/build.yml", "README.md", "notes/design.md"):
                matched, reason = scope.matches(path)
                self.assertFalse(matched, f"{path}: {reason}")

    def test_classify_mixes_and_conservative_fallbacks(self):
        build, details = mod.classify(["README.md", "Telegram/SourceFiles/main.cpp"], ROOT)
        self.assertTrue(build)
        self.assertEqual(len(details), 2)
        build, _ = mod.classify(["README.md"], ROOT)
        self.assertFalse(build)
        build, _ = mod.classify([], ROOT)
        self.assertTrue(build)
        build, _ = mod.classify([], ROOT, force_build=True)
        self.assertTrue(build)
        with tempfile.TemporaryDirectory() as raw:
            build, _ = mod.classify(["anything.txt"], Path(raw))
            self.assertTrue(build)


if __name__ == "__main__":
    unittest.main(verbosity=2)
