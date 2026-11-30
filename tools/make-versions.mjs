// Theme versions with another wallpaper: theme/wow-azeroth-<name>.json and .webp, one per entry in src/versions.json.
//   node tools/make-versions.mjs                 every version
//   node tools/make-versions.mjs westfall cthun  some of them
// Each is a normal build of src/ with only the wallpaper (file and treatment) and the theme's name changed.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const P = (...a) => path.join(ROOT, ...a);
const read = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
const cfg = read(P("src/versions.json"));
const art = read(P("src/art.json"));
const want = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const bad = want.filter((n) => !cfg.versions[n]);
if (bad.length) throw new Error(`unknown version: ${bad.join(", ")}`);
const animated = fs.existsSync(P("src/animated.json")) ? Object.keys(read(P("src/animated.json")).variants) : [];
const names = Object.keys(cfg.versions).filter((n) => !animated.includes(n) && (!want.length || want.includes(n)));

for (const name of names) {
  const v = cfg.versions[name], id = `wow-azeroth-${name}`;
  if (!fs.existsSync(P(v.file))) throw new Error(`${name}: ${v.file} is missing`);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), `version-${name}-`));
  const src = path.join(tmp, "src"), out = path.join(tmp, "out");
  fs.cpSync(P("src"), src, { recursive: true });
  const wall = { ...art.wallpaper, ...cfg.wallpaper, ...v.wallpaper, file: v.file };
  fs.writeFileSync(path.join(src, "art.json"), JSON.stringify({ ...art, wallpaper: wall }, null, 1));
  const meta = read(path.join(src, "theme.json"));
  fs.writeFileSync(path.join(src, "theme.json"), JSON.stringify({ ...meta, id: v.id, name: v.name }, null, 1));
  execFileSync("node", [P("tools/build.mjs"), "--src", src, "--out", out, "--id", id, "--quiet"], { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"] });
  for (const ext of ["json", "webp"]) fs.copyFileSync(path.join(out, `${id}.${ext}`), P("theme", `${id}.${ext}`));
  console.log(`${name}: theme/${id}.json and .webp, ${(fs.statSync(P("theme", `${id}.webp`)).size / 1048576).toFixed(2)} MB`);
  fs.rmSync(tmp, { recursive: true, force: true });
}
