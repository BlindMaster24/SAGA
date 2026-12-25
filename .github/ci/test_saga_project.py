#!/usr/bin/env python3
"""Repository contracts for SAGA Desktop.

Stdlib-only checks that run in the lightweight source preflight.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CYRILLIC = re.compile(r"[\u0400-\u04ff]")
CANONICAL_REPO = "https://github.com/BlindMaster24/SAGA"
OLD_REPO = "github.com/BlindMaster24/SleepyGram"


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class ProjectContractTests(unittest.TestCase):
    def test_canonical_repository_links(self) -> None:
        self.assertNotIn(OLD_REPO, read("README.md"))
        self.assertNotIn(OLD_REPO, read("README-RU.md"))
        self.assertNotIn(OLD_REPO, read(".github/CONTRIBUTING.md"))
        self.assertIn(CANONICAL_REPO, read("README.md"))
        self.assertIn(CANONICAL_REPO, read("README-RU.md"))
        config = read(".github/ISSUE_TEMPLATE/config.yml")
        for relative in re.findall(
            r"https://github\.com/BlindMaster24/SAGA/blob/dev/([^\s)\"']+)",
            config,
        ):
            self.assertTrue(
                (ROOT / relative).is_file(),
                f"missing linked file: {relative}",
            )
        for path in sorted((ROOT / ".github").rglob("*.yml")):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(OLD_REPO, text, str(path.relative_to(ROOT)))

    def test_public_mission_and_template_language(self) -> None:
        readme = read("README.md")
        readme_ru = read("README-RU.md")
        self.assertNotIn("sleepy_gram", readme)
        self.assertNotIn("sleepy_gram", readme_ru)
        settings_main = read("Telegram/SourceFiles/ayu/ui/settings/settings_main.cpp")
        self.assertIn('u"saga/releases"_q', settings_main)
        self.assertNotIn("sleepy_gram", settings_main)
        for phrase in ("blind", "low-vision", "Unigram", "MCP", "disabled by default"):
            self.assertIn(phrase, readme)
        for phrase in ("незряч", "слабовидящ", "Unigram", "MCP", "отключена по умолчанию"):
            self.assertIn(phrase, readme_ru)
        self.assertIn("more than an accessibility project", readme)
        self.assertIn("больше, чем проект доступности", readme_ru)
        self.assertIn("docs/features.md", readme)
        self.assertIn("docs/features.md", readme_ru)
        feature_guide = read("docs/features.md")
        for phrase in (
            "more than an accessibility project",
            "Ghost Mode",
            "Save Deleted Messages",
            "Reply Later",
            "SendGuard",
            "NotifyBatch",
            "shadow ban",
            "Message Shot",
            "Double Bottom",
        ):
            self.assertIn(phrase, feature_guide)
        for guide in ("AGENTS.md", ".github/CONTRIBUTING.md"):
            self.assertIn("docs/features.md", read(guide))
        for relative in (
            ".github/ISSUE_TEMPLATE/BUG_REPORT.yml",
            ".github/ISSUE_TEMPLATE/FEATURE_REQUEST.yml",
            ".github/ISSUE_TEMPLATE/config.yml",
            ".github/ISSUE_TEMPLATE/ACCESSIBILITY_REPORT.md",
            ".github/CONTRIBUTING.md",
            ".github/PULL_REQUEST_TEMPLATE.md",
            ".github/SECURITY.md",
            ".github/SUPPORT.md",
            ".github/CODE_OF_CONDUCT.md",
        ):
            text = read(relative)
            self.assertIsNone(CYRILLIC.search(text), f"English required: {relative}")
        for path in (ROOT / ".github" / "workflows").glob("*.yml"):
            self.assertIsNone(
                CYRILLIC.search(path.read_text(encoding="utf-8")),
                str(path),
            )

    def test_issue_forms_modern_structure(self) -> None:
        for name, marker in (
            ("BUG_REPORT.yml", "accessibility"),
            ("FEATURE_REQUEST.yml", "data_impact"),
        ):
            text = read(f".github/ISSUE_TEMPLATE/{name}")
            self.assertIn("name:", text)
            self.assertIn("description:", text)
            self.assertIn("body:", text)
            self.assertIn("validations:", text)
            self.assertIn("required: true", text)
            self.assertIn(marker, text)
            ids = re.findall(r"^\s+id:\s*(\S+)\s*$", text, re.MULTILINE)
            self.assertGreaterEqual(len(ids), 5, name)
            self.assertEqual(len(ids), len(set(ids)), f"duplicate ids in {name}")
        config = read(".github/ISSUE_TEMPLATE/config.yml")
        self.assertIn("blank_issues_enabled: false", config)
        self.assertIn("contact_links:", config)
        self.assertNotIn("Report a security vulnerability", config)  # GitHub adds the native entry when private reporting is enabled
        self.assertIn("security/advisories/new", read(".github/SECURITY.md"))
        self.assertIn(CANONICAL_REPO, config)

    def test_pull_request_template_contract(self) -> None:
        text = read(".github/PULL_REQUEST_TEMPLATE.md")
        for phrase in ("Summary", "Testing", "Accessibility", "Identity", "AI"):
            self.assertIn(phrase, text)
        self.assertGreater(len(text), 400)

    def test_skills_commands_and_agents(self) -> None:
        self.assertFalse((ROOT / ".agents").exists())
        skills = sorted((ROOT / ".opencode" / "skills").glob("*/SKILL.md"))
        skill_ids = {path.parent.name for path in skills}
        self.assertTrue({"telegram-accessibility", "saga-release"}.issubset(skill_ids))
        for path in skills:
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), str(path))
            header = text.split("---", 2)[1]
            self.assertIn("name:", header)
            self.assertIn("description:", header)
            self.assertGreater(len(text), 300)
        commands = list((ROOT / ".opencode" / "commands").glob("*.md"))
        self.assertGreaterEqual(len(commands), 2)
        for path in commands:
            self.assertGreater(len(path.read_text(encoding="utf-8")), 120)
        agents = read("AGENTS.md")
        self.assertIn(".opencode/skills/telegram-accessibility/SKILL.md", agents)
        for relative in ("AGENTS.md", "README.md", "README-RU.md", ".github/CONTRIBUTING.md"):
            self.assertNotIn(".agents/skills", read(relative))

    def test_workflow_and_release_contract(self) -> None:
        workflow = read(".github/workflows/build.yml")
        self.assertIn("default: macos-15", workflow)
        self.assertIn("|| 'macos-15'", workflow)
        self.assertIn("macos-26", workflow)
        self.assertIn(
            "SAGA_UPDATE_STABLE_KEY_PEM: ${{ secrets.SAGA_UPDATE_STABLE_KEY_PEM }}",
            workflow,
        )
        self.assertIn("description: Parallel compile jobs (Linux/Windows; macOS uses 2)", workflow)
        self.assertIn("default: '4'", workflow)
        self.assertIn("BUILD_JOBS: ${{ inputs.build_jobs || '4' }}", workflow)
        self.assertIn("BUILD_JOBS: '2'", workflow)
        self.assertIn("--parallel \"$BUILD_JOBS\" -- -k 0", workflow)
        self.assertIn("$env:BUILD_JOBS, '--', '-k', '0'", workflow)
        self.assertIn(
            "SAGA_UPDATE_PUBLIC_BUNDLE: ${{ vars.SAGA_UPDATE_PUBLIC_BUNDLE }}",
            workflow,
        )
        self.assertIn("environment: saga-release", workflow)
        self.assertNotIn("sleepygram-release", workflow)
        self.assertNotIn("SLEEPYGRAM_UPDATE_STABLE_KEY_PEM", workflow)
        self.assertIn("test_ayu_languages.py", workflow)
        self.assertIn("ayu_languages.py --root .", workflow)
        self.assertIn("test_saga_project.py", workflow)
        self.assertIn("test_ci_watch.py", workflow)
        self.assertIn("tools/ci/classify_changes.py", workflow)
        self.assertIn("test_classify_changes.py", workflow)
        self.assertIn("client-build: ${{ steps.changes.outputs.client-build }}", workflow)
        self.assertIn("needs.preflight.outputs.client-build == 'true'", workflow)
        self.assertIn("--force-build", workflow)
        self.assertIn("git diff --name-only", workflow)
        guide = read(".github/ci/README.md")
        self.assertIn("CMake build graph", guide)
        classifier = read("tools/ci/classify_changes.py")
        self.assertNotIn("NON_CLIENT_PREFIXES", classifier)
        self.assertNotIn("import subprocess", classifier)
        ci_watch = read(".github/workflows/ci-watch.yml")
        self.assertIn("workflow_run:", ci_watch)
        self.assertIn("workflows: [\"Build SAGA\"]", ci_watch)
        self.assertIn("tools/ci/watch_ci.py", ci_watch)
        self.assertIn("--heal-only --auto-rerun-cancelled --skip-if-not-latest", ci_watch)
        self.assertIn("actions: write", ci_watch)
        self.assertIn("SAGA_CI_CCACHE", workflow)
        self.assertIn("SAGA_MAC_TG_OWT_ARM64_RELEASE", workflow)
        self.assertNotIn("SLEEPYGRAM_CI_CCACHE", workflow)
        self.assertNotIn("SLEEPYGRAM_MAC_TG_OWT_ARM64_RELEASE", workflow)
        self.assertIn("test_saga_migration.cpp", workflow)
        self.assertIn("Telegram/ThirdParty/GSL", workflow)
        self.assertIn("Test SAGA legacy profile migration", workflow)
        self.assertIn("persist-credentials: false", workflow)

    def test_compatibility_and_migration_contract(self) -> None:
        version = read("Telegram/SourceFiles/core/version.h")
        self.assertIn('AppId = "{C36DD448-0DD7-4EEF-B2AB-EE4DD490D378}"_cs', version)
        self.assertIn('AppName = "SAGA Desktop"_cs', version)
        self.assertIn('AppFile = "SAGA"_cs', version)
        self.assertIn('AppDataName = "SAGA Desktop"_cs', version)
        self.assertIn('AppDataNameOld = "SleepyGram Desktop"_cs', version)
        self.assertNotIn("09F8EFBD-99A0-4326-9A2F-2694574B75CB", version)
        migration = ROOT / "Telegram/SourceFiles/core/saga_data_migration.cpp"
        self.assertTrue(migration.is_file())
        self.assertTrue((ROOT / "Telegram/SourceFiles/core/saga_data_migration.h").is_file())
        self.assertTrue((ROOT / "tools/tests/test_saga_migration.cpp").is_file())
        migration_text = migration.read_text(encoding="utf-8")
        for phrase in (
            "AyuGram Desktop",
            "AyuGramDesktop",
            "SleepyGramDesktop",
            "LegacyDirectories",
            "MigrateLegacyData",
        ):
            self.assertIn(phrase, migration_text)
        logs = read("Telegram/SourceFiles/logs.cpp")
        self.assertIn("MigrateLegacyData(cWorkingDir(), psAppDataPath())", logs)
        cmake = read("Telegram/CMakeLists.txt")
        self.assertIn("core/saga_data_migration.cpp", cmake)
        self.assertIn("core/saga_data_migration.h", cmake)
        setup = read("Telegram/build/setup.iss")
        self.assertIn("C36DD448-0DD7-4EEF-B2AB-EE4DD490D378", setup)
        self.assertNotIn("09F8EFBD-99A0-4326-9A2F-2694574B75CB", setup)
        self.assertIn("UsePreviousAppDir=no", setup)
        self.assertIn("SAGA Desktop", setup)
        self.assertIn('set(bundle_identifier "com.blindmaster24.saga")', cmake)
        self.assertNotIn("com.sleepygram.desktop", cmake)
        for name in ("desktop", "service", "metainfo.xml"):
            self.assertTrue((ROOT / f"lib/xdg/com.blindmaster24.saga.{name}").is_file())
        url = read("Telegram/SourceFiles/core/local_url_handlers.cpp")
        for alias in (
            "sleepysettings",
            "sagasettings",
            "ayusettings",
            "sleepySettings",
            "sagaSettings",
            "ayuSettings",
            "exteraSettings",
        ):
            self.assertIn(alias, url)
        self.assertIn("tg://sagasettings?", url)
        settings = read("Telegram/SourceFiles/ayu/ayu_settings.cpp")
        self.assertIn('format != "SAGA.settings"', settings)
        self.assertIn('format != "SleepyGram.settings"', settings)
        self.assertIn('{ "format", "SAGA.settings" }', settings)
        prefs = read("Telegram/SourceFiles/ayu/features/reply_later/reply_later.cpp")
        self.assertIn('sleepygram.replyLater.v1', prefs)
        links = read("Telegram/SourceFiles/ayu/ui/settings/settings_ayu_utils.cpp")
        self.assertIn("https://t.me/sagaSettings?s=", links)
        updater = read("tools/tests/test_saga_updater.py")
        self.assertIn("com.blindmaster24.saga", updater)
        self.assertIn(".saga-update", updater)
        for relative, phrases in (
            (
                "README.md",
                (
                    "com.blindmaster24.saga",
                    "BlindMaster24.SAGA",
                    "SleepyGram Desktop",
                    "AyuGram Desktop",
                    "SleepyGram.settings",
                    "SAGA.settings",
                    "sleepygram.*",
                    "sleepy-preferences",
                    "sleepysettings",
                    "ayusettings",
                    "sleepySettings",
                    "ayuSettings",
                    "exteraSettings",
                    "tg://sagasettings",
                    "Compatibility and migrations",
                ),
            ),
            (
                "README-RU.md",
                (
                    "com.blindmaster24.saga",
                    "BlindMaster24.SAGA",
                    "SleepyGram Desktop",
                    "AyuGram Desktop",
                    "SleepyGram.settings",
                    "SAGA.settings",
                    "sleepygram.*",
                    "sleepy-preferences",
                    "sleepysettings",
                    "ayusettings",
                    "sleepySettings",
                    "ayuSettings",
                    "exteraSettings",
                    "tg://sagasettings",
                    "Совместимость и миграции",
                ),
            ),
        ):
            text = read(relative)
            for phrase in phrases:
                self.assertIn(phrase, text, f"{relative}: {phrase}")
            self.assertNotIn("No migration", text)
            self.assertNotIn("Никакой миграции", text)
            self.assertNotIn("clean identity", text)
        self.assertNotIn("com.sleepygram.desktop", read("README.md"))
        self.assertNotIn("SleepyGram.SleepyGramDesktop", read("README.md"))

    def test_task_record_contract(self) -> None:
        guide = read("tasks/README.md")
        template = read("tasks/TEMPLATE.md")
        skill = read(".opencode/skills/saga-tasks/SKILL.md")
        agents = read("AGENTS.md")
        contributing = read(".github/CONTRIBUTING.md")
        for phrase in ("## When to create a task record", "## SAGA operating model: no Slack or external task tracker required", "## Decision rule: create, extend, or skip", "## Where and how to store it", "## What a useful record contains", "tasks/YYYY/MM/DD/short-kebab-title.md", "Do not commit large raw logs", "secrets, tokens, private keys"):
            self.assertIn(phrase, guide)
        self.assertIn("## Decision and alternatives", template)
        self.assertIn("## Verification", template)
        self.assertIn("saga-tasks", skill)
        self.assertIn("tasks/README.md", agents)
        self.assertIn("tasks/README.md", contributing)
        self.assertIn("tasks/TEMPLATE.md", contributing)
        self.assertIn("Task record:", read(".github/PULL_REQUEST_TEMPLATE.md"))
        for relative in ("README.md", "README-RU.md"):
            text = read(relative)
            self.assertIn("Screen-reader Accessibility for Gram Apps", text, relative)
        self.assertIn("**SAGA** stands for", read("README.md"))
        self.assertIn("расшифровывается", read("README-RU.md"))
        tasks = [
            path for path in sorted((ROOT / "tasks").rglob("*.md"))
            if path.name not in ("README.md", "TEMPLATE.md")
        ]
        self.assertTrue(tasks)
        pattern = re.compile(r"^tasks/[0-9]{4}/[0-9]{2}/[0-9]{2}/[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
        for path in tasks:
            rel = path.relative_to(ROOT).as_posix()
            self.assertRegex(rel, pattern)
            body = path.read_text(encoding="utf-8")
            self.assertTrue(body.startswith("# "), rel)
        self.assertTrue((ROOT / "tasks/TEMPLATE.md").is_file())
        self.assertTrue((ROOT / ".opencode/skills/saga-tasks/SKILL.md").is_file())

    def test_opencode_house_rules_plugin(self) -> None:
        plugin = read(".opencode/plugins/house-rules.js")
        tests = read(".opencode/tests/house-rules.test.mjs")
        guide = read(".opencode/README.md")
        claude = read(".claude/settings.json")
        workflow = read(".github/workflows/build.yml")
        agents = read("AGENTS.md")
        self.assertIn("saga.house-rules", plugin)
        self.assertIn('ctx.tool.hook("execute.after"', plugin)
        self.assertIn('"tool.execute.after"', plugin)
        self.assertIn("tools", plugin)
        self.assertIn("hook.py", plugin)
        self.assertIn("@opencode/plugin", guide)
        self.assertNotIn("@opencode/plugin", plugin)
        self.assertIn("tools/rules/hook.py", claude)
        self.assertIn(".opencode/tests/house-rules.test.mjs", workflow)
        self.assertIn("house-rules", guide)
        self.assertIn(".opencode/plugins/house-rules.js", agents)
        self.assertIn("qMin", tests)

    def test_cache_maintenance_contract(self) -> None:
        script = read("tools/ci/prune_caches.py")
        tests = read("tools/tests/test_prune_caches.py")
        workflow = read(".github/workflows/cache-maintenance.yml")
        build = read(".github/workflows/build.yml")
        guide = read(".github/ci/README.md")
        for phrase in ("windows-x64-libraries-v2-", "linux-x64-buildx-", "linux-x64-ccache-v1-", "macos-arm64-libraries-v3-"):
            self.assertIn(phrase, script)
        for phrase in ("schedule:", "workflow_dispatch:", "actions: write", "tools/ci/prune_caches.py", "persist-credentials: false"):
            self.assertIn(phrase, workflow)
        self.assertIn("test_prune_caches.py", build)
        self.assertIn("prune_caches.py", tests)
        self.assertIn("Cache budget and cleanup", guide)
        self.assertIn("10 GiB", guide)
        self.assertIn("--dry-run", guide)

    def test_release_notes_policy(self) -> None:
        releasing = read("docs/releasing.md")
        skill = read(".opencode/skills/saga-release/SKILL.md")
        command = read(".opencode/commands/release-check.md")
        for text, name in ((releasing, "docs/releasing.md"), (skill, "saga-release skill"), (command, "release-check command")):
            self.assertIn("delta-only", text.lower(), name)
            self.assertIn("docs/features.md", text, name)
        self.assertIn("English first, Russian second", releasing)
        self.assertIn("what is new since the previous release", releasing.lower())
        notes = read("docs/releases/v8.0.0.md")
        self.assertTrue(notes.lstrip().startswith("SAGA 8.0.0 is the first stable release"))
        self.assertIn("## Русский", notes)
        self.assertLess(notes.index("## Русский"), notes.index("### Что нового в 8.0.0"))

    def test_markdown_relative_links_exist(self) -> None:
        files = [
            ROOT / "README.md",
            ROOT / "README-RU.md",
            ROOT / "AGENTS.md",
            *sorted((ROOT / ".github").rglob("*.md")),
            *sorted((ROOT / ".opencode").rglob("*.md")),
            *sorted((ROOT / "docs").glob("*.md")),
            *sorted((ROOT / "tasks").rglob("*.md")),
        ]
        checked = 0
        for path in files:
            text = path.read_text(encoding="utf-8")
            text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
            text = re.sub(r"`[^`\n]*`", "", text)
            for match in re.finditer(r"(?<!!)\[[^\]]*\]\(([^)]+)\)", text):
                target = match.group(1).strip()
                if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                clean = target.split("#", 1)[0].split(" ", 1)[0]
                if not clean or clean.startswith("../Telegram/"):
                    continue
                checked += 1
                self.assertTrue(
                    (path.parent / clean).exists(),
                    f"broken relative link in {path.relative_to(ROOT)}: {target}",
                )
        self.assertGreater(checked, 20)

    def test_every_test_is_used_by_workflows(self) -> None:
        workflows = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted((ROOT / ".github" / "workflows").glob("*.yml"))
        )
        files = []
        for pattern in (
            ".github/ci/test_*.py",
            "tools/tests/test_*",
            "Telegram/build/test_*.py",
        ):
            files.extend(
                path for path in sorted(ROOT.glob(pattern))
                if path.is_file()
            )
        self.assertGreater(len(files), 10)
        for path in files:
            self.assertIn(
                path.name,
                workflows,
                f"test is not wired into CI: {path.relative_to(ROOT)}",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)