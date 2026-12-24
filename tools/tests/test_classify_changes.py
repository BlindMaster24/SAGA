#!/usr/bin/env python3
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("classify_changes", ROOT / "tools" / "ci" / "classify_changes.py")
mod = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(mod)


class ClassifyTests(unittest.TestCase):
    def test_docs_ci_tooling_do_not_build(self):
        for path in ("docs/releasing.md", ".github/workflows/build.yml", ".opencode/README.md", "tasks/README.md", "tools/ci/prune_caches.py", "README.md", "AGENTS.md"):
            self.assertFalse(mod.needs_client_build([path]), path)

    def test_client_paths_build(self):
        for path in ("Telegram/SourceFiles/core/application.cpp", "CMakeLists.txt", "cmake/foo.cmake", "lib/xdg/com.blindmaster24.saga.desktop", "Telegram/Resources/langs/lang.strings", ".gitmodules", "unknown.txt"):
            self.assertTrue(mod.needs_client_build([path]), path)

    def test_mixed_changes_build(self):
        self.assertTrue(mod.needs_client_build(["README.md", "Telegram/SourceFiles/main.cpp"]))

    def test_empty_or_missing_defaults_to_build(self):
        self.assertTrue(mod.needs_client_build([]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
