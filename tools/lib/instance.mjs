// Demo T3 homes, their servers, and a T3 runner that can only ever touch a demo home.
//
// Layout under DEMO_ROOT (default /home/agent/work/t3-wow-demo):
//   template/              the seeded demo copy every instance starts from
//     home/                T3CODE_HOME (T3's data: sqlite, themes, logs)
//     ironforge-weather/   the fake project (a git repo)
//     support/             fake hostnamectl, demo bash, demo gitconfig
//     threads.json         which seeded thread plays which role
//   inst-<name>/           one instance: the same layout, plus run.json (pid, port) and server.log
//
// Safety: every T3 command gets T3CODE_HOME=<demo home> and --base-dir <demo home>, and
// assertDemoHome() refuses any home outside DEMO_ROOT, so the box's own ~/.t3 is never used.

import { spawn, execFileSync } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

// The box's own T3 unless T3_WOW_T3_BIN names another build (a nightly unpacked under the home folder).
export const T3_BIN = process.env.T3_WOW_T3_BIN || "/usr/local/libexec/t3";
export const DEMO_ROOT = path.resolve(process.env.T3_WOW_DEMO_DIR ?? "/home/agent/work/t3-wow-demo");
export const TEMPLATE = path.join(DEMO_ROOT, "template");
export const PROJECT_NAME = "ironforge-weather";
export const MACHINE_NAME = "Stormwind";
export const DEMO_USER = "adventurer";
export const toolsDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const LIVE_HOME = path.resolve(process.env.HOME ?? "/home/agent", ".t3");

export const instDir = (name) => {
  if (!/^[a-z0-9][a-z0-9-]{0,31}$/.test(name)) throw new Error(`Instance name "${name}" must be lowercase letters, digits and dashes.`);
  return path.join(DEMO_ROOT, `inst-${name}`);
};
export const layout = (base) => ({
  base,
  home: path.join(base, "home"),
  project: path.join(base, PROJECT_NAME),
  support: path.join(base, "support"),
  runFile: path.join(base, "run.json"),
  logFile: path.join(base, "server.log"),
  lockFile: path.join(base, "lock"),
  threadsFile: path.join(base, "threads.json"),
  themesDir: path.join(base, "home", "userdata", "themes"),
});

export function assertDemoHome(home) {
  const h = path.resolve(home);
  const inside = (p, dir) => p === dir || p.startsWith(dir + path.sep);
  if (inside(h, LIVE_HOME) || inside(LIVE_HOME, h)) throw new Error(`Refusing to use ${h}: that is the box's own T3 data.`);
  if (!inside(h, DEMO_ROOT) || h === DEMO_ROOT) throw new Error(`Refusing to use ${h}: demo homes must live under ${DEMO_ROOT}.`);
  return h;
}

// --- environment for the demo server and CLI ------------------------------------------
// Our own Claude Code session's variables must not leak into the demo's agents.
const DROP_ENV = /^(CLAUDECODE|CLAUDE_CODE_(SESSION_ID|ENTRYPOINT|MESSAGING_\w+|CHILD_SESSION|EXECPATH|SESSION_ATTENDED)|CLAUDE_PID|CLAUDE_AGENT_SDK_VERSION|CLAUDE_EFFORT|T3CODE_\w+)$/;

export function demoEnv(L) {
  const env = {};
  for (const [k, v] of Object.entries(process.env)) if (!DROP_ENV.test(k)) env[k] = v;
  const bin = path.join(L.support, "bin");
  const shell = path.join(L.support, "shell", "bash");
  Object.assign(env, {
    T3CODE_HOME: assertDemoHome(L.home),
    PATH: `${bin}:${process.env.PATH}`,
    SHELL: shell,
    T3CODE_TERMINAL_SHELL: shell,
    GIT_CONFIG_GLOBAL: path.join(L.support, "gitconfig"),
    HISTFILE: path.join(L.support, "shell", "history"),
    T3_DEMO_RC: path.join(L.support, "shell", "bashrc"),
    T3_DEMO_MARKER: path.join(L.support, "shell", "loaded"),
  });
  return env;
}

// Rewritten on every server start, so fixes reach existing instances too.
export function writeSupport(L) {
  const bin = path.join(L.support, "bin");
  const shellDir = path.join(L.support, "shell");
  fs.mkdirSync(bin, { recursive: true });
  fs.mkdirSync(shellDir, { recursive: true });
  // T3 names the machine from /etc/machine-info or `hostnamectl --pretty` (found on PATH).
  const hostnamectl = path.join(bin, "hostnamectl");
  fs.writeFileSync(
    hostnamectl,
    `#!/bin/sh\nif [ "$1" = "--pretty" ] || [ "$1" = "hostname" ]; then echo "${MACHINE_NAME}"; exit 0; fi\nexec /usr/bin/hostnamectl "$@"\n`,
  );
  fs.chmodSync(hostnamectl, 0o755);
  // T3's terminal runs $T3CODE_TERMINAL_SHELL. Interactive starts get a neutral prompt and none of
  // the user's dotfiles; anything with -c (agents running commands) goes straight to /bin/bash.
  const shell = path.join(shellDir, "bash");
  fs.writeFileSync(
    shell,
    [
      "#!/bin/bash",
      // T3 reads PATH from `$SHELL -ilc '<capture>'`; the user's profile would drop our fake
      // hostnamectl from it, so put it back in front for that probe only.
      `if [ "$#" -ge 2 ] && [[ "\${!#}" == *__T3CODE_ENV_* ]]; then cmd="\${!#}"; set -- "\${@:1:$#-1}"; exec /bin/bash "$@" "export PATH=\\"${bin}:\\$PATH\\"; $cmd"; fi`,
      'for a in "$@"; do case "$a" in -c|-*c*) [ "${a#--}" = "$a" ] && exec /bin/bash "$@" ;; esac; done',
      `exec /bin/bash --noprofile --rcfile "${path.join(shellDir, "bashrc")}" -i`,
      "",
    ].join("\n"),
  );
  fs.chmodSync(shell, 0o755);
  fs.writeFileSync(
    path.join(shellDir, "bashrc"),
    [
      "# Demo shell for theme screenshots; the user's own dotfiles are not loaded.",
      `export PS1='${DEMO_USER}@${MACHINE_NAME.toLowerCase()} \\W $ '`,
      "export PROMPT_COMMAND=''",
      `export HISTFILE="${path.join(shellDir, "history")}"`,
      `touch "${path.join(shellDir, "loaded")}"`,
      "",
    ].join("\n"),
  );
  fs.writeFileSync(path.join(L.support, "gitconfig"), `[user]\n\tname = Demo Adventurer\n\temail = adventurer@example.invalid\n[init]\n\tdefaultBranch = main\n`);
}

// --- running t3 against a demo home ------------------------------------------------
// args must not include --base-dir; it is added for subcommands that accept it.
const BASE_DIR_CMDS = new Set(["serve", "pair", "theme", "project", "thread", "doctor", "auth", "trace"]);
export function t3Args(L, args) {
  const home = assertDemoHome(L.home);
  if (args.includes("--base-dir")) throw new Error("t3Args adds --base-dir itself");
  return BASE_DIR_CMDS.has(args[0]) ? [...args, "--base-dir", home] : args;
}

export function t3(L, args, opts = {}) {
  return execFileSync(T3_BIN, t3Args(L, args), {
    env: demoEnv(L),
    cwd: fs.existsSync(L.project) ? L.project : L.base,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
    maxBuffer: 64 * 1024 * 1024,
    ...opts,
  });
}

// Like t3() but never throws: returns { code, stdout, stderr }.
export function t3Try(L, args, opts = {}) {
  try {
    return { code: 0, stdout: t3(L, args, opts), stderr: "" };
  } catch (e) {
    return { code: e.status ?? 1, stdout: String(e.stdout ?? ""), stderr: String(e.stderr ?? e.message) };
  }
}

export function t3Background(L, args) {
  const child = spawn(T3_BIN, t3Args(L, args), { env: demoEnv(L), cwd: L.project, stdio: ["ignore", "pipe", "pipe"] });
  let out = "";
  child.stdout.on("data", (d) => (out += d));
  child.stderr.on("data", (d) => (out += d));
  child.on("error", () => {});
  child.output = () => out;
  return child;
}

// --- servers -------------------------------------------------------------------
function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.on("error", reject);
    s.listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function cmdline(pid) {
  try {
    return fs.readFileSync(`/proc/${pid}/cmdline`, "utf8").split("\0").join(" ");
  } catch {
    return "";
  }
}

// The recorded server, if its process is ours and it answers.
export async function liveServer(L) {
  let info;
  try {
    info = JSON.parse(fs.readFileSync(L.runFile, "utf8"));
  } catch {
    return null;
  }
  if (!cmdline(info.pid).includes(L.home)) return null;
  try {
    await fetch(info.base, { signal: AbortSignal.timeout(4000) });
  } catch {
    return null;
  }
  return info;
}

export async function startServer(L, { quiet = false } = {}) {
  const live = await liveServer(L);
  if (live) return live;
  await stopServer(L, { quiet: true }); // a stale process for this home, if any
  writeSupport(L);
  // A crashed server can leave its owner lock behind.
  for (const f of ["server-owner.sqlite", "server-owner.sqlite-journal", "server-runtime.json"])
    fs.rmSync(path.join(L.home, "userdata", f), { force: true });
  const port = await freePort();
  const logFd = fs.openSync(L.logFile, "w");
  const t0 = Date.now();
  const child = spawn(T3_BIN, t3Args(L, ["serve", "--port", String(port), "--host", "127.0.0.1", "--no-browser", L.project]), {
    env: demoEnv(L),
    cwd: L.project,
    stdio: ["ignore", logFd, logFd],
    detached: true,
  });
  child.unref();
  fs.closeSync(logFd);
  const base = `http://127.0.0.1:${port}`;
  for (;;) {
    await sleep(300);
    const log = fs.readFileSync(L.logFile, "utf8");
    if (/Pairing URL: /.test(log)) break;
    if (child.exitCode !== null || !cmdline(child.pid))
      throw new Error(`The demo T3 server for ${L.base} exited during start. See ${L.logFile}`);
    if (Date.now() - t0 > 90_000) throw new Error(`The demo T3 server didn't start within 90 s. See ${L.logFile}`);
  }
  const info = { pid: child.pid, port, base, startedAt: new Date().toISOString() };
  fs.writeFileSync(L.runFile, JSON.stringify(info, null, 2));
  if (!quiet) console.error(`started demo T3 for ${path.basename(L.base)} on ${base} (pid ${child.pid}, ${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  return info;
}

export async function stopServer(L, { quiet = false } = {}) {
  let info;
  try {
    info = JSON.parse(fs.readFileSync(L.runFile, "utf8"));
  } catch {
    return false;
  }
  fs.rmSync(L.runFile, { force: true });
  if (!cmdline(info.pid).includes(L.home)) return false;
  // The server runs in its own process group (detached), with its agents and terminals.
  const kill = (sig) => {
    try {
      process.kill(-info.pid, sig);
    } catch {
      try {
        process.kill(info.pid, sig);
      } catch {}
    }
  };
  kill("SIGTERM");
  for (let i = 0; i < 50 && cmdline(info.pid).includes(L.home); i++) await sleep(200);
  if (cmdline(info.pid).includes(L.home)) kill("SIGKILL");
  if (!quiet) console.error(`stopped demo T3 for ${path.basename(L.base)} (pid ${info.pid})`);
  return true;
}

// A fresh pairing URL for the running server (each browser session needs one).
export function pairingUrl(L) {
  const out = t3(L, ["pair", "--ttl", "15m", "--label", "theme-harness"]);
  const m = out.match(/Pairing URL: (\S+)/);
  if (!m) throw new Error("t3 pair printed no pairing URL");
  return m[1];
}

export const environmentId = (L) => fs.readFileSync(path.join(L.home, "userdata", "environment-id"), "utf8").trim();

// --- per-instance lock: one command per instance at a time ----------------------------
export async function withLock(L, fn, { waitMs = 15 * 60_000 } = {}) {
  const t0 = Date.now();
  let warned = false;
  for (;;) {
    try {
      fs.writeFileSync(L.lockFile, String(process.pid), { flag: "wx" });
      break;
    } catch {
      const pid = Number(fs.readFileSync(L.lockFile, "utf8").trim() || 0);
      if (!pid || !cmdline(pid)) {
        fs.rmSync(L.lockFile, { force: true });
        continue;
      }
      if (Date.now() - t0 > waitMs) throw new Error(`Instance ${path.basename(L.base)} is busy (pid ${pid}).`);
      if (!warned) console.error(`waiting for another command on ${path.basename(L.base)} (pid ${pid}) to finish…`), (warned = true);
      await sleep(1000);
    }
  }
  const release = () => {
    try {
      if (fs.readFileSync(L.lockFile, "utf8").trim() === String(process.pid)) fs.rmSync(L.lockFile, { force: true });
    } catch {}
  };
  process.once("exit", release);
  try {
    return await fn();
  } finally {
    release();
  }
}

// --- instances: copies of the template ---------------------------------------------
export const isSeeded = () => fs.existsSync(path.join(TEMPLATE, "seeded"));

// Rewrite absolute paths stored in T3's sqlite (project root, worktrees) from one copy to another.
async function rewritePaths(dbFile, pairs) {
  const { DatabaseSync } = await import("node:sqlite");
  const db = new DatabaseSync(dbFile);
  let changed = 0;
  try {
    db.exec("BEGIN");
    const all = db.prepare("select name, sql from sqlite_master where type='table'").all();
    // Full-text search tables and their shadow tables can't be updated directly; they only
    // index message text, not paths.
    const virtual = all.filter((r) => /^CREATE VIRTUAL/i.test(r.sql ?? "")).map((r) => r.name);
    const tables = all.map((r) => r.name).filter((n) => !virtual.some((v) => n === v || n.startsWith(`${v}_`)) && !n.startsWith("sqlite_"));
    for (const t of tables) {
      const cols = db.prepare(`pragma table_info("${t}")`).all().filter((c) => /TEXT|^$/i.test(c.type ?? ""));
      for (const c of cols)
        for (const [from, to] of pairs) {
          const r = db.prepare(`update "${t}" set "${c.name}" = replace("${c.name}", ?, ?) where typeof("${c.name}")='text' and instr("${c.name}", ?) > 0`).run(from, to, from);
          changed += Number(r.changes);
        }
    }
    db.exec("COMMIT");
    db.exec("PRAGMA wal_checkpoint(TRUNCATE)");
  } finally {
    db.close();
  }
  return changed;
}

export async function ensureInstance(name) {
  const base = instDir(name);
  const L = layout(base);
  assertDemoHome(L.home);
  if (fs.existsSync(L.threadsFile)) return L;
  if (!isSeeded()) throw new Error(`No seeded template yet. Run: node ${path.join(toolsDir, "demo.mjs")} setup`);
  const T = layout(TEMPLATE);
  if (await liveServer(T)) throw new Error("The template's server is running (setup in progress?). Try again when it has stopped.");
  console.error(`creating instance ${name} from the template…`);
  fs.rmSync(base, { recursive: true, force: true });
  fs.mkdirSync(base, { recursive: true });
  fs.cpSync(T.home, L.home, { recursive: true, verbatimSymlinks: true });
  fs.cpSync(T.project, L.project, { recursive: true, verbatimSymlinks: true });
  const ud = path.join(L.home, "userdata");
  for (const f of ["server-owner.sqlite", "server-owner.sqlite-journal", "server-runtime.json"]) fs.rmSync(path.join(ud, f), { force: true });
  fs.rmSync(path.join(ud, "provider-processes"), { recursive: true, force: true });
  fs.rmSync(path.join(ud, "logs"), { recursive: true, force: true });
  fs.rmSync(path.join(ud, "themes"), { recursive: true, force: true });
  await rewritePaths(path.join(ud, "statev2.sqlite"), [
    [T.project, L.project],
    [T.home, L.home],
    [T.support, L.support],
  ]);
  fs.copyFileSync(T.threadsFile, L.threadsFile);
  writeSupport(L);
  return L;
}

export function threads(L) {
  return JSON.parse(fs.readFileSync(L.threadsFile, "utf8"));
}

export function listInstances() {
  if (!fs.existsSync(DEMO_ROOT)) return [];
  return fs
    .readdirSync(DEMO_ROOT)
    .filter((d) => d.startsWith("inst-"))
    .map((d) => d.slice(5));
}
