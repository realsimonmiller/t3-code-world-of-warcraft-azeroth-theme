// Build the template demo copy: a fresh T3 home, the fake project, and seeded threads made
// by real agent turns on a small model.

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { TEMPLATE, layout, startServer, stopServer, t3, t3Try, toolsDir, writeSupport, liveServer, assertDemoHome, isSeeded } from "./instance.mjs";

export const SEED_PROVIDER = process.env.SEED_PROVIDER ?? "claudeAgent";
export const SEED_MODEL = process.env.SEED_MODEL ?? "claude-haiku-5-5";

// Created in this order; the sidebar lists newest first, so "edit" ends up on top.
export const SEED = [
  {
    role: "failed",
    title: "Summon the weather elemental",
    // An unknown model is refused before a thread exists, so the turn kills its own agent
    // process instead: T3 records "Claude Code process terminated by signal SIGKILL".
    message: "This is a crash test of a screenshot harness. Run exactly this shell command with your Bash tool, and nothing else: kill -9 $PPID",
    expect: "fail",
  },
  {
    role: "input",
    title: "Choose the default unit",
    message:
      "Before changing anything, use your AskUserQuestion tool to ask me one multiple-choice question: should forecasts default to Celsius or Fahrenheit? Offer exactly those two options. Then stop and wait for my answer. Do not edit files.",
    expect: "input",
  },
  {
    role: "plain",
    title: "What does units.ts export?",
    message: "Don't change any files. In one plain sentence, with no formatting: what does src/units.ts export?",
  },
  {
    role: "rich",
    title: "Forecast style guide",
    message: [
      "Don't change or create any files and don't run any tools. Reply with a short style guide for forecast messages, in Markdown.",
      "It must contain, in this order:",
      "1. an H2 heading;",
      "2. a paragraph that uses **bold**, *italic*, inline `code` (for example `describe()`) and a link to https://example.com/weather;",
      "3. a horizontal rule, written as --- on its own line;",
      "4. on its own line, exactly this image: ![Quest Complete](docs/quest-complete.jpg)",
      "5. an H3 heading;",
      "6. a bullet list of three items, the second with one nested sub-bullet;",
      "7. a numbered list of three steps;",
      "8. a table with three columns (Zone, Typical °F, Warning) and four rows: Ironforge, Dun Morogh, Kharanos, Loch Modan;",
      "9. a blockquote holding a one-line dwarven traveller's proverb;",
      "10. another H3 heading, then a short fenced `ts` code block of two lines;",
      "11. a one-sentence closing paragraph.",
      "Keep it under 260 words.",
    ].join("\n"),
  },
  {
    role: "spare",
    title: "Turn test bench",
    message: "Don't change any files. Reply with just the word: ready",
  },
  {
    role: "edit",
    title: "Add a Celsius option",
    message: "Don't change any files. Read src/forecast.ts and say in one short sentence what describe() returns.",
  },
];

// Typed into the composer in a real browser after the CLI seeding, so the threads also hold
// ordinary user bubbles (messages sent with the CLI show as a collapsed "Agent" pill instead).
export const UI_FOLLOW_UPS = [
  {
    role: "plain",
    message: "Thanks. And in one plain sentence, what does src/index.ts print? Do not change any files.",
  },
  {
    role: "edit",
    message:
      "Please edit src/forecast.ts: give describe() an optional second parameter named options, typed as an object with an optional boolean celsius, defaulting to an empty object. When celsius is true, print the temperature in degrees Celsius using toCelsius from ./units.js, and keep Fahrenheit as the default. Make only that change. Then reply with two sentences and a short TypeScript usage example in a fenced code block.",
  },
];

// Created last, after the default permission for new threads is switched to supervised, so its
// turn stops at a real approval request.
export const APPROVAL = {
  role: "approval",
  title: "Write the travel notes",
  message: "Create the file NOTES.md containing the single line: Forecasts are in Fahrenheit. Use your Write tool, then reply with one short sentence.",
};

function freshTemplate(T) {
  assertDemoHome(T.home);
  fs.rmSync(TEMPLATE, { recursive: true, force: true });
  fs.mkdirSync(T.home, { recursive: true });
  fs.cpSync(path.join(toolsDir, "demo-project"), T.project, { recursive: true });
  writeSupport(T);
  const git = (...a) =>
    execFileSync("git", a, {
      cwd: T.project,
      env: { ...process.env, GIT_CONFIG_GLOBAL: path.join(T.support, "gitconfig"), GIT_CONFIG_NOSYSTEM: "1" },
      stdio: "ignore",
    });
  git("init", "-q", "-b", "main");
  git("add", "-A");
  git("commit", "-qm", "Forecast service for Ironforge");
}

function parseThreadId(out) {
  try {
    const j = JSON.parse(out);
    const found = [];
    const walk = (o) => {
      if (Array.isArray(o)) o.forEach(walk);
      else if (o && typeof o === "object") {
        for (const k of ["threadId", "id"]) if (typeof o[k] === "string" && !found.length) found.push(o[k]);
        Object.values(o).forEach(walk);
      }
    };
    walk(j);
    if (found.length) return found[0];
  } catch {}
  const m = out.match(/Thread (\S+)/);
  return m ? m[1] : null;
}

function threadInfo(T, id) {
  const r = t3Try(T, ["thread", "list", "--json", "--project", T.project]);
  try {
    return JSON.parse(r.stdout).find((t) => t.threadId === id) ?? null;
  } catch {
    return null;
  }
}

async function waitForRun(T, id, previousRunId, timeoutMs = 240_000) {
  const t0 = Date.now();
  for (;;) {
    const info = threadInfo(T, id);
    if (info && info.latestRunId !== previousRunId && ["completed", "failed", "cancelled", "waiting"].includes(info.status)) return info;
    if (Date.now() - t0 > timeoutMs) throw new Error(`Thread ${id} didn't finish within ${timeoutMs / 1000} s (status ${info?.status}).`);
    await new Promise((r) => setTimeout(r, 1500));
  }
}

function startThread(T, s, result) {
  const model = s.model ?? SEED_MODEL;
  const ts = Date.now();
  process.stdout.write(`thread ${s.role.padEnd(8)} "${s.title}" (${model}) … `);
  const r = t3Try(T, ["thread", "start", "--json", "--wait", "--title", s.title, "--provider", SEED_PROVIDER, "--model", model, ".", s.message], { timeout: 300_000 });
  let id = parseThreadId(r.stdout);
  if (!id) id = findIdByTitle(t3Try(T, ["thread", "list", "--json", "--project", T.project]).stdout, s.title);
  const status = r.code === 0 ? "done" : r.code === 2 ? "waiting for the user" : `failed (exit ${r.code})`;
  console.log(`${status} in ${((Date.now() - ts) / 1000).toFixed(0)} s${id ? "" : " (no thread created)"}`);
  if (r.code !== 0 && !s.expect) console.log(`   ${(r.stderr || r.stdout).split("\n").filter(Boolean).slice(-3).join("\n   ")}`);
  if (!id) throw new Error(`Seeding "${s.title}" made no thread:\n${(r.stderr || r.stdout).slice(-600)}`);
  result[s.role] = { id, title: s.title, status };
}

export async function seed({ reseed = false } = {}) {
  const T = layout(TEMPLATE);
  if (isSeeded() && !reseed) {
    console.log(`ok  template already seeded in ${TEMPLATE} (pass --reseed to rebuild it; existing instances keep their old copy)`);
    return;
  }
  if (await liveServer(T)) await stopServer(T);
  freshTemplate(T);
  const t0 = Date.now();
  const result = {};
  const settingsFile = path.join(T.home, "userdata", "settings.json");
  let server = await startServer(T);
  try {
    console.log(`project add ${T.project}`);
    t3(T, ["project", "add", "--title", "ironforge-weather", T.project]);
    for (const s of SEED) startThread(T, s, result);
    fs.writeFileSync(T.threadsFile, JSON.stringify(result, null, 2));

    // Follow-ups typed in a real browser, for ordinary user bubbles.
    const { openApp } = await import("./app.mjs");
    const app = await openApp(T, server, { scale: 1 });
    try {
      for (const f of UI_FOLLOW_UPS) {
        const ts = Date.now();
        process.stdout.write(`browser  ${f.role.padEnd(8)} follow-up … `);
        const before = threadInfo(T, result[f.role].id)?.latestRunId;
        await app.openThread(f.role);
        const editor = app.page.locator('[data-testid="composer-editor"], .composer-tiptap [contenteditable="true"], .composer-tiptap').first();
        await editor.click();
        await app.page.keyboard.type(f.message, { delay: 2 });
        await app.page.waitForTimeout(300);
        await app.page.keyboard.press("Enter");
        const info = await waitForRun(T, result[f.role].id, before);
        console.log(`${info.status} in ${((Date.now() - ts) / 1000).toFixed(0)} s`);
        await app.page.waitForTimeout(1500);
      }
    } finally {
      await app.browser.close();
    }
    await new Promise((r) => setTimeout(r, 3000));
    await stopServer(T);

    // The approval thread: new threads get "approval-required" only while this one is created.
    const original = fs.existsSync(settingsFile) ? fs.readFileSync(settingsFile, "utf8") : null;
    const settings = original ? JSON.parse(original) : {};
    fs.writeFileSync(settingsFile, JSON.stringify({ ...settings, defaultRuntimeMode: "approval-required" }, null, 2));
    try {
      server = await startServer(T);
      startThread(T, { ...APPROVAL, expect: "approval" }, result);
      const info = threadInfo(T, result.approval.id);
      result.approval.runtimeMode = info?.runtimeMode;
      if (info?.runtimeMode !== "approval-required") console.log(`   note: the approval thread runs in "${info?.runtimeMode}", so it won't stop for approval.`);
      await new Promise((r) => setTimeout(r, 2000));
    } finally {
      await stopServer(T);
      if (original === null) fs.rmSync(settingsFile, { force: true });
      else fs.writeFileSync(settingsFile, original);
    }
  } finally {
    await stopServer(T, { quiet: true });
  }
  fs.writeFileSync(T.threadsFile, JSON.stringify(result, null, 2));
  fs.writeFileSync(path.join(TEMPLATE, "seeded"), new Date().toISOString());
  console.log(`ok  template seeded in ${((Date.now() - t0) / 1000).toFixed(0)} s: ${Object.keys(result).join(", ")}`);
}

export function findIdByTitle(json, title) {
  try {
    const found = [];
    const walk = (o) => {
      if (Array.isArray(o)) o.forEach(walk);
      else if (o && typeof o === "object") {
        if (o.title === title) for (const k of ["threadId", "id"]) if (typeof o[k] === "string") found.push(o[k]);
        Object.values(o).forEach(walk);
      }
    };
    walk(JSON.parse(json));
    return found[0] ?? null;
  } catch {
    return null;
  }
}
