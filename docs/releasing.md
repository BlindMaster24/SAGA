# Releasing and CI Guide

This document is the source of truth for SAGA Desktop builds, dependency caches, signing, releases, and CI recovery. It is written for maintainers and AI agents. Repository workflows and scripts are authoritative when this document and code disagree: inspect .github/workflows/build.yml, .github/ci/, Telegram/build/, and docs/signed-updates.md before changing release behavior.

## Repository and branches

- Canonical development repository: https://github.com/BlindMaster24/SAGA. If it is renamed again, update workflow metadata, docs links, and commands together; never invent a URL that does not resolve.
- Default branch: dev. Feature and fix branches target dev; pull requests are validated by Build SAGA on pushes to dev and pull requests to dev.
- The old runbook https://github.com/slpkbt/SleepyGram remains useful for upstream agent guidance and historical release behavior. SAGA's own docs are under docs/ and AGENTS.md.
- SAGA has its own application identity while maintaining migrations and compatibility: keep its bundle/desktop IDs, Windows AppId/AppUserModelID, `.saga-update` state, and `tg://sagasettings` stable; keep automatic profile migration from SleepyGram/AyuGram, legacy preference/archive/encryption formats, `SleepyGram.settings` import, and legacy link aliases working and tested. Any intentional break needs a versioned migration with tests and a safe fallback. See CONTRIBUTING.md and README.md.

## CI architecture

Workflow: .github/workflows/build.yml, published as Build SAGA.

Triggers:
1. Push to dev (fast CI on every selected platform, cache write allowed on dev).
2. Pull request targeting dev (fast CI, no cache writes; Docker dependency cache is skipped on PRs).
3. Manual workflow_dispatch with inputs:
   - platform: all (default), linux-x64, macos-arm64, windows-x64, linux-macos, macos-windows.
   - macos_runner: macos-15 (default) or macos-26. Keep macos-15 as the reliable GitHub-hosted fallback because macos-26 capacity can queue for a long time.
   - ci_only: run preflight + fast platform checks without packaging/release.
   - build_jobs: 4 (default), 3, or 2 for Linux and Windows (4 matches their 4-vCPU/16 GB runners and was verified on Windows fast CI). macOS is always capped at 2 for its 3-vCPU/7 GB arm64 runners. Lower manually to 2 or 3 if a runner shows memory pressure.
   - save_dependency_cache: allow a non-dev manual dispatch (for example a maintenance branch) to save dependency caches for its own ref; normal dev pushes already save on dev.
   - publish_release: sign and publish the stable release. Only valid on a manual dispatch from dev with platform=all, ci_only=false, and publish_release=true after production trust verification.

Main jobs:
- preflight (ubuntu-24.04): selects required platforms, runs Python CI/update/lang/build/artifact/smoke tests, updater recovery test, SAGA legacy-profile migration test (SleepyGram + AyuGram), chat PIN/reminder tests, macOS cache/runtime tests, project/community contract checks, and checks update trust.
- linux-x64: builds inside the Telegram centos_env Docker image. Persistent ccache is mounted at /home/telegram/ccache (1500 MB max). Docker layer and dependency caches are restored by actions/cache; dependency cache saving only happens when SAVE_DEPENDENCY_CACHE is true.
- macos-arm64: builds Libraries/ThirdParty natively, restores macOS dependency caches, prunes unneeded Qt sources, and packages the arm64 application. Default runner image is macos-15; macos-26 remains manual opt-in.
- windows-x64: prepares ThirdParty/Libraries and builds with MSBuild/Ninja according to the project configuration; cache paths and keys are defined in the workflow.
- package uploads (artifact packaging jobs) run after platform builds; fast CI skips heavy packaging unless required for a release.
- publish-release (ubuntu-24.04): needs all three platform builds and preflight. Runs only on manual dispatch from dev, platform=all, !ci_only, publish_release=true, and preflight production trust. Uses the protected GitHub environment saga-release (deployment restricted to dev) and contents: write to upload signed release assets.

Fast vs full build contract:
- On push and pull_request events, preflight always runs. Native builds are skipped when the changed paths fall outside the client build graph derived by `.github/ci/classify_changes.py` from the repository's actual CMake files and submodule declarations; referenced files/roots/globs, unknown root files, missing base commits, and manual workflow_dispatch conservatively trigger the selected platform builds.
- FAST_CI is true for push/PR and when manual ci_only=true. It uses the configured build_jobs (default 4 on Linux/Windows, capped at 2 on macOS) and keeps Linux/Windows build-step errors visible; packaging is skipped when not needed.
- On manual non-ci_only runs, FAST_CI is false; full dependencies and release artifacts are produced. The fork keeps full manual dispatch available for validating artifacts before a release.
- Compiler parallelism follows runner resources: 4 jobs matches the 4 vCPU and 16 GB of Linux/Windows runners, while macOS stays at 2 on its 3 vCPU and 7 GB. The Windows linker can still exhaust commit memory under pressure; if a job reports memory failures, retry with build_jobs=2 or 3. For local Windows links keep the conservative manual default of 2 and close heavy apps before linking.

## Dependency and compiler caches

Cache rules are encoded in build.yml and .github/ci/. Read the workflow before changing paths or keys.

- Linux ccache: key prefix includes repository cache key, compiler hash, and ISO week/year; restore uses prefix matching. ccache is enabled for fast CI as well, but cache saving is skipped for pull_request builds. ccache stores object reuse for C++ translation units.
- Docker dependencies: built once for the dependency manifest/submodule/script hash; cached layers are restored and rebuilt when sources or tool versions change. The weekly key rotation minimizes stale cache growth while keeping repeated builds fast.
- Windows ThirdParty/Libraries: restored by exact key; a cache miss runs the prepare steps and saves on dev/manual save_dependency_cache runs.
- macOS Libraries/ThirdParty: cache-dependency-path covers dependency scripts, cache keys, and submodule commits; macOS runner image is part of the restore key so macos-15 and macos-26 do not poison each other.
- Never let a failed link, cancelled cold build, or PR build overwrite a known-good cache. Prefer waiting for a cold dev run to finish and save its cache before pushing another workflow change. If a fix is urgent, use a branch and workflow_dispatch or accept the cache rebuild cost explicitly.

## One-time repository configuration

These settings are required in repository Settings (or with gh) in addition to committing workflow files:

1. Actions permissions: allow repository Actions and let the workflow use its declared permissions. Repository default token permissions should stay read; the publish job requests contents: write explicitly.
2. Release environment: the repository uses the protected saga-release environment. Restrict deployment branches to dev (and optionally require a reviewer) so releases cannot be approved from arbitrary branches. SAGA retains migration and data compatibility for SleepyGram and AyuGram profiles.
3. Repository variable: SAGA_UPDATE_PUBLIC_BUNDLE. It holds the public update trust bundle used to verify signed manifests and production updates. Without it, production trust check is false and publish-release is skipped. Set it at repository variables level:
   gh variable set SAGA_UPDATE_PUBLIC_BUNDLE --repo BlindMaster24/SAGA --body "$(cat path/to/public-bundle.txt)"
4. Environment secret: SAGA_UPDATE_STABLE_KEY_PEM in the saga-release environment. It is the stable signing key passed directly to the release script. Store it only in environment secrets, never in repository files, workflow logs, artifacts, or issue reports.
   gh secret set SAGA_UPDATE_STABLE_KEY_PEM --repo BlindMaster24/SAGA --env saga-release < path/to/stable-key.pem
5. Optional Telegram API credentials for production builds (repository or environment secrets, depending on your policy): TDESKTOP_API_ID and TDESKTOP_API_HASH, with fallbacks AYUGRAM_API_ID/AYUGRAM_API_HASH, TELEGRAM_API_ID/TELEGRAM_API_HASH, API_ID/API_HASH. Public fallback values in the workflow are only for normal development/CI builds; production release dispatch prefers configured secrets.
6. macOS/Windows optional signing credentials: follow the workflow env/secret checks at the time of release; do not add ad-hoc secrets without updating this guide and docs/signed-updates.md. Ad-hoc unsigned artifacts are acceptable for normal CI validation but not for a production signed release.
7. Branch protection for dev: require pull request review where available, require the Build SAGA CI checks, disallow force pushes, and require linear history if your team uses squash merges. Do not enable branch protection that blocks maintainers from emergency release fixes without a documented bypass policy.
8. Release immutability: enable immutable releases if available for the repository. Published assets and tags must not be edited after publication; create a new version instead.
9. GitHub-hosted runner availability: GitHub may delay macOS runner acquisition for an image (especially newer macos-26). Check the run annotation before assuming build code failed. Use macos_runner=macos-15 for routine releases.

## Normal development validation

Push to dev or open a pull request and wait for preflight plus fast platform jobs. To run manually:

~~~powershell
gh workflow run build.yml --repo BlindMaster24/SAGA --ref dev -f platform=all -f ci_only=true
gh run list --repo BlindMaster24/SAGA --workflow build.yml --limit 5
~~~

For Linux/Windows incremental confidence, dispatch one platform with ci_only=true. Do not use publish_release=true for routine checks.

## Creating a signed stable release

Preconditions: clean dev contains merged changes and passing fast CI; version/build files are updated for a new release; documentation and translations are updated; all required secrets/variables exist; signing key is protected.

Steps:
1. Ensure dev is green:
   gh run list --repo BlindMaster24/SAGA --workflow build.yml --branch dev --limit 5
2. Decide the new version/tag policy in docs/signed-updates.md and Telegram/build/version (version and build number). Update docs/releases/v<version>.md with delta-only notes for what changed since the previous release (English first, Russian second). Keep SAGA identity artifacts, updater identity, and legacy migration compatibility unchanged unless a tested versioned migration is planned.
3. Run the release workflow manually from dev with all platforms and publish enabled:
   gh workflow run build.yml --repo BlindMaster24/SAGA --ref dev -f platform=all -f ci_only=false -f publish_release=true -f build_jobs=4
4. Approve the saga-release environment deployment if configured with required reviewers.
5. Watch preflight, linux-x64, macos-arm64, windows-x64, packaging, and publish-release:
   gh run watch $(gh run list --repo BlindMaster24/SAGA --workflow build.yml --limit 1 --json databaseId --jq ".[0].databaseId") --repo BlindMaster24/SAGA
6. Verify release assets and signed update metadata:
   gh release view --repo BlindMaster24/SAGA
   gh release download --repo BlindMaster24/SAGA
   Check SAGA-update-linux-x64.tdup, SAGA-update-macos-arm64.tdup, SAGA-update-windows-x64.tdup (names per docs/signed-updates.md), checksums, signatures, release notes, and the published stable manifest.
7. Smoke-test a downloaded artifact on each platform if possible. Install/update over an existing SAGA data directory and confirm SAGA settings and data remain readable with no legacy fallback. Record what was tested and who tested it.

If any step fails, do not manually upload unsigned or partially signed files to a release. Fix dev, run fast CI, and dispatch again.

If all three platform builds succeeded in a retried run (for example after macOS runner-capacity retries) but the final `Sign and publish stable release` job failed while verifying the artifacts, do not rebuild from scratch and do not upload unsigned files. Dispatch **Publish Existing Release Artifacts** (`.github/workflows/publish-existing-release.yml`) with the source run ID, its final attempt number, and the exact commit SHA. The verifier accepts artifacts from earlier attempts of the same run and commit; the repair job re-checks packages and update bytes, builds the standalone Packer, signs with the protected `saga-release` secret, and publishes the verified release.

## Release notes policy

- Write **only what is new since the previous release**: new features, user-visible improvements, fixes, security/privacy changes, migration or upgrade actions, and known limitations. Do not repeat the full feature catalogue or unchanged features from `docs/features.md`; link to the feature guide instead.
- For the first stable release after a baseline, a concise grouped highlights overview is allowed, but it must still describe what is new in that release rather than enumerating every setting and feature.
- Store notes in `docs/releases/v<version>.md`. The release publisher embeds this file into the GitHub release body.
- Keep notes bilingual with **English first, Russian second** (`## Русский` after the English sections), matching section structure and meaning. Put concrete user impact, upgrade steps and known limitations above marketing wording.
- Omit empty sections; never list something as new if it already existed unchanged in the previous release.

## Recovering from a failed or slow run

1. Inspect job status and annotations:
   gh run view RUN_ID --repo BlindMaster24/SAGA
   gh run view RUN_ID --repo BlindMaster24/SAGA --log-failed
2. Classify the failure:
   - Preflight source failure: fix code/tests locally, push dev or open PR, rerun.
   - Prepare libraries/Rust dependency failure: check Telegram/build/prepare patches and upstream cold-build fixes (wallet-engine serde pin); do not paper over by editing generated build outputs. Local heavy builds are optional; the maintainer may prefer CI-only verification.
   - Cache restore/save warning: rerun only after confirming cache keys and that a valid previous key exists; never delete all caches casually.
   - Runner queue/cancellation annotation: for macOS jobs, switch macos_runner to macos-15; the CI Watch workflow automatically reruns only GitHub runner-capacity-cancelled jobs on trusted dev runs (up to attempt 3). Locally use `python3 tools/ci/watch_ci.py --repo BlindMaster24/SAGA --run-id RUN_ID --heal-only --auto-rerun-cancelled` to inspect or retry; real failures are saved to `out/ci-watch/run-RUN_ID-failed.log` and never auto-rerun.
   - Linker out-of-memory on local Windows: close memory-heavy apps, ensure x64 MSVC tools, build_jobs=2, stop running SAGA.exe before linking; do not build Release locally.
3. Avoid cancelling a cold dev run that is about to save dependency/ccache caches unless the run is definitely stuck. If you must push a workflow hotfix, note that concurrency cancels the in-progress dev run.
4. After a run succeeds, inspect whether dependency caches were saved and confirm the next fast run gets cache hits. A fast build that still downloads/builds full dependencies indicates a cache key mismatch or a changed cache-key hash; fix the dependency hash inputs rather than disabling caching.

## AI and agent release checklist

Before changing CI/release files:
1. Read AGENTS.md, CONTRIBUTING.md, docs/signed-updates.md, this file, and the exact workflow/CI scripts you will touch.
2. Verify current formats/versions online when the task involves GitHub Actions actions, Issue Forms, release actions, or runner images. Prefer official GitHub documentation and action release tags; do not assume old major versions still work.
3. Check git status before editing. In this repository, Telegram/codegen and Telegram/lib_ui may already be dirty submodules; do not reset, stage, or include unrelated submodule changes.
4. After editing, validate YAML syntax, Python compile/tests, and workflow shell syntax; do not run heavy C++ builds unless the user requested local verification. Never push while a dev CI run is building cold caches unless the maintainer explicitly wants the cancellation.
5. Report exact commands, run IDs, URLs, cache behavior, and any externally blocked steps. Do not claim a release is published unless the publish job and assets are verified.

Useful validation commands (from repository root):

~~~powershell
python -c "import yaml, pathlib; [yaml.safe_load(p.read_text(encoding='utf-8')) for p in pathlib.Path('.github/workflows').glob('*.yml')]; print('workflows yaml ok')"
python -m py_compile .github/ci/*.py tools/tests/*.py
python .github/ci/test_select_platforms.py
python .github/ci/test_update_release.py
python .github/ci/test_build_artifact.py
python .github/ci/test_smoke.py
python tools/tests/test_saga_updater.py
~~~

For the release signing/update details, read docs/signed-updates.md and .github/ci/update_package.py / update_release.py before touching keys or commands. For agent workflow expectations, read AGENTS.md and .opencode/skills/saga-release/SKILL.md.
