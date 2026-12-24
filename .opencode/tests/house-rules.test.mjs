import assert from "node:assert/strict";
import { copyFile, mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const temp = await mkdtemp(path.join(tmpdir(), "saga-house-rules-"));
let mod;
try {
  const copy = path.join(temp, "house-rules.mjs");
  await copyFile(path.join(root, ".opencode", "plugins", "house-rules.js"), copy);
  mod = await import(pathToFileURL(copy).href);
} finally {
  await rm(temp, { recursive: true, force: true });
}

let passed = 0;
async function check(name, fn) {
  try {
    await fn();
    passed += 1;
    console.log("PASS " + name);
  } catch (error) {
    console.error("FAIL " + name);
    throw error;
  }
}

const probe = "__house_rules_probe__.cpp";

await check("tool kind normalization", () => {
  assert.equal(mod.toolKind("edit"), "edit");
  assert.equal(mod.toolKind("files.edit"), "edit");
  assert.equal(mod.toolKind("multiedit"), "edit");
  assert.equal(mod.toolKind("write"), "write");
  assert.equal(mod.toolKind("apply_patch"), "patch");
  assert.equal(mod.toolKind("read"), null);
});

await check("edit payload maps to Claude hook shape", () => {
  const items = mod.buildPayloads("edit", { path: "src/a.cpp", oldString: "old", newString: "new" }, root);
  assert.equal(items.length, 1);
  const filePath = path.resolve(root, "src/a.cpp");
  assert.equal(items[0].filePath, filePath);
  assert.deepEqual(items[0].payload, {
    hook_event_name: "PostToolUse",
    tool_name: "Edit",
    tool_input: { file_path: filePath, old_string: "old", new_string: "new" },
    tool_response: { filePath },
  });
});

await check("write payload maps content", () => {
  const items = mod.buildPayloads("write", { path: "src/new.cpp", content: "int x;\n" }, root);
  assert.equal(items.length, 1);
  assert.equal(items[0].payload.tool_input.content, "int x;\n");
  assert.equal(items[0].payload.tool_name, "Write");
});

await check("patch parser keeps add/update lines and skips delete", () => {
  const patch = [
    "*** Begin Patch",
    "*** Add File: src/new.cpp",
    "+int added;",
    "*** Update File: src/old.cpp",
    "@@",
    "-// old",
    "+// new",
    " int keep;",
    "*** Delete File: src/gone.cpp",
    "*** End Patch",
  ].join("\n");
  const blocks = mod.parsePatch(patch);
  assert.deepEqual(blocks, [
    { path: "src/new.cpp", oldString: "", newString: "int added;" },
    { path: "src/old.cpp", oldString: "// old\nint keep;", newString: "// new\nint keep;" },
  ]);
  const items = mod.buildPayloads("patch", { patchText: patch }, root);
  assert.equal(items.length, 2);
  assert.equal(items[1].payload.tool_input.old_string, "// old\nint keep;");
});

await check("real hook rejects banned Qt function", async () => {
  const report = await mod.inspectToolCall("edit", { path: probe, oldString: "", newString: "int f() { return qMin(1, 2); }\n" }, root);
  assert.equal(report.checked, 1);
  assert.equal(report.messages.length, 1);
  assert.match(report.messages[0], /qMin is banned/i);
});

await check("real hook rejects long comment block", async () => {
  const report = await mod.inspectToolCall("edit", { path: probe, oldString: "", newString: "// one\n// two\nint f();\n" }, root);
  assert.equal(report.messages.length, 1);
  assert.match(report.messages[0], /2-line comment/i);
});

await check("real hook accepts clean C++ and ignores markdown", async () => {
  const clean = await mod.inspectToolCall("edit", { path: probe, oldString: "", newString: "int f() { return 1; }\n" }, root);
  assert.deepEqual(clean.messages, []);
  const markdown = await mod.inspectToolCall("write", { path: "README.md", content: "qMin(1, 2)\n" }, root);
  assert.deepEqual(markdown, { checked: 0, messages: [] });
});

await check("real hook checks write and patch payloads", async () => {
  const write = await mod.inspectToolCall("write", { path: probe, content: "int f() { return qMin(1, 2); }\n" }, root);
  assert.equal(write.checked, 1);
  assert.equal(write.messages.length, 1);
  const patch = await mod.inspectToolCall("patch", {
    patchText: "*** Begin Patch\n*** Add File: src/probe.cpp\n+int f() { return qMin(1, 2); }\n*** End Patch",
  }, root);
  assert.equal(patch.checked, 1);
  assert.equal(patch.messages.length, 1);
});

await check("V2 setup appends feedback to result content", async () => {
  const plugin = mod.default;
  assert.equal(plugin.id, "saga.house-rules");
  let handler = null;
  await plugin.setup({
    location: { directory: root },
    tool: {
      hook: async (name, callback) => {
        assert.equal(name, "execute.after");
        handler = callback;
        return { dispose() {} };
      },
    },
  });
  assert.equal(typeof handler, "function");
  const event = {
    tool: "edit",
    status: "completed",
    input: { path: probe, oldString: "", newString: "int f() { return qMin(1, 2); }\n" },
    result: { content: "Edited file" },
  };
  await handler(event);
  assert.match(event.result.content, /Edited file/);
  assert.match(event.result.content, /qMin is banned/i);
  const clean = { ...event, input: { path: probe, oldString: "", newString: "int f() { return 1; }\n" }, result: { content: "Edited file" } };
  await handler(clean);
  assert.equal(clean.result.content, "Edited file");
});

await check("V1 server appends feedback to output", async () => {
  const hooks = await mod.default.server({ directory: root });
  assert.equal(typeof hooks["tool.execute.after"], "function");
  const args = { path: probe, oldString: "", newString: "int f() { return qMin(1, 2); }\n" };
  const output = { args, output: "Edited file" };
  await hooks["tool.execute.after"]({ tool: "edit" }, output);
  assert.match(output.output, /Edited file/);
  assert.match(output.output, /qMin is banned/i);
  const before = process.env.SAGA_RULES_PYTHON;
  try {
    process.env.SAGA_RULES_PYTHON = "definitely-not-a-python-interpreter";
    const failure = await mod.inspectToolCall("edit", { path: probe, oldString: "", newString: "int f();\n" }, root);
    assert.equal(failure.messages.length, 1);
    assert.match(failure.messages[0], /unable to start Python/i);
  } finally {
    if (before === undefined) delete process.env.SAGA_RULES_PYTHON;
    else process.env.SAGA_RULES_PYTHON = before;
  }
});

console.log("OPENCODE_HOUSE_RULES_PLUGIN_TESTS_PASS (" + passed + ")");
