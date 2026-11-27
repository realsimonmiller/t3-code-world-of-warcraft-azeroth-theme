#!/usr/bin/env node
// Demo harness: a private copy of T3 Code 0.1.11 on this box, driven by headless Chrome, that
// screenshots any view with any theme file. See docs/harness.md.
//
//   node tools/demo.mjs setup [--reseed]
//   node tools/demo.mjs shot <theme.json> [views…] --instance <name> [--out <dir>] [--width 1600] [--height 1000] [--scale 2] [--state <Word>] [--reduced-motion]
//   node tools/demo.mjs turn <theme.json> --instance <name> [--out <dir>]
//   node tools/demo.mjs eval <theme.json> <probe.js> [view] --instance <name>
//   node tools/demo.mjs run  <theme.json> <script.mjs> --instance <name> [--out <dir>]
//   node tools/demo.mjs start <name> | stop <name> | stop --all | list
//
// The theme's image sits beside the JSON as <same basename>.webp|png|jpg. The theme id is the
// JSON's basename.

import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { DEMO_ROOT, ensureInstance, instDir, layout, listInstances, liveServer, startServer, stopServer, t3Background, withLock } from "./lib/instance.mjs";
import { seed } from "./lib/seed.mjs";
import { applyTheme, cssDiffInPage, resolveTheme, waitForImageInPage } from "./lib/theme.mjs";
import { VIEWS, openApp, smallJpg } from "./lib/app.mjs";

const USAGE = `Usage:
  node tools/demo.mjs setup [--reseed]
  node tools/demo.mjs shot <theme.json> [views…] --instance <name> [--out <dir>] [--width 1600] [--height 1000] [--scale 2] [--state <Word>] [--reduced-motion]
  node tools/demo.mjs turn <theme.json> --instance <name> [--out <dir>]
  node tools/demo.mjs eval <theme.json> <probe.js> [view] --instance <name>
  node tools/demo.mjs run <theme.json> <script.mjs> --instance <name> [--out <dir>]
  node tools/demo.mjs start <name> | stop <name> | stop --all | list
Views: ${VIEWS.join(", ")} (default: new thread rich panels)`;

const VALUE_FLAGS = new Set(["--instance", "--out", "--width", "--height", "--scale", "--state"]);
const opts = {};
const pos = [];
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (VALUE_FLAGS.has(a)) opts[a.slice(2)] = argv[++i];
  else if (a.startsWith("--") && a.includes("=") && VALUE_FLAGS.has(a.split("=")[0])) opts[a.slice(2).split("=")[0]] = a.split("=").slice(1).join("=");
  else if (a === "--reseed" || a === "--all" || a === "--reduced-motion" || a === "--keep-open") opts[a.slice(2)] = true;
  else if (a === "-h" || a === "--help") (console.log(USAGE), process.exit(0));
  else if (a.startsWith("--")) fail(`Unknown option ${a}`);
  else pos.push(a);
}
const [command, ...rest] = pos;

function fail(msg) {
  console.error(`${msg}\n\n${USAGE}`);
  process.exit(1);
}
const num = (v, d) => (v === undefined ? d : Number(v));
const viewport = { width: num(opts.width, 1600), height: num(opts.height, 1000), scale: num(opts.scale, 2) };
const instanceName = () => opts.instance ?? fail("This command needs --instance <name> (any short name; each agent should use its own).");
const elapsed = (t0) => `${((Date.now() - t0) / 1000).toFixed(1)} s`;

// Start (or reuse) the instance, publish the theme, open the app, wait for the theme, run fn.
async function withThemedApp(themeFile, fn, { needsOut = true } = {}) {
  const theme = resolveTheme(themeFile);
  const name = instanceName();
  const L = await ensureInstance(name);
  const outDir = path.resolve(opts.out ?? path.join(DEMO_ROOT, "shots", name, theme.id));
  if (needsOut) fs.mkdirSync(outDir, { recursive: true });
  return withLock(L, async () => {
    const t0 = Date.now();
    const server = await startServer(L);
    const published = applyTheme(L, theme);
    const app = await openApp(L, server, { ...viewport, colorScheme: theme.appearance, reducedMotion: opts["reduced-motion"] ? "reduce" : "no-preference" });
    try {
      // Wait until T3 has installed the theme sheet (and decoded the image, if any).
      let diff;
      for (let i = 0; i < 40; i++) {
        diff = await app.page.evaluate(cssDiffInPage, theme.css);
        if (diff.installedSheetFound) break;
        await app.page.waitForTimeout(250);
      }
      const warnings = [...published.warnings];
      if (theme.css && !diff.installedSheetFound) warnings.push("T3 did not install the theme's CSS in the page (rejected, or the theme didn't switch).");
      else if (diff.dropped.length) {
        warnings.push(`T3's CSS filter dropped ${diff.dropped.length} of ${diff.parsedDeclarations} declarations:`);
        for (const d of diff.dropped.slice(0, 25)) warnings.push(`   ${d.rule} { ${d.decl} }`);
        if (diff.dropped.length > 25) warnings.push(`   … and ${diff.dropped.length - 25} more`);
      }
      if (theme.image) {
        const img = await app.page.evaluate(waitForImageInPage, 20_000);
        if (!img.ok) warnings.push(`The theme image ${path.basename(theme.image.path)} did not load within 20 s.`);
        else console.error(`image ${img.width}x${img.height}: T3 set --theme-background-image ${img.setAtMs ?? "?"} ms after the page started loading`);
      }
      for (const w of warnings) console.error(`warning: ${w}`);
      console.error(`theme ${theme.id} on instance ${name} ready in ${elapsed(t0)}`);
      return await fn({ app, theme, L, server, outDir, warnings });
    } catch (err) {
      const failure = path.join(L.base, "failure.png");
      await app.page.screenshot({ path: failure }).catch(() => {});
      console.error(`page at failure (not privacy-checked, keep it local): ${failure}`);
      throw err;
    } finally {
      await app.browser.close().catch(() => {});
    }
  });
}

const commands = {
  async setup() {
    console.log(`demo data: ${DEMO_ROOT}`);
    await seed({ reseed: !!opts.reseed });
    console.log(`Ready. Try: node tools/demo.mjs shot <theme.json> new thread --instance mine`);
  },

  async start() {
    const name = rest[0] ?? instanceName();
    const L = await ensureInstance(name);
    const info = await startServer(L);
    console.log(`${name}: ${info.base} (pid ${info.pid}, data ${L.base})`);
  },

  async stop() {
    const names = opts.all ? listInstances() : [rest[0] ?? instanceName()];
    for (const n of names) {
      const L = layout(instDir(n));
      if (!(await stopServer(L))) console.log(`${n}: not running`);
    }
  },

  async list() {
    for (const n of listInstances()) {
      const L = layout(instDir(n));
      const live = await liveServer(L);
      console.log(`${n.padEnd(16)} ${live ? `running on ${live.base} (pid ${live.pid})` : "stopped"}`);
    }
  },

  async shot() {
    const [themeFile, ...views] = rest;
    if (!themeFile) fail("shot needs a theme JSON file.");
    const names = views.length ? views : ["new", "thread", "rich", "panels"];
    for (const v of names) if (!VIEWS.includes(v)) fail(`Unknown view "${v}".`);
    await withThemedApp(themeFile, async ({ app, outDir }) => {
      const suffix = opts.state ? `-${opts.state.toLowerCase()}` : "";
      for (const v of names) {
        const t0 = Date.now();
        const saved = [];
        const snap = async (name) => {
          if (opts.state) await app.fakeState(opts.state), await app.page.waitForTimeout(400);
          const files = await app.shot(path.join(outDir, `${name}${suffix}.png`));
          saved.push(...files);
        };
        const r = await app.views[v](snap);
        if (!saved.length) await snap(v);
        await app.closeOverlays();
        console.log(`${v} (${elapsed(t0)}):\n  ${saved.join("\n  ")}`);
        void r;
      }
    });
  },

  // One real turn on the spare thread: frames while it works and just after it ends.
  async turn() {
    const [themeFile] = rest;
    if (!themeFile) fail("turn needs a theme JSON file.");
    await withThemedApp(themeFile, async ({ app, L, outDir }) => {
      const { page } = app;
      await app.openThread("spare");
      await app.setPanel("Toggle thread details panel", true);
      await app.setPanel("Toggle terminal drawer", false);
      await app.setPanel("Toggle right panel", false);
      const working = '[data-timeline-row-kind="working"], [data-timeline-row-kind="work-live"]';
      const child = t3Background(L, ["thread", "send", app.threads.spare.id, "Run the shell command `sleep 4` with your Bash tool, then reply with just the word: done"]);
      await page.waitForSelector(working, { timeout: 90_000 });
      const started = Date.now();
      let n = 0;
      const pngs = [];
      // PNG only while the clock runs; the small JPGs are made afterwards. File names carry
      // the real capture time, which can lag the target by the time a screenshot takes.
      const take = async (phase, since) => {
        const at = Date.now() - since;
        const [png] = await app.shot(path.join(outDir, `turn-${String(++n).padStart(2, "0")}-${phase}-${at}ms.png`), { jpg: false });
        pngs.push(png);
      };
      for (const at of [100, 1000, 3000]) {
        await page.waitForTimeout(Math.max(0, at - (Date.now() - started)));
        await take("working", started);
      }
      await page.waitForSelector(working, { state: "detached", timeout: 180_000 });
      const done = Date.now();
      for (const at of [100, 400, 700, 1000, 1500, 2000, 3000, 4000]) {
        await page.waitForTimeout(Math.max(0, at - (Date.now() - done)));
        await take("done", done);
      }
      for (const png of pngs) console.log(`  ${png}\n  ${smallJpg(png)}`);
      await new Promise((r) => (child.exitCode !== null ? r() : child.on("exit", r)));
    });
  },

  // Run a script's body in the page (as an async function) after a view; print its result.
  async eval() {
    const [themeFile, probe, view = "thread"] = rest;
    if (!themeFile || !probe) fail("eval needs a theme JSON file and a probe script.");
    if (!VIEWS.includes(view)) fail(`Unknown view "${view}".`);
    const body = fs.readFileSync(path.resolve(probe), "utf8");
    await withThemedApp(
      themeFile,
      async ({ app }) => {
        await app.views[view](async () => {});
        if (opts.state) await app.fakeState(opts.state);
        const result = await app.page.evaluate(`(async () => {\n${body}\n})()`);
        console.log(typeof result === "string" ? result : JSON.stringify(result, null, 2));
      },
      { needsOut: false },
    );
  },

  // Run a Playwright script: export default async ({ page, views, shot, fakeState, ... }) => {}
  async run() {
    const [themeFile, script] = rest;
    if (!themeFile || !script) fail("run needs a theme JSON file and a script.");
    const { default: fn } = await import(pathToFileURL(path.resolve(script)).href);
    if (typeof fn !== "function") fail(`${script} needs a default export that is an async function.`);
    await withThemedApp(themeFile, async ({ app, theme, outDir, L, server, warnings }) => {
      const shot = async (name) => {
        const files = await app.shot(path.join(outDir, `${name}.png`));
        console.log(files.join("\n"));
        return files[0];
      };
      const result = await fn({
        page: app.page,
        views: app.views,
        openThread: app.openThread,
        setPanel: app.setPanel,
        fakeState: app.fakeState,
        shot,
        smallJpg,
        threads: app.threads,
        theme,
        outDir,
        base: server.base,
        instanceDir: L.base,
        warnings,
      });
      if (result !== undefined) console.log(typeof result === "string" ? result : JSON.stringify(result, null, 2));
    });
  },
};

if (!commands[command]) fail(command ? `Unknown command "${command}".` : "Missing a command.");
try {
  await commands[command]();
  process.exit(0);
} catch (err) {
  console.error(`\nerror: ${err.message}`);
  process.exit(1);
}
