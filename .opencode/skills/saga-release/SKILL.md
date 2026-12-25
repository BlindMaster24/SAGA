---
name: saga-release
description: Build, validate, and publish SAGA Desktop releases; operate GitHub Actions CI and caches; diagnose failed or slow fork builds; and update release/CI documentation safely. Use when asked about SAGA CI, caches, release workflows, signed updates, tags, or publishing artifacts.
---

# SAGA Release and CI

Read AGENTS.md, CONTRIBUTING.md, docs/releasing.md, docs/signed-updates.md, and .github/workflows/build.yml before changing CI or releasing.

## Rules

- Never expose secrets, signing keys, tokens, or private data in files, logs, issues, or commits. Signing key lives only in environment secret SAGA_UPDATE_STABLE_KEY_PEM in environment saga-release; trust bundle lives in repository variable SAGA_UPDATE_PUBLIC_BUNDLE.
- Do not claim a release succeeded until publish-release is green and gh release view/download shows the signed assets.
- Do not cancel a cold dev CI run casually; it may be saving dependency caches. Pushing to dev cancels older in-progress dev runs via concurrency. To test a workflow change, use a branch via workflow_dispatch when possible.
- Validate YAML, Python CI tests, shell syntax, and docs every time. Check current online GitHub/Actions docs or action release tags when updating action versions or workflows.
- Keep SAGA identity and compatibility rules from AGENTS.md, CONTRIBUTING.md, and README.md: preserve stable SAGA IDs, SleepyGram/AyuGram profile migration, legacy preference and encryption formats, settings-import formats, and link aliases; run the migration and project contract tests for releases.
- Delta-only release notes: list only what changed since the previous release (new features, improvements, fixes, upgrade/migration actions, known limitations); never repeat the full feature catalogue, link `docs/features.md` instead. Keep notes bilingual with English first and Russian under `## Русский`, structured in `docs/releases/v<version>.md`.
- No subagents unless the user explicitly requests them. User tests everything before push; honor local build pauses.

## Workflow inputs

- platform: all, linux-x64, macos-arm64, windows-x64, linux-macos, macos-windows.
- macos_runner: macos-15 (safe default/fallback) or macos-26 (may queue due runner availability).
- ci_only: fast validation without release packaging.
- build_jobs: 4 default (options 2/3/4) for Linux/Windows 4-vCPU/16 GB runners; macOS is always capped at 2 for its 3-vCPU/7 GB runner. Lower manually if a runner shows memory pressure; local Windows links stay at 2.
- save_dependency_cache: enable cache saving for non-dev manual runs.
- publish_release: release only from dev, platform=all, ci_only=false, with production trust verified.

## Standard commands

~~~powershell
gh workflow run build.yml --repo BlindMaster24/SAGA --ref dev -f platform=all -f ci_only=true
gh run list --repo BlindMaster24/SAGA --workflow build.yml --limit 5
gh run view RUN_ID --repo BlindMaster24/SAGA
gh run view RUN_ID --repo BlindMaster24/SAGA --log-failed
~~~

Signed release:

~~~powershell
gh workflow run build.yml --repo BlindMaster24/SAGA --ref dev -f platform=all -f ci_only=false -f publish_release=true -f build_jobs=4
~~~

## One-time configuration

- Environment saga-release: restrict to dev; require reviewers if team policy requires.
- Variable SAGA_UPDATE_PUBLIC_BUNDLE (public trust bundle).
- Secret SAGA_UPDATE_STABLE_KEY_PEM scoped to saga-release.
- Optional API build secrets: TDESKTOP_API_ID/HASH with AYUGRAM_/TELEGRAM_/API_ fallbacks.
- Enable Actions with read default token; publish job requests contents: write itself.
- Enable release immutability where available; never edit published artifacts.

## Diagnosis checklist

1. Preflight failure: run the failing Python/C++ test locally and fix the source/test.
2. Prepare libraries failure: inspect Telegram/build/prepare and Rust patches; apply or validate upstream cold-build fixes rather than bypassing checks.
3. macOS runner queued/canceled: check annotation; pick macos_runner=macos-15. CI Watch (`workflow_run` on trusted dev, bounded to attempt 3) and `tools/ci/watch_ci.py --auto-rerun-cancelled` rerun only runner-capacity-cancelled jobs; real failures are never auto-rerun and log to `out/ci-watch/run-<id>-failed.log`.
4. Cache warning/miss: verify dependency hash inputs and restore/save conditions; do not wipe caches.
5. Windows link OOM: close heavy apps/running app, use x64 native tools, keep build_jobs=2, never local Release.
6. Release skipped: check publish_release, ci_only, platform=all, ref dev, environment approval, and preflight production trust output.
7. Release failed signing/publish: fix environment/secrets/scripts, rerun release; do not upload manual unsigned replacements.

## Validation before reporting

Run YAML parsing, python -m py_compile over changed Python, relevant .github/ci/test_*.py and tools/tests/test_*.py. Report actual run IDs, job names, conclusions, cache behavior, and anything not verified locally. Never claim blind-user screen-reader release testing unless a human performed it.
