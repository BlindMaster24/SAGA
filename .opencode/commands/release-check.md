---
description: Run SAGA release readiness checks
---

Audit release readiness without publishing:

1. Read docs/releasing.md, docs/signed-updates.md, and .github/workflows/build.yml.
2. Verify the version/build number, SAGA identifiers, and SleepyGram/AyuGram migration compatibility.
3. Verify `docs/releases/v<version>.md` has delta-only notes for this release (no repeated full feature catalogue), English first, Russian under `## Русский`, with upgrade notes/known limitations; link `docs/features.md` for the full feature catalogue.
4. Validate workflow YAML and release-update Python tests.
5. Inspect the latest dev CI run and confirm all required platform jobs are green.
6. Confirm saga-release environment, SAGA_UPDATE_PUBLIC_BUNDLE variable, and SAGA_UPDATE_STABLE_KEY_PEM environment secret exist without printing secret values.
7. Only then propose the exact manual workflow_dispatch command with publish_release=true. Do not publish without user approval.
