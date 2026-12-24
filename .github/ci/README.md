# CI package checks

Every test file under `.github/ci/test_*.py`, `tools/tests/test_*`, and `Telegram/build/test_*.py` must be invoked by a workflow, and preflight also runs `node .opencode/tests/house-rules.test.mjs` for the OpenCode house-rules plugin; `test_saga_project.py` enforces that wiring together with English issue-form structure, repository links, agent skills, SAGA identity/compatibility contracts, workflow defaults, and the public mission docs. `tools/tests/test_saga_migration.cpp` verifies SleepyGram/AyuGram profile migration and safe fallback behavior in preflight.

On build failure, `build_diagnostics.py` adds the first compiler or linker
errors to each job's check annotations. Read them in the job's Annotations
section or with `gh api repos/BlindMaster24/SAGA/check-runs/JOB_ID/annotations`.

The platform jobs package with `tar`, `Compress-Archive`, and `ditto` and use
`build_artifact.py` to write or verify a safe `build-manifest.json` in each
archive. The manifest records the source commit,
workflow run, actual recursive submodule commits, Qt version, runner, and
compiler/toolchain versions. It contains no credentials or environment dump.

The package check validates archive paths and required bundle files, then reads
the executable headers to confirm Linux x64, Windows x64, or macOS arm64. The
Windows archive retains the x64 `d3dcompiler_47.dll` module when the build
produces it for the Windows 7 baseline. The packages include the platform update helper.

The startup smoke launches the extracted package for at most eight seconds with
`-workdir` pointed at a temporary profile and temporary home/config directories.
Linux's Qt build enables xcb and Wayland, not the offscreen plugin, so CI starts
host Xvfb and runs xcb inside the build container with networking disabled.
The platform jobs require the process to stay up for the full window before
uploading a package. The startup check uses a disposable profile without
signing in or exercising account features.

Each platform prepares an unsigned TDUP from the files in its manual archive.
Release publishing requires a manual dispatch on `dev` with all three
platforms, `publish_release=true`, and `ci_only=false`, plus approval in the
`saga-release` environment. See the
[stable release and key setup guide](../../docs/signed-updates.md).

## Build modes

Pushes to `dev` and PRs targeting `dev` always run source preflight. Pushes to
`dev` build all three platforms whenever a build input changes;
documentation-only pushes skip the platform jobs. PRs select platforms from
their changed paths: shared client source changes build Linux, platform-specific
source changes select their platform, and shared headers, build configuration,
submodules, or CI changes select all three. Documentation-only PRs skip the
platform jobs. The Windows SDK version in `docs/building-win.md` selects Windows.

Manual runs build and upload the selected packages by default. Select `all`
with `publish_release=false` to also verify that the three packages and
unsigned updates came from this run. Select `ci_only=true` to run the platform
checks without uploading successful packages.

Fast CI runs on pushes, PRs, and manual `ci_only=true` dispatches. It uses the
configured `build_jobs` (default 4 for Linux/Windows, options 2/3/4; macOS is always capped at 2) and stops Ninja at the first failure.
Ordinary package builds keep `-k 0` to collect complete failure diagnostics.
The macOS runner defaults to the GitHub-hosted `macos-15` arm64 image and can
be switched to `macos-26` with the manual `macos_runner` input.

Linux always mounts and enables a 1,500 MB ccache in the build container. Its
key includes the dependency/toolchain cache fingerprint, a compiler hash, and
the UTC ISO week, with weekly prefix fallback. Successful non-PR runs save the
compiler cache when the exact weekly key was not already present. The Docker
Buildx layer cache is saved on `dev` pushes and opted-in manual runs when the
dependency cache misses. The build step reports compiler hits and misses,
cache footprint, and executable link time.

Windows caches `ThirdParty` and `Libraries/win64` with exact keys that include
the runner image, MSVC and CMake versions, Qt version, Windows SDK, build
scripts, patches, and submodule fingerprints. macOS caches `Libraries` and
`ThirdParty` with the same fingerprint inputs; on a cache miss it restores or
builds its dependencies in the same job after pruning Qt build sources, then
saves the cleaned tree. Dependency caches are saved on `dev` pushes and when a
manual run sets `save_dependency_cache=true`. Generated dependency caches are
not restored from pull-request saves, and exact hits skip the dependency build.

## Watching CI and automatic runner-capacity heal

Use the conservative watcher locally when a run is in progress or failed:

```bash
python3 tools/ci/watch_ci.py --repo BlindMaster24/SAGA --workflow build.yml --branch dev --interval 30 --auto-rerun-cancelled
```

The watcher polls the latest run (or `--run-id`), follows its jobs, and only auto-reruns jobs whose GitHub annotations prove a hosted-runner capacity failure (for example `The job was not acquired by Runner of type hosted` or `Due to capacity constraints`). Real compile/test failures are never auto-rerun: the script saves `gh run view --log-failed` to `out/ci-watch/run-<id>-failed.log` and exits nonzero so a person or agent can fix the code. Cancellations caused by a newer push/concurrency are never retried.

The `CI Watch` workflow (`.github/workflows/ci-watch.yml`) runs the same logic on `workflow_run: completed` for trusted `dev` Build SAGA runs. It can rerun only runner-capacity-cancelled jobs, up to the run's third attempt (two automatic retries). It checks out trusted `dev` tooling with `persist-credentials: false`, requests only `actions: write`, `checks: read`, and `contents: read`, and refuses real failures. The unit tests for the pure decision logic are in `tools/tests/test_ci_watch.py` and run in preflight.

## Cache budget and cleanup

GitHub Actions keeps up to 10 GiB of caches per repository. When the limit is exceeded, entries are evicted least-recently-used first; entries not used for 7 days also expire, and caches written on feature branches are not visible to `dev`. We therefore prune deliberately rather than relying on eviction:

- **Windows**: keep one current `windows-x64-libraries-v2-*` (~4.95 GB) and one `windows-x64-third-party-*` (~414 MB); older dependency/toolchain keys are deleted. Every dependency change that creates a new key should be followed by a cache-maintenance run.
- **Linux**: keep one `linux-x64-buildx-*` (~1.52 GB) and up to two fresh `linux-x64-ccache-v1-*` weekly periods (max age 14 days; each period is bounded by `CCACHE_MAXSIZE=1500M`). Older Docker keys are obsolete immediately because the workflow restores by exact key.
- **macOS**: keep one newest `macos-arm64-libraries-v3-*` cache when a macOS run actually succeeds; capacity-cancelled jobs save nothing.
- **Other refs**: caches on non-dev refs older than 7 days are deleted; active branch caches are left alone. Unknown cache families on dev are kept.
- **Manual/dry run**:

  ```bash
  python3 tools/ci/prune_caches.py --repo BlindMaster24/SAGA --dry-run
  python3 tools/ci/prune_caches.py --repo BlindMaster24/SAGA
  ```

- **Automation**: `.github/workflows/cache-maintenance.yml` runs the same script every Monday at 03:23 UTC and on manual `workflow_dispatch`, with only `actions: write` and `contents: read`, checking out trusted `dev` tooling without persisted credentials. The pure selection logic is tested in `tools/tests/test_prune_caches.py` during preflight.
- **Budget guardrail**: the current four dev caches total ~6.64 GiB; the Windows pair stays first priority, the single buildx cache and two ccache periods fit under 10 GiB, and a macOS library cache must be checked against actual size before keeping more than one. Never run `gh cache delete --all` casually; delete by ID/key with the policy above and verify with `gh cache list`.

## When full client builds run

Preflight runs on every push, PR, and manual dispatch. Whether native platform builds are needed is derived at runtime from the repository's own CMake build graph by `.github/ci/classify_changes.py` — there is no hand-maintained allowlist of documentation or product filenames:

- Starting from the root `CMakeLists.txt`, the classifier parses CMake commands (without spawning processes), follows `add_subdirectory`/`include` and simple variables, collects source roots and every repository path or glob referenced by reachable CMake files (for example packaging files under `lib/xdg` and `changelog.txt`), and discovers submodule declarations by reading root files whose content declares `[submodule ...]`.
- A changed path triggers native builds if it is a CMake graph file, falls inside a discovered build root directory, matches a referenced file, matches a CMake glob, or is an unreferenced root file. Root `.md`/`.rst`/`.txt` documentation files and paths outside the derived graph (docs, CI tooling, agent skills, task notes, release tooling) do not trigger native builds.
- If the root CMake graph is unavailable, the base commit is missing (initial/force-pushed branch), or the run is `workflow_dispatch`, builds are forced. The workflow step obtains changed paths from `git diff --name-only base head`; the classifier itself is pure Python with no subprocess calls and writes the `client-build` preflight output. Platform jobs require both the selected-platform and `client-build` outputs to be true.
- Rules are unit-tested with a synthetic CMake repository and the real checkout in `tools/tests/test_classify_changes.py` during preflight.

This keeps docs/CI/agent/tooling changes at roughly 1–2 minutes instead of cancelling 4–5 hour client builds, while any real client/build/resource change still triggers all selected platforms conservatively.
