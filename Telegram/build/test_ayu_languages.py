#!/usr/bin/env python3
"""Tests for the Ayu translation validator and publisher."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ayu_languages as ayu  # noqa: E402

LANG_STRINGS = (
    '"ayu_Hello" = "Hello";\n'
    '"ayu_Count#one" = "{count} item";\n'
    '"ayu_Count#other" = "{count} items";\n'
    '"ayu_Percent" = "%1 of %2";\n'
    '"lng_sleepy_preferences" = "SleepyGram Preferences";\n'
    '"lng_other" = "Other";\n'
)

VALID_INDEX = {
    "schema": 1,
    "locales": {
        "ru": {
            "aliases": ["ru-ru"],
            "plural": ["one", "few", "many", "other"],
        }
    },
}

VALID_RU = {
    "ayu_Hello": "Привет",
    "ayu_Count#one": "{count} предмет",
    "ayu_Count#few": "{count} предмета",
    "ayu_Count#many": "{count} предметов",
    "ayu_Count#other": "{count} предмета",
    "ayu_Percent": "%1 из %2",
    "lng_sleepy_preferences": "Настройки SleepyGram",
}


class TranslationFixture:
    def __init__(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ayu = self.root / "Telegram/Resources/langs/ayu"
        self.ayu.mkdir(parents=True)
        (self.root / "Telegram/Resources/langs/lang.strings").write_text(
            LANG_STRINGS, encoding="utf-8", newline="\n"
        )
        self.write_index(VALID_INDEX)
        self.write_locale("ru", VALID_RU)

    def close(self) -> None:
        self.temp.cleanup()

    def write_index(self, value: dict) -> None:
        (self.ayu / "index.json").write_text(
            json.dumps(value, ensure_ascii=False), encoding="utf-8", newline="\n"
        )

    def write_locale(self, locale: str, value: dict) -> None:
        (self.ayu / f"{locale}.json").write_text(
            json.dumps(value, ensure_ascii=False), encoding="utf-8", newline="\n"
        )

    def write_raw_locale(self, locale: str, content: bytes) -> None:
        (self.ayu / f"{locale}.json").write_bytes(content)


class AyuLanguagesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = TranslationFixture()

    def tearDown(self) -> None:
        self.fixture.close()

    def assertInvalid(self) -> None:
        with self.assertRaises(ayu.ValidationError):
            ayu.validate_repo(self.fixture.root)

    def test_valid_repository(self) -> None:
        index, packs = ayu.validate_repo(self.fixture.root)
        self.assertEqual(set(index["locales"]), {"ru"})
        self.assertEqual(set(packs), {"ru"})
        self.assertEqual(json.loads(packs["ru"]), VALID_RU)

    def test_missing_key(self) -> None:
        data = dict(VALID_RU)
        del data["ayu_Hello"]
        self.fixture.write_locale("ru", data)
        self.assertInvalid()

    def test_missing_plural_form(self) -> None:
        data = dict(VALID_RU)
        del data["ayu_Count#many"]
        self.fixture.write_locale("ru", data)
        self.assertInvalid()

    def test_placeholder_mismatch(self) -> None:
        data = dict(VALID_RU)
        data["ayu_Count#one"] = "предмет"
        self.fixture.write_locale("ru", data)
        self.assertInvalid()

    def test_percent_placeholder_mismatch(self) -> None:
        data = dict(VALID_RU)
        data["ayu_Percent"] = "%1 из %3"
        self.fixture.write_locale("ru", data)
        self.assertInvalid()

    def test_legacy_placeholder_rejected(self) -> None:
        data = dict(VALID_RU)
        data["ayu_Percent"] = "%1$s из %2$s"
        self.fixture.write_locale("ru", data)
        self.assertInvalid()

    def test_duplicate_json_key_rejected(self) -> None:
        raw = (
            '{"ayu_Hello":"A","ayu_Hello":"B","ayu_Count#one":"{count}",'
            '"ayu_Count#few":"{count}","ayu_Count#many":"{count}",'
            '"ayu_Count#other":"{count}","ayu_Percent":"%1 %2"}'
        ).encode("utf-8")
        self.fixture.write_raw_locale("ru", raw)
        self.assertInvalid()

    def test_utf8_bom_rejected(self) -> None:
        raw = b"\xef\xbb\xbf" + json.dumps(
            VALID_RU, ensure_ascii=False
        ).encode("utf-8")
        self.fixture.write_raw_locale("ru", raw)
        self.assertInvalid()

    def test_non_ayu_key_rejected(self) -> None:
        data = dict(VALID_RU)
        data["lng_other"] = "Другое"
        self.fixture.write_locale("ru", data)
        self.assertInvalid()

    def test_unknown_plural_form_rejected(self) -> None:
        index = json.loads(json.dumps(VALID_INDEX))
        index["locales"]["ru"]["plural"] = ["one"]
        self.fixture.write_index(index)
        self.assertInvalid()

    def test_alias_collision_rejected(self) -> None:
        index = json.loads(json.dumps(VALID_INDEX))
        index["locales"]["en"] = {"aliases": ["ru-ru"], "plural": ["one", "other"]}
        self.fixture.write_index(index)
        self.fixture.write_locale("en", {"ayu_Hello": "Hello"})
        self.assertInvalid()

    def test_extra_locale_file_rejected(self) -> None:
        self.fixture.write_locale("de", VALID_RU)
        self.assertInvalid()

    def test_publish_content_addressed_channel(self) -> None:
        channel = self.fixture.root / "channel"
        first = ayu.publish(self.fixture.root, channel, source="abc")
        manifest_path = channel / "manifest.json"
        self.assertTrue(manifest_path.exists())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], 1)
        self.assertEqual(manifest["source"], "abc")
        entry = manifest["locales"]["ru"]
        raw = (self.fixture.ayu / "ru.json").read_bytes()
        self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(entry["size"], len(raw))
        pack = channel / "packs" / f"{entry['sha256']}.json"
        self.assertEqual(pack.read_bytes(), raw)
        self.assertEqual(first["revision"], manifest["revision"])

        data = dict(VALID_RU)
        data["ayu_Hello"] = "Привет!"
        self.fixture.write_locale("ru", data)
        second = ayu.publish(self.fixture.root, channel, source="def")
        self.assertGreater(second["revision"], first["revision"])
        self.assertTrue((channel / "packs" / f"{entry['sha256']}.json").exists())

    def test_publish_rejects_lower_revision(self) -> None:
        channel = self.fixture.root / "channel"
        ayu.publish(self.fixture.root, channel, revision=100)
        with self.assertRaises(ayu.ValidationError):
            ayu.publish(self.fixture.root, channel, revision=100)


if __name__ == "__main__":
    unittest.main()
