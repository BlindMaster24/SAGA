---
description: Run SAGA release readiness checks
---

Audit release readiness without publishing:

1. Read docs/releasing.md, docs/signed-updates.md, and .github/workflows/build.yml.
2. Verify the version/build number, SAGA identifiers, and SleepyGram/AyuGram migration compatibility.
3. Validate workflow YAML and release-update Python tests.
4. Inspect the latest dev CI run and confirm all required platform jobs are green.
5. Confirm sleepygram-release environment, SAGA_UPDATE_PUBLIC_BUNDLE variable, and SLEEPYGRAM_UPDATE_STABLE_KEY_PEM environment secret exist without printing secret values.
6. Only then propose the exact manual workflow_dispatch command with publish_release=true. Do not publish without user approval.
