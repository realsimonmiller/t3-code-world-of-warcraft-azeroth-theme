// Publishing a theme to a demo instance through T3's real path (`t3 theme set`), and finding
// out what T3 dropped on the way.

import fs from "node:fs";
import path from "node:path";
import { t3Try } from "./instance.mjs";

const IMAGE_EXTS = ["webp", "png", "jpg"];

export function resolveTheme(file) {
  const abs = path.resolve(file);
  if (!fs.existsSync(abs)) throw new Error(`No theme file at ${abs}`);
  const id = path.basename(abs, ".json");
  if (!/^[a-z0-9][a-z0-9-]{0,47}$/.test(id)) throw new Error(`"${id}" isn't a valid theme id: name the file <id>.json with lowercase letters, digits and dashes.`);
  const json = JSON.parse(fs.readFileSync(abs, "utf8"));
  let image = null;
  for (const ext of IMAGE_EXTS) {
    const p = path.join(path.dirname(abs), `${id}.${ext}`);
    if (!image && fs.existsSync(p)) image = { path: p, ext };
  }
  return { id, file: abs, json, css: typeof json.css === "string" ? json.css : "", appearance: json.appearance === "light" ? "light" : "dark", image };
}

// Static checks T3 would otherwise apply silently.
export function lintCss(css) {
  const warn = [];
  if (css.length > 100_000) warn.push(`css is ${css.length} characters; T3 0.1.11 refuses more than 100,000.`);
  // The browser's parser removes @import before T3's filter runs, so the in-page diff can't see it.
  if (/@import/i.test(css)) warn.push("css has @import; it is removed.");
  return warn;
}

export function applyTheme(L, theme) {
  fs.mkdirSync(L.themesDir, { recursive: true });
  for (const ext of IMAGE_EXTS) fs.rmSync(path.join(L.themesDir, `${theme.id}.${ext}`), { force: true });
  if (theme.image) fs.copyFileSync(theme.image.path, path.join(L.themesDir, `${theme.id}.${theme.image.ext}`));
  const r = t3Try(L, ["theme", "set", theme.file, "--id", theme.id], { timeout: 60_000 });
  const out = (r.stdout + r.stderr).split("\n").filter((l) => l.trim() && !/Managed policy|lockedSettings|organization:|path: '|^\s*[{}]\s*$/.test(l));
  if (r.code !== 0) throw new Error(`t3 theme set rejected ${path.basename(theme.file)}:\n${out.join("\n")}`);
  const warnings = [...lintCss(theme.css)];
  // Compare what T3 stored with what we gave it.
  const published = path.join(L.themesDir, `${theme.id}.json`);
  if (fs.existsSync(published)) {
    try {
      const stored = JSON.parse(fs.readFileSync(published, "utf8"));
      const storedCss = typeof stored.css === "string" ? stored.css : "";
      if (storedCss !== theme.css) warnings.push(`t3 theme set stored css of ${storedCss.length} characters; the file has ${theme.css.length}.`);
    } catch {}
  }
  return { warnings, output: out };
}

// Runs in the page: compare the CSS we sent (parsed fresh, before any filter) with the sheet
// T3 installed (after its filter). Returns what is missing.
export function cssDiffInPage(css) {
  const flatten = (rules, ctx, out) => {
    for (const r of rules) {
      let here = ctx;
      if (r instanceof CSSStyleRule) here = `${ctx}${r.selectorText}`;
      else if (r instanceof CSSKeyframesRule) here = `${ctx}@keyframes ${r.name}`;
      else if (r instanceof CSSKeyframeRule) here = `${ctx} ${r.keyText}`;
      else if (r instanceof CSSFontFaceRule) here = `${ctx}@font-face`;
      else if (r instanceof CSSPropertyRule) {
        out.push({ rule: `${ctx}@property ${r.name}`, decl: `initial-value: ${r.initialValue}` });
        continue;
      } else if (r.conditionText !== undefined) here = `${ctx}@${r.constructor.name.replace(/^CSS|Rule$/g, "").toLowerCase()} ${r.conditionText} > `;
      else if (r instanceof CSSLayerBlockRule) here = `${ctx}@layer ${r.name} > `;
      if (r.style instanceof CSSStyleDeclaration) {
        if (r.style.length === 0) out.push({ rule: here, decl: "(empty rule)" });
        for (let i = 0; i < r.style.length; i++) {
          const p = r.style.item(i);
          out.push({ rule: here, decl: `${p}: ${r.style.getPropertyValue(p)}${r.style.getPropertyPriority(p) ? " !important" : ""}` });
        }
      } else if (!r.cssRules) out.push({ rule: `${ctx}${r.cssText.slice(0, 80)}`, decl: "(at-rule)" });
      if (r.cssRules && !(r instanceof CSSKeyframesRule && false)) flatten(r.cssRules, r instanceof CSSStyleRule ? `${here} ` : here, out);
    }
    return out;
  };
  const fresh = new CSSStyleSheet();
  fresh.replaceSync(css);
  const want = flatten(fresh.cssRules, "", []);
  const key = (e) => `${e.rule}\u0000${e.decl}`;
  let best = null;
  let bestHit = -1;
  for (const s of document.adoptedStyleSheets) {
    let got;
    try {
      got = new Set(flatten(s.cssRules, "", []).map(key));
    } catch {
      continue;
    }
    const hit = want.filter((e) => got.has(key(e))).length;
    if (hit > bestHit) (bestHit = hit), (best = got);
  }
  const missing = best ? want.filter((e) => !best.has(key(e))) : want;
  return {
    parsedDeclarations: want.length,
    installedSheetFound: !!best && (bestHit > 0 || want.length === 0),
    dropped: missing.map((e) => ({ rule: e.rule.slice(0, 160), decl: e.decl.length > 200 ? `${e.decl.slice(0, 200)}… (${e.decl.length} chars)` : e.decl })),
  };
}

// Runs in the page: wait until the theme's background image variable is set and the image decodes.
export async function waitForImageInPage(timeoutMs) {
  const t0 = performance.now();
  for (;;) {
    const v = getComputedStyle(document.documentElement).getPropertyValue("--theme-background-image").trim();
    const m = v.match(/url\(["']?([^"')]+)/);
    if (m) {
      const img = new Image();
      img.src = m[1];
      try {
        await img.decode();
        return { ok: true, ms: Math.round(performance.now() - t0), width: img.naturalWidth, height: img.naturalHeight, setAtMs: window.__t3ImageAt ?? null };
      } catch {}
    }
    if (performance.now() - t0 > timeoutMs) return { ok: false, ms: Math.round(performance.now() - t0) };
    await new Promise((r) => setTimeout(r, 100));
  }
}
