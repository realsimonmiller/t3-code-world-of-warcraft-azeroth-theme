// Runs survey.js, pseudo.js, opaque.js and states.js in every view and writes one text file
// per view and probe. This made the first docs/hooks.md survey (T3 0.1.11); rerun it after a T3 update.
// Run: node tools/demo.mjs run <theme.json> tools/probes/survey-all.mjs --instance <name> --out <dir> --scale 1
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const PROBES = ["survey", "pseudo", "opaque", "states"];
const VIEWS = ["new", "thread", "rich", "plain", "failed", "panels", "menu", "settings", "settings-appearance", "tooltip", "palette", "input", "approval"];

export default async ({ page, views, outDir }) => {
  const run = async (label) => {
    for (const p of PROBES) {
      const body = fs.readFileSync(path.join(here, `${p}.js`), "utf8");
      const result = await page.evaluate(`(async () => {\n${body}\n})()`);
      fs.writeFileSync(path.join(outDir, `${label}.${p}.txt`), typeof result === "string" ? result : JSON.stringify(result, null, 2));
    }
  };
  for (const v of VIEWS) {
    await views[v](async () => {});
    await run(v);
    await page.keyboard.press("Escape");
  }
  // The two dialog kinds and the thread actions menu, caught while open.
  await views.dialog(async (name) => run(name));
  await views.thread();
  await page.getByRole("button", { name: /^Thread actions for / }).first().click();
  await page.waitForTimeout(600);
  await run("thread-actions-menu");
  await page.keyboard.press("Escape");
  await views["sidebar-variants"](async (name) => run(name));
  return `wrote ${fs.readdirSync(outDir).length} files to ${outDir}`;
};
