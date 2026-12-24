---
name: saga-tasks
description: Decide when SAGA needs a dated task record under tasks/, create it from tasks/TEMPLATE.md, update it with honest evidence, and link it in commits and pull requests. Use before non-trivial investigations, feature work, migrations, accessibility flows, CI/release changes, performance/debugging work, or multi-session tasks.
---

# SAGA engineering task records

Use this skill whenever work may meet the task-record triggers in [tasks/README.md](../../../tasks/README.md). Read AGENTS.md and the relevant docs first.

## Rules

- Create `tasks/YYYY/MM/DD/short-kebab-title.md` from [tasks/TEMPLATE.md](../../../tasks/TEMPLATE.md) for non-trivial work: cross-component investigation, data/format/protocol/migration/crypto/security decisions, accessibility flows, performance/memory/concurrency, CI/releases, algorithms, multi-session or agent-assisted work, or valuable negative results.
- Do not create a task for trivial changes fully explained by commit, tests, and PR (typos, formatting, one-line fixes, routine bumps, small docs). Do not use tasks as a backlog — open an issue for planned work.
- Use the task start date in UTC and an immutable lowercase hyphenated slug. Never rename or delete completed records; mark superseded and link the successor.
- Keep the record factual and concise. Include context, scope/non-goals, findings with file/function/command/run evidence, decision and rejected alternatives, changes, verification (including what was not tested), risks/follow-ups, and references. Say explicitly when there is no code change.
- Never put secrets, tokens, private keys, credentials, private user logs, or unredacted screen-reader user data in a task. Do not paste huge logs or generated artifacts; link them and quote only what proves the point.
- Honesty: record automated checks separately from real screen-reader/manual checks; never claim unverified platforms or tests passed. Check current online facts (action versions, APIs, docs) and record sources/dates when relevant.
- Link the record in the PR description and, when practical, add the commit trailer `Task: tasks/YYYY/MM/DD/slug.md`. Update status to done/blocked/superseded before finishing.
- Do not launch subagents unless the user explicitly asks; the task record must capture the work actually done by the assistant/user.
