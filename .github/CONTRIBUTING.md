# Contributing to SAGA Desktop

Thank you for helping improve SAGA. The project is a privacy- and accessibility-focused Telegram Desktop fork with its own clean identity: no SleepyGram or AyuGram profile migration, legacy preference keys, or old link/settings fallbacks.

SAGA is built with and for blind, low-vision, screen-reader, and sighted users. Core Telegram features should be as usable with NVDA, JAWS, Windows Narrator, and a keyboard as they are in official Telegram Desktop; we also learn from other clients such as Unigram while keeping Telegram Desktop as the foundation. Accessibility is the baseline, and every extra feature (Ghost Mode, local history, translations, and future AI-agent/MCP automation) is optional. Any future MCP integration must stay off by default and require explicit user permission. We welcome contributions from blind and low-vision users, sighted developers and testers, and AI-assisted contributors; disclose AI assistance and verify the result.


## Before you start

- Search existing issues and pull requests to avoid duplicates.
- For a reproducible bug, use the **[Bug report](https://github.com/BlindMaster24/SAGA/issues/new?template=BUG_REPORT.yml)** Issue Form; for a focused idea, use **[Feature request](https://github.com/BlindMaster24/SAGA/issues/new?template=FEATURE_REQUEST.yml)**; for a screen-reader or keyboard problem, use **[Accessibility report](https://github.com/BlindMaster24/SAGA/issues/new?template=ACCESSIBILITY_REPORT.md)**.
- Security reports, signing keys, tokens, and private user data must never be posted in a public issue. Read [SECURITY.md](SECURITY.md) and use [GitHub private vulnerability reporting](https://github.com/BlindMaster24/SAGA/security/advisories/new) or contact the maintainer privately.
- Read [AGENTS.md](../AGENTS.md), [REVIEW.md](../REVIEW.md), [SECURITY.md](SECURITY.md), [SUPPORT.md](SUPPORT.md), and the [Code of Conduct](CODE_OF_CONDUCT.md) before changing code. Agent-oriented guidance and skills live under [.opencode/](../.opencode/skills/telegram-accessibility/SKILL.md).

## Why this fork exists alongside upstream

Official Telegram Desktop follows Telegram's own roadmap and does not include SAGA's features. Ghost Mode exceptions, the local anti-recall archive, Reply Later reminders, auto-updated community translations, and the client accessibility Provider layer are not in the official client and are not planned there. If official Telegram already provided them, this fork would make no sense. The author does not send changes upstream or wait for upstream review. SAGA reviews, tests, and ships focused changes here independently.

## What we accept

Focused bug fixes, build and CI improvements, documentation, translations, accessibility fixes, and features that fit SAGA's goal: staying usable for blind and screen-reader users while keeping privacy and customization tools working on current Telegram Desktop.

Keep pull requests small and thematic. Split unrelated refactors, formatting churn, branding changes, and behavior changes into separate pull requests. Do not combine a feature with an unrelated dependency update or CI rewrite unless the PR cannot work without it.

## Independent identity rules

SAGA intentionally starts fresh under its own identifiers and data formats:

- Keep SAGA identifiers stable: bundle/desktop/D-Bus ID `com.blindmaster24.saga`, Windows AppUserModelID/UWP identity `BlindMaster24.SAGA`, Windows installer AppId, and the `SAGA Desktop` / `SAGADesktop` data directory.
- Keep SAGA preference namespaces (`saga.*`, `saga-preferences`), `.saga-update` state, `SAGA.settings`, and `tg://sagasettings` / `sagaSettings` links consistent. Do not add compatibility fallbacks for SleepyGram or AyuGram profiles, archives, settings, links, or updater state.
- Do not reintroduce migration code, legacy aliases, or dual-format parsers for old brands. Future breaks between SAGA versions still need a versioned SAGA-only migration, tests, and a safe fallback.
- Do not rename internal Ayu* source modules just for branding; they are part of the code lineage now maintained under SAGA.

## Accessibility and translations

- Accessibility is a core feature, not an optional follow-up. Every new or touched UI surface needs keyboard operation, concise accessible names, roles/states, and an action path that matches mouse behavior.
- Read [.opencode/skills/telegram-accessibility/SKILL.md](../.opencode/skills/telegram-accessibility/SKILL.md) and the [accessibility notes](../docs/accessibility-plan.md) before UI Automation or screen-reader work.
- Use standard Qt/lib_ui patterns first; use the client Provider layer for painted grids, strips, lists, and custom panels. Do not add a parallel accessibility mechanism.
- Automated Debug/CI checks verify mechanics; real NVDA, JAWS, or Narrator checks are recommended but are recorded honestly rather than claimed if not performed.
- User-facing strings go in Telegram/Resources/langs/lang.strings. Own localization overlays and Russian entries live under Telegram/Resources/langs/ayu/; do not rename generated keys at runtime. See [docs/ayu-translations.md](../docs/ayu-translations.md).

## Development workflow

1. Fork dev or create a branch from the current dev.
2. Reproduce the problem or define the behavior before editing.
3. Make the smallest coherent change and keep commits logically grouped. Each commit message should say what changed and why; references to issues use Fix #123 when appropriate.
4. Add or update automated tests where practical (C++ self-tests under Telegram/SourceFiles/tests, Python CI/update tests under .github/ci or tools/tests).
5. Validate the changed area locally; if you cannot run a platform-specific build or real screen reader, say exactly what was and was not tested.
6. Update docs and localization strings with the behavior change. Keep CRLF/no BOM conventions described in AGENTS.md.
7. Open a pull request against dev with a short problem/solution summary, testing evidence, and identity/accessibility notes. Clearly state when an AI assistant prepared the change; use the [PR template](PULL_REQUEST_TEMPLATE.md), [release/CI guide](../docs/releasing.md), and [issue chooser](https://github.com/BlindMaster24/SAGA/issues/new/choose).

## Code style

Follow AGENTS.md and REVIEW.md. In short:

- Prefer auto and the project's QString literal and reactive patterns.
- Comments are rationed: say why, never what, and use one line unless the WHY exception applies.
- Never silence nodiscard results with casts.
- Keep serialized settings append-only and guard new reads with stream end checks; prefer generic key-value preferences for new simple fields.
- Avoid debug-only machinery in production files; add test seams under the test harness.

## Commit and pull request checklist

- [ ] Branch is based on current dev and contains no unrelated changes.
- [ ] Behavior change is tested or has a clear manual verification note.
- [ ] Accessibility path was checked for touched UI; no unapproved visible UI changes.
- [ ] New strings and docs are updated; SAGA identifiers and clean data formats remain intact, with no legacy SleepyGram/AyuGram fallbacks.
- [ ] No secrets, tokens, signing keys, or private chat data are included.
- [ ] CI is expected to build and pass; if a check is infrastructure-only, explain why.
