#!/usr/bin/env python3
import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("prune_caches", ROOT / "tools" / "ci" / "prune_caches.py")
prune = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(prune)


def cache(cid, key, created, ref="refs/heads/dev", size=100):
    return {"id": cid, "key": key, "ref": ref, "sizeInBytes": size, "createdAt": created, "lastAccessedAt": created}


class PruneTests(unittest.TestCase):
    now = datetime(2026, 12, 24, tzinfo=timezone.utc)

    def test_keeps_newest_windows_libraries_and_third_party(self):
        caches = [
            cache(1, "windows-x64-libraries-v2-A", "2026-12-20T00:00:00Z"),
            cache(2, "windows-x64-libraries-v2-B", "2026-12-24T00:00:00Z"),
            cache(3, "windows-x64-third-party-A", "2026-12-20T00:00:00Z"),
            cache(4, "windows-x64-third-party-B", "2026-12-24T00:00:00Z"),
        ]
        keep, delete = prune.select_caches(caches, now=self.now)
        self.assertEqual({c["id"] for c in keep}, {2, 4})
        self.assertEqual({c["id"] for c, _ in delete}, {1, 3})

    def test_keeps_only_newest_buildx(self):
        caches = [
            cache(1, "linux-x64-buildx-old", "2026-12-23T00:00:00Z"),
            cache(2, "linux-x64-buildx-new", "2026-12-24T00:00:00Z"),
        ]
        keep, delete = prune.select_caches(caches, now=self.now)
        self.assertEqual([c["id"] for c in keep], [2])
        self.assertEqual([c["id"] for c, _ in delete], [1])

    def test_ccache_keeps_two_fresh_periods(self):
        caches = [
            cache(1, "linux-x64-ccache-v1-a-202645", "2026-12-01T00:00:00Z"),
            cache(2, "linux-x64-ccache-v1-a-202650", "2026-12-15T00:00:00Z"),
            cache(3, "linux-x64-ccache-v1-a-202651", "2026-12-20T00:00:00Z"),
            cache(4, "linux-x64-ccache-v1-a-202652", "2026-12-24T00:00:00Z"),
        ]
        keep, delete = prune.select_caches(caches, now=self.now)
        self.assertEqual({c["id"] for c in keep}, {3, 4})
        self.assertEqual({c["id"] for c, _ in delete}, {1, 2})

    def test_prunes_stale_non_dev_but_keeps_recent_and_unknown_dev(self):
        caches = [
            cache(1, "windows-x64-libraries-v2-old", "2026-12-01T00:00:00Z", ref="refs/heads/feature"),
            cache(2, "windows-x64-libraries-v2-new", "2026-12-23T00:00:00Z", ref="refs/heads/feature"),
            cache(3, "custom-cache", "2026-12-24T00:00:00Z"),
        ]
        keep, delete = prune.select_caches(caches, now=self.now)
        self.assertEqual({c["id"] for c in keep}, {2, 3})
        self.assertEqual({c["id"] for c, _ in delete}, {1})

    def test_macos_keeps_newest_only(self):
        caches = [
            cache(1, "macos-arm64-libraries-v3-old", "2026-12-01T00:00:00Z"),
            cache(2, "macos-arm64-libraries-v3-new", "2026-12-24T00:00:00Z"),
        ]
        keep, delete = prune.select_caches(caches, now=self.now)
        self.assertEqual([c["id"] for c in keep], [2])
        self.assertEqual([c["id"] for c, _ in delete], [1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
