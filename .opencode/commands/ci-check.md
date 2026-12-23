---
description: Validate repository CI workflow and Python checks
---

Validate SAGA CI changes without starting a heavy local C++ build:

1. Check git status and review the exact diff.
2. Run YAML parsing for .github/workflows/*.yml.
3. Run python -m py_compile and the relevant .github/ci/test_*.py tests.
4. Run tools/tests checks that match changed files.
5. Check active gh workflow runs before recommending a push, so a cold cache-building dev run is not accidentally cancelled.
6. Report commands, results, and any external blockers.
