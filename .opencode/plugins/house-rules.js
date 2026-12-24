import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";

const PLUGIN_ID = "saga.house-rules";
const HOOK_TIMEOUT_MS = 15_000;
const SOURCE_FILE = /\.(?:cpp|h|mm|cxx)$/i;

export function toolKind(name) {
  const leaf = String(name ?? "").trim().toLowerCase().split(/[.:/]/).pop();
  if (leaf === "edit" || leaf === "multiedit") return "edit";
  if (leaf === "write") return "write";
  if (leaf === "patch" || leaf === "apply_patch") return "patch";
  return null;
}

function firstString(...values) {
  return values.find((value) => typeof value === "string");
}

function firstPath(args) {
  return firstString(args?.path, args?.filePath, args?.file_path, args?.filename, args?.file);
}

function unquote(value) {
  const trimmed = value.trim();
  return trimmed.startsWith('"') && trimmed.endsWith('"') ? trimmed.slice(1, -1) : trimmed;
}

function resolveProjectPath(projectDir, value) {
  return path.isAbsolute(value) ? path.normalize(value) : path.resolve(projectDir, value);
}

function makePayload(toolName, rawPath, fields, projectDir) {
  const filePath = resolveProjectPath(projectDir, rawPath);
  return {
    toolName,
    filePath,
    payload: {
      hook_event_name: "PostToolUse",
      tool_name: toolName,
      tool_input: { file_path: filePath, ...fields },
      tool_response: { filePath },
    },
  };
}

export function parsePatch(patchText) {
  const lines = String(patchText ?? "").split(/\r?\n/);
  const blocks = [];
  let block = null;
  const finish = () => {
    if (!block) return;
    if (block.oldString.length || block.newString.length) {
      blocks.push({
        path: block.path,
        oldString: block.oldString.join("\n"),
        newString: block.newString.join("\n"),
      });
    }
    block = null;
  };
  for (const line of lines) {
    if (line === "*** Begin Patch") continue;
    if (line === "*** End Patch") {
      finish();
      continue;
    }
    const header = line.match(/^\*\*\* (Add File|Update File|Delete File):\s*(.+?)\s*$/);
    if (header) {
      finish();
      if (header[1] === "Delete File") continue;
      block = { path: unquote(header[2]), oldString: [], newString: [] };
      continue;
    }
    if (!block) continue;
    const move = line.match(/^\*\*\* Move to:\s*(.+?)\s*$/);
    if (move) {
      block.path = unquote(move[1]);
      continue;
    }
    if (line.startsWith("@@") || line.startsWith("\\") || line.startsWith("***")) continue;
    if (line.startsWith("+")) {
      block.newString.push(line.slice(1));
    } else if (line.startsWith("-")) {
      block.oldString.push(line.slice(1));
    } else if (line.startsWith(" ")) {
      block.oldString.push(line.slice(1));
      block.newString.push(line.slice(1));
    }
  }
  finish();
  return blocks;
}

export function buildPayloads(toolName, args, projectDir = process.cwd()) {
  const kind = toolKind(toolName);
  if (!kind || !args || typeof args !== "object") return [];
  if (kind === "write") {
    const rawPath = firstPath(args);
    if (!rawPath) return [];
    const content = firstString(args.content, args.text);
    return [makePayload("Write", rawPath, content === undefined ? {} : { content }, projectDir)];
  }
  if (kind === "edit") {
    const basePath = firstPath(args);
    const edits = Array.isArray(args.edits) ? args.edits : [args];
    const payloads = [];
    for (const edit of edits) {
      if (!edit || typeof edit !== "object") continue;
      const rawPath = firstPath(edit) || basePath;
      if (!rawPath) continue;
      const oldString = firstString(edit.oldString, edit.old_string, edit.oldText, edit.old_text);
      const newString = firstString(edit.newString, edit.new_string, edit.newText, edit.new_text, edit.replacement);
      if (oldString === undefined && newString === undefined) continue;
      payloads.push(makePayload("Edit", rawPath, {
        old_string: oldString ?? "",
        new_string: newString ?? "",
      }, projectDir));
    }
    return payloads;
  }
  const patchText = firstString(args.patchText, args.patch, args.text, args.diff);
  if (!patchText) return [];
  return parsePatch(patchText).map((block) => makePayload("Edit", block.path, {
    old_string: block.oldString,
    new_string: block.newString,
  }, projectDir));
}

function pythonCandidates() {
  const override = process.env.SAGA_RULES_PYTHON?.trim();
  if (override) return [{ command: override, args: [] }];
  if (process.platform === "win32") {
    return [
      { command: "python", args: [] },
      { command: "python3", args: [] },
      { command: "py", args: ["-3"] },
    ];
  }
  return [
    { command: "python3", args: [] },
    { command: "python", args: [] },
  ];
}

function runProcess(command, args, input, cwd) {
  return new Promise((resolve) => {
    let stdout = "";
    let stderr = "";
    let settled = false;
    let timer;
    const child = spawn(command, args, {
      cwd,
      env: { ...process.env, CLAUDE_PROJECT_DIR: cwd },
      stdio: ["pipe", "pipe", "pipe"],
      windowsHide: true,
    });
    const finish = (result) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(result);
    };
    timer = setTimeout(() => {
      child.kill();
      finish({ exitCode: null, stdout, stderr, timedOut: true });
    }, HOOK_TIMEOUT_MS);
    child.on("error", (spawnError) => finish({ exitCode: null, stdout, stderr, spawnError }));
    child.stdout?.on("data", (chunk) => { stdout += chunk; });
    child.stderr?.on("data", (chunk) => { stderr += chunk; });
    child.on("close", (exitCode) => finish({ exitCode, stdout, stderr }));
    child.stdin?.on("error", () => {});
    child.stdin?.end(input);
  });
}

async function invokeHook(payload, projectDir) {
  const hookPath = path.join(projectDir, "tools", "rules", "hook.py");
  if (!existsSync(hookPath)) {
    return { exitCode: 127, stdout: "", stderr: "house-rules hook not found: " + hookPath };
  }
  let missing = null;
  for (const candidate of pythonCandidates()) {
    const result = await runProcess(candidate.command, [...candidate.args, hookPath], JSON.stringify(payload), projectDir);
    if (result.spawnError?.code === "ENOENT") {
      missing = result.spawnError;
      continue;
    }
    return result;
  }
  return { exitCode: 127, stdout: "", stderr: "unable to start Python for house-rules hook: " + (missing?.message ?? "no interpreter") };
}

function violationMessage(item, result) {
  const detail = (result.stderr || result.stdout || "").trim();
  if (result.timedOut) return "SAGA house-rules check timed out for " + item.filePath;
  if (result.exitCode === 2) {
    return detail || "SAGA house-rules check rejected the edit to " + item.filePath;
  }
  if (result.exitCode !== 0) {
    return "SAGA house-rules check failed to run for " + item.filePath + " (exit " + (result.exitCode ?? "none") + "): " + (detail || "no diagnostics");
  }
  return null;
}

export async function inspectToolCall(toolName, args, projectDir = process.cwd()) {
  const payloads = buildPayloads(toolName, args, projectDir).filter((item) => SOURCE_FILE.test(item.filePath));
  const messages = [];
  for (const item of payloads) {
    const result = await invokeHook(item.payload, projectDir);
    const message = violationMessage(item, result);
    if (message) messages.push(message);
  }
  return { checked: payloads.length, messages };
}

export async function reportToolAfter({ tool, args, projectDir = process.cwd(), append }) {
  const report = await inspectToolCall(tool, args, projectDir);
  if (report.messages.length && typeof append === "function") {
    append(report.messages.join("\n\n"));
  }
  return report;
}

function appendV2Warning(result, message) {
  if (!result || typeof result !== "object") return;
  if (typeof result.content === "string") {
    result.content = result.content.length ? result.content + "\n\n" + message : message;
  } else if (Array.isArray(result.content)) {
    result.content = [...result.content, { type: "text", text: message }];
  } else {
    result.content = message;
  }
}

function appendV1Warning(output, message) {
  if (!output || typeof output !== "object") return;
  if (typeof output.output === "string") {
    output.output = output.output.length ? output.output + "\n\n" + message : message;
  } else if (output.output === undefined || output.output === null) {
    output.output = message;
  } else {
    output.metadata = { ...(output.metadata && typeof output.metadata === "object" ? output.metadata : {}), houseRules: message };
  }
}

function resolveDirectory(ctx) {
  return ctx?.location?.directory
    ?? ctx?.location?.worktree
    ?? ctx?.directory
    ?? ctx?.project?.worktree
    ?? ctx?.project?.directory
    ?? process.cwd();
}

export default {
  id: PLUGIN_ID,
  async setup(ctx) {
    const projectDir = resolveDirectory(ctx);
    if (typeof ctx?.tool?.hook !== "function") return;
    await ctx.tool.hook("execute.after", async (event) => {
      if (event?.status !== "completed") return;
      await reportToolAfter({
        tool: event.tool,
        args: event.input,
        projectDir,
        append: (message) => appendV2Warning(event.result, message),
      });
    });
  },
  async server(ctx = {}) {
    const projectDir = resolveDirectory(ctx);
    return {
      "tool.execute.after": async (input, output) => {
        await reportToolAfter({
          tool: input?.tool,
          args: output?.args ?? input?.args,
          projectDir,
          append: (message) => appendV1Warning(output, message),
        });
      },
    };
  },
};
