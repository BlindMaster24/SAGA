# SAGA engineering task records

`tasks/` holds durable engineering records for non-trivial work in SAGA. The dated convention is inherited from Telegram Desktop: upstream records live in `tasks/YYYY/MM/DD/short-kebab-title.md`, and commits that introduce them carry a `Task: YYYY/MM/DD/slug` trailer. Those notes preserve the investigation, measurements, rejected alternatives, and follow-ups behind a change so they do not disappear into a huge commit message or long-lived code comments.

A task record is **not** a backlog, issue, changelog, or replacement for tests. Use GitHub Issues for planned work, pull requests for review and testing, code comments for why a non-obvious line exists, and `docs/` for durable user or maintainer documentation. A task record answers: *what did we investigate for this piece of work, what did we find, what did we decide, what did we verify, and what remains?*

The folder also contains inherited upstream task notes. They are historical records; do not rewrite them to match current rules unless a fact is dangerously misleading (add a dated note instead).

## When to create a task record

Create a record before or while doing the work when any of these triggers apply:

- The investigation crosses several files, widgets, services, processes, or people, or the root cause is not obvious from the final diff.
- The change touches persisted data, migrations, protocols, cryptographic contexts, update signing, security boundaries, or compatibility with AyuGram/SleepyGram profiles and settings.
- The work concerns accessibility behavior (focus order, announcements, Provider roles/actions, keyboard flows) where manual screen-reader checks and subtle UX trade-offs need a record.
- The work involves performance, memory, caches, concurrency/lifetime, CI, builds, releases, or algorithms with alternatives and measurements.
- A research-only task produces useful evidence but little or no code change (a negative result still deserves a short record).
- Work spans multiple sessions, multiple agents, or a long-running branch/PR, or future maintainers will need the reasoning and reproduction commands.
- A change is too large or context-dependent to explain well in a PR description alone, or a PR would otherwise need to justify why simpler alternatives were rejected.

Skip a task record for small, localized changes whose commit, tests, and PR description fully explain them: typos, formatting-only changes, one-line bug fixes with a clear regression test, routine dependency bumps, or small documentation fixes. Issues and PRs still handle routine planning and review.

## Where and how to store it

- Path: `tasks/YYYY/MM/DD/short-kebab-title.md`.
- `YYYY/MM/DD` is the date the task started (use UTC if working across time zones); keep the path immutable after merge so links survive.
- Slug: lowercase ASCII letters, digits, and hyphens; describe the outcome, not just the tool or user request.
- Start from [TEMPLATE.md](TEMPLATE.md). Keep facts separate from assumptions and future work; state explicitly when there is **no code change**.
- Update the status as the work progresses: `draft`, `in progress`, `done`, `blocked`, or `superseded`. A completed record stays in place; mark it superseded and link the successor instead of deleting it.
- Small diagrams or redacted excerpts may live in the record when they are genuinely useful. Do not commit large raw logs, binaries, generated build outputs, secrets, tokens, private keys, or personal/screen-reader user data. Record commands, short evidence snippets, and links to artifacts or CI runs instead.
- Link the task in the PR description (there is a field in the pull request template) and, when practical, add a commit trailer `Task: tasks/YYYY/MM/DD/slug.md`. Existing upstream notes use the historical short form `Task: YYYY/MM/DD/slug`; new SAGA records use the full path.

## What a useful record contains

A good record is short enough to read in a few minutes but complete enough to reproduce the reasoning:

1. **Context and problem** — what was broken or unknown, user impact, constraints, prior attempts.
2. **Scope and non-goals** — what this task changes and deliberately leaves alone.
3. **Findings and evidence** — code paths with exact file/function names, measurements, logs, CI run IDs, test results, environment; separate observed facts from hypotheses.
4. **Decision and alternatives** — chosen approach and why; rejected simpler alternatives and the reason each failed or was not chosen.
5. **Changes** — user-visible behavior, files/subsystems, migration/compatibility implications, accessibility impact.
6. **Verification** — exact commands/tests run, platforms, results, and what was not verified (for example a real screen-reader check pending).
7. **Risks, limitations, follow-ups** — known gaps and tracked follow-up issues/PRs.
8. **References** — issues, PRs, docs, commit hashes, external documentation checked (with the date when online facts matter).

## Relationship to the engineering workflow

- Read related task records before changing a subsystem; link the new record to older findings or explicitly call out why they no longer apply.
- A task record complements an accessibility plan, release guide, or ADR; when a decision becomes long-lived project policy, update the proper `docs/` page and keep the task as the evidence trail.
- Reviewers should check that claims match evidence, secrets are absent, relative links work, and follow-ups are either linked or explicitly marked as not planned.
- Agents must follow [AGENTS.md](../AGENTS.md) and the [saga-tasks skill](../.opencode/skills/saga-tasks/SKILL.md) when deciding whether to create or update a task record. Ask the user before creating a record that would contain sensitive data.
- CI validates that every dated task file follows the path convention and has a title; it cannot judge the quality of the reasoning, so reviewers remain responsible for accuracy.
