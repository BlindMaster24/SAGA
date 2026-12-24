# OpenCode project configuration

This directory contains project-local instructions that OpenCode loads automatically:

- `skills/<name>/SKILL.md` — reusable workflows (accessibility, tasks, release/CI).
- `commands/<name>.md` — slash commands.
- `plugins/house-rules.js` — OpenCode port of the Claude Code `PostToolUse` house-rules check.
- `tests/house-rules.test.mjs` — unit and integration tests for the house-rules plugin.

## House-rules plugin

[`.claude/settings.json`](../.claude/settings.json) runs `tools/rules/hook.py` after `Edit|Write|MultiEdit` for Claude Code. OpenCode does not read that Claude hook configuration directly, so [`.opencode/plugins/house-rules.js`](plugins/house-rules.js) mirrors the same contract:

- It runs after OpenCode's `edit`, `write`, and `patch` tools (including namespaced names such as `files.edit`), and only for changed source files with `.cpp`, `.h`, `.mm`, or `.cxx` extensions. The rule logic itself remains single-sourced in [`tools/rules/hook.py`](../tools/rules/hook.py) and [`.clang-tidy`](../.clang-tidy); the plugin is only an adapter.
- It maps OpenCode arguments (`path`/`oldString`/`newString`, `path`/`content`, or `patchText`) into the Claude-compatible `tool_input`/`tool_response` JSON that `hook.py` reads from stdin, then runs it with Python in the project directory. Python is resolved from `SAGA_RULES_PYTHON` if set, otherwise platform candidates (`python`, `python3`, `py -3` on Windows; `python3`, `python` elsewhere).
- It never rewrites the file or duplicates rule logic. When `hook.py` rejects an edit (exit code 2), fails to run, or times out after 15 seconds, the plugin appends the diagnostic to the tool result content (OpenCode V2 `ctx.tool.hook("execute.after")`) or output string (V1 compatibility `tool.execute.after`), so the assistant sees what to fix. The edit itself has already been applied when a post-tool hook runs — fix the reported violation immediately and do not repeat it.
- The default export is self-contained (only Node built-ins; no `@opencode/plugin` import or `node_modules` dependency) and exposes both V2 `{ id, setup(ctx) }` and V1 `server(ctx)`. OpenCode auto-discovers files in `.opencode/plugins/`; no entry in `opencode.json` is needed.

Run the plugin tests with:

```bash
node .opencode/tests/house-rules.test.mjs
```

Preflight runs the same command. Tests load a temporary `.mjs` copy of the ESM plugin, exercise edit/write/patch payload mapping and patch parsing, run the real `tools/rules/hook.py` against banned Qt functions and long comment blocks, and verify both V2 and V1 feedback paths.
