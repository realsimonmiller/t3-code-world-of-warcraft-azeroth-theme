#!/usr/bin/env node
// Build the Azeroth theme: src/ -> theme/wow-azeroth.json + theme/wow-azeroth.webp.
// See docs/build.md. Run from anywhere: node tools/build.mjs [--try group/name] [--quiet]

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const P = (...a) => path.resolve(ROOT, ...a);
const CACHE = P("tools/.cache");
const opt = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : dflt;
};
const SRC = opt("src", "src"); // for experiments: --src <dir> --out <dir> --id <theme id>
const OUT = opt("out", "theme");
const THEME_ID = opt("id", "wow-azeroth");
const LIMIT = 100_000;
const TOOL_VERSION = "7"; // bump to invalidate every cached encode
const argv = process.argv.slice(2);
const QUIET = argv.includes("--quiet");
const t0 = Date.now();

const errors = [];
const warnings = [];
const fail = (m) => errors.push(m);
class BuildError extends Error {}
const die = (m) => {
  throw new BuildError(m);
};

const readJson = (rel) => {
  try {
    return JSON.parse(fs.readFileSync(P(rel), "utf8"));
  } catch (e) {
    die(`${rel}: ${e.message}`);
  }
};
const sha = (...parts) => {
  const h = crypto.createHash("sha1");
  for (const p of parts) h.update(typeof p === "string" || Buffer.isBuffer(p) ? p : JSON.stringify(p));
  return h.digest("hex");
};
// Cache a Buffer-producing step on disk.
async function cached(key, make) {
  const f = path.join(CACHE, key);
  if (fs.existsSync(f)) return fs.readFileSync(f);
  const buf = await make();
  fs.mkdirSync(CACHE, { recursive: true });
  fs.writeFileSync(f, buf);
  return buf;
}

// ---------------------------------------------------------------------------------------
// Numbers in CSS
// ---------------------------------------------------------------------------------------
const trim = (n, d) => {
  let s = n.toFixed(d);
  if (s.includes(".")) s = s.replace(/0+$/, "").replace(/\.$/, "");
  return s === "-0" ? "0" : s;
};
// Pixels: two decimals, one from 100 px up (a twentieth of a pixel on a 1,400 px wide atlas scale is nothing).
const px = (n) => {
  const s = trim(n, Math.abs(n) >= 100 ? 1 : 2);
  return s === "0" ? "0" : `${s}px`;
};
// A size in percent: two decimals keep a 1,000 px box within a twentieth of a pixel.
const pc = (f) => `${trim(f * 100, 2)}%`;
// A position in percent moves the image by (ratio - 1) x box, so small sprites need more decimals.
const pcPos = (f, ratio) => `${trim(f * 100, Math.max(2, Math.min(6, Math.ceil(Math.log10(Math.max(ratio, 1)) + 1.2))))}%`;
const num = (n) => trim(n, 2);

// ---------------------------------------------------------------------------------------
// Sources: manifests and art.json
// ---------------------------------------------------------------------------------------
const manifest = new Map();
for (const f of fs.readdirSync(P("assets/manifest")).filter((f) => f.endsWith(".json")).sort()) {
  const group = f.replace(/\.json$/, "");
  for (const e of readJson(`assets/manifest/${f}`)) manifest.set(`${group}/${e.name}`, e);
}
const art = readJson(`${SRC}/art.json`);
const artSprites = art.sprites ?? {};
// Each part may keep its own sprite options in src/art/<part>.json ({ "group/name": {…} }), so
// authors working side by side never edit the same file. A key may be defined only once.
const artDir = P(SRC, "art");
if (fs.existsSync(artDir)) {
  for (const f of fs.readdirSync(artDir).filter((f) => f.endsWith(".json")).sort()) {
    const part = readJson(`${SRC}/art/${f}`);
    for (const [key, value] of Object.entries(part.sprites ?? part)) {
      if (key in artSprites) die(`src/art/${f}: "${key}" is already defined in another art file; one definition per sprite.`);
      artSprites[key] = value;
    }
  }
}
const atlasOpt = { maxSize: 4096, gutter: 16, quality: 90, alphaQuality: 100, effort: 4, ...(art.atlas ?? {}) };

function nearest(key) {
  const [g, n = ""] = key.split("/");
  const all = [...manifest.keys(), ...Object.keys(artSprites)];
  const scored = all
    .map((k) => {
      const kn = k.split("/")[1] ?? "";
      let s = 0;
      if (k.startsWith(`${g}/`)) s += 1;
      if (kn === n) s += 6;
      else if (kn.includes(n) || n.includes(kn)) s += 3;
      for (const part of n.split("-")) if (part && kn.split("-").includes(part)) s += 1;
      return [s, k];
    })
    .filter(([s]) => s > 1)
    .sort((a, b) => b[0] - a[0] || a[1].localeCompare(b[1]));
  return scored.slice(0, 4).map(([, k]) => k);
}

// The resolved recipe for a sprite key: the manifest entry plus src/art.json's options.
function recipe(key, where) {
  const o = artSprites[key] ?? {};
  const baseKey = o.from ?? key;
  const m = manifest.get(baseKey);
  if (!m) {
    const hint = nearest(baseKey);
    die(`${where}: unknown sprite "${baseKey}"${o.from ? ` (the "from" of ${key} in src/art.json)` : ""}.${hint.length ? ` Did you mean ${hint.join(", ")}?` : ""} Sprites are group/name from assets/manifest/<group>.json.`);
  }
  if (o.from && manifest.has(key)) die(`src/art.json: "${key}" has "from" but is also a manifest sprite; give the derived sprite its own name.`);
  return { key, m, o };
}

const KERNELS = new Set(["nearest", "linear", "cubic", "mitchell", "lanczos2", "lanczos3"]);
const hexRgb = (hex) => {
  const h = /^#?([0-9a-f]{6})$/i.exec(hex);
  if (!h) die(`src/art.json: "${hex}" is not a #rrggbb colour.`);
  return [0, 2, 4].map((i) => parseInt(h[1].slice(i, i + 2), 16));
};

// Processed pixels of a sprite: { data (RGBA), w, h, density, slice, outset, kind }.
const processedCache = new Map();
async function processed(key, where) {
  if (processedCache.has(key)) return processedCache.get(key);
  const { m, o } = recipe(key, where);
  const file = P(m.file);
  if (!fs.existsSync(file)) die(`${where}: ${m.file} is missing.`);
  let img = sharp(file).ensureAlpha();
  let w = m.w;
  let h = m.h;
  let slice = { top: 0, right: 0, bottom: 0, left: 0, ...(m.slice ?? {}), ...(o.slice ?? {}) };
  const hasSlice = !!(m.slice || o.slice || o.squeeze);
  let outset = m.outset ? { ...m.outset } : null;
  let density = m.scale ?? 1;
  if (o.crop) {
    const [cx, cy, cw, ch] = o.crop;
    if (cx < 0 || cy < 0 || cx + cw > w || cy + ch > h) die(`src/art.json: crop of ${key} is outside its ${w}x${h} source.`);
    img = img.extract({ left: cx, top: cy, width: cw, height: ch });
    slice = { top: Math.max(0, slice.top - cy), left: Math.max(0, slice.left - cx), right: Math.max(0, slice.right - (w - cx - cw)), bottom: Math.max(0, slice.bottom - (h - cy - ch)) };
    if (o.slice) slice = { top: 0, right: 0, bottom: 0, left: 0, ...o.slice }; // an explicit slice is in cropped pixels
    w = cw;
    h = ch;
  }
  if (o.clear) {
    // Rectangles made transparent, in pixels after the crop: a sliver of a neighbouring pane that a cut left behind.
    const raw = Buffer.from(await img.raw().toBuffer());
    for (const [x0, y0, cw, ch] of o.clear) {
      if (x0 < 0 || y0 < 0 || x0 + cw > w || y0 + ch > h) die(`src/art.json: clear of ${key} is outside its ${w}x${h} pixels.`);
      for (let y = y0; y < y0 + ch; y++) raw.fill(0, (y * w + x0) * 4, (y * w + x0 + cw) * 4);
    }
    img = sharp(raw, { raw: { width: w, height: h, channels: 4 } });
  }
  if (o.flatten || o.wrap) {
    // A seamless tile from art that was never meant to repeat. "flatten" takes out brightness drift wider
    // than about that many pixels (grain and mean colour stay); "wrap" cross-fades the last n columns and
    // rows into the first n, so the tile comes out n smaller each way and its edges meet. The fade keeps
    // the grain's contrast (square-root weights), so no soft band shows where the edges were.
    const n = o.wrap ?? 0;
    if (n * 2 >= Math.min(w, h)) die(`src/art.json: wrap of ${key} is too wide for its ${w}x${h} source.`);
    const raw = await img.raw().toBuffer();
    const src = Float32Array.from(raw);
    const mean = [0, 0, 0, 0];
    for (let i = 0; i < src.length; i++) mean[i & 3] += src[i] / (w * h);
    if (o.flatten) {
      const soft = await sharp(raw, { raw: { width: w, height: h, channels: 4 } }).blur(o.flatten).raw().toBuffer();
      for (let i = 0; i < src.length; i++) src[i] += mean[i & 3] - soft[i];
    }
    const nw = w - n;
    const nh = h - n;
    const rows = new Float32Array(nw * h * 4);
    for (let y = 0; y < h; y++)
      for (let x = 0; x < nw; x++)
        for (let c = 0; c < 4; c++) {
          const a = x < n ? x / n : 1;
          const far = x < n ? src[(y * w + x + nw) * 4 + c] - mean[c] : 0;
          rows[(y * nw + x) * 4 + c] = mean[c] + Math.sqrt(a) * (src[(y * w + x) * 4 + c] - mean[c]) + Math.sqrt(1 - a) * far;
        }
    const canvas = Buffer.alloc(nw * nh * 4);
    for (let y = 0; y < nh; y++)
      for (let x = 0; x < nw; x++)
        for (let c = 0; c < 4; c++) {
          const a = y < n ? y / n : 1;
          const far = y < n ? rows[((y + nh) * nw + x) * 4 + c] - mean[c] : 0;
          canvas[(y * nw + x) * 4 + c] = Math.max(0, Math.min(255, Math.round(mean[c] + Math.sqrt(a) * (rows[(y * nw + x) * 4 + c] - mean[c]) + Math.sqrt(1 - a) * far)));
        }
    img = sharp(canvas, { raw: { width: nw, height: nh, channels: 4 } });
    slice = { top: 0, right: 0, bottom: 0, left: 0 };
    w = nw;
    h = nh;
  }
  if (o.squeeze) {
    // Resample the four border bands to new sizes and leave the centre alone: the gradient
    // of a deep vignette (parchment) fits a thin cap without cutting it off.
    const from = { top: 0, right: 0, bottom: 0, left: 0, ...o.squeeze.from };
    const to = { ...from, ...o.squeeze.to };
    const xsF = [from.left, w - from.left - from.right, from.right];
    const ysF = [from.top, h - from.top - from.bottom, from.bottom];
    const xsT = [to.left, xsF[1], to.right];
    const ysT = [to.top, ysF[1], to.bottom];
    if (xsF[1] <= 0 || ysF[1] <= 0) die(`src/art.json: squeeze of ${key} leaves no centre.`);
    const base = await img.png().toBuffer();
    const nw = xsT[0] + xsT[1] + xsT[2];
    const nh = ysT[0] + ysT[1] + ysT[2];
    const canvas = Buffer.alloc(nw * nh * 4);
    let sy = 0;
    let ty = 0;
    for (let r = 0; r < 3; r++) {
      let sx = 0;
      let tx = 0;
      for (let c = 0; c < 3; c++) {
        if (xsF[c] > 0 && ysF[r] > 0 && xsT[c] > 0 && ysT[r] > 0) {
          const cell = await sharp(base).extract({ left: sx, top: sy, width: xsF[c], height: ysF[r] }).resize(xsT[c], ysT[r], { kernel: "lanczos3", fit: "fill" }).ensureAlpha().raw().toBuffer();
          for (let y = 0; y < ysT[r]; y++) cell.copy(canvas, ((ty + y) * nw + tx) * 4, y * xsT[c] * 4, (y + 1) * xsT[c] * 4);
        }
        sx += xsF[c];
        tx += xsT[c];
      }
      sy += ysF[r];
      ty += ysT[r];
    }
    img = sharp(canvas, { raw: { width: nw, height: nh, channels: 4 } });
    slice = { top: to.top, right: to.right, bottom: to.bottom, left: to.left, ...(o.slice ?? {}) };
    w = nw;
    h = nh;
  }
  if (o.trim) {
    // Keep the outer n pixels of each border band and drop the rest of the band: a pixel-exact
    // smaller nine-slice, for frames whose bands end in a flat fill (tooltip, dialog, bubble).
    const t = { top: 0, right: 0, bottom: 0, left: 0, ...o.trim };
    for (const side of ["top", "right", "bottom", "left"]) if (t[side] > slice[side]) die(`src/art.json: trim.${side} of ${key} is wider than its ${slice[side]} px slice.`);
    const xs = [[0, t.left], [slice.left, w - slice.right], [w - t.right, w]].filter(([a, b]) => b > a);
    const ys = [[0, t.top], [slice.top, h - slice.bottom], [h - t.bottom, h]].filter(([a, b]) => b > a);
    const src = await img.raw().toBuffer();
    const nw = xs.reduce((n, [a, b]) => n + b - a, 0);
    const nh = ys.reduce((n, [a, b]) => n + b - a, 0);
    const canvas = Buffer.alloc(nw * nh * 4);
    let ty = 0;
    for (const [y0, y1] of ys)
      for (let y = y0; y < y1; y++, ty++) {
        let tx = 0;
        for (const [x0, x1] of xs) {
          src.copy(canvas, (ty * nw + tx) * 4, (y * w + x0) * 4, (y * w + x1) * 4);
          tx += x1 - x0;
        }
      }
    img = sharp(canvas, { raw: { width: nw, height: nh, channels: 4 } });
    slice = { top: t.top, right: t.right, bottom: t.bottom, left: t.left };
    w = nw;
    h = nh;
  }
  if (o.resize) {
    const fx = typeof o.resize === "number" ? o.resize : o.resize.w ? o.resize.w / w : o.resize.h / h;
    const fy = typeof o.resize === "number" ? o.resize : o.resize.h ? o.resize.h / h : o.resize.w / w;
    const nw = Math.max(1, Math.round(w * fx));
    const nh = Math.max(1, Math.round(h * fy));
    const kernel = o.kernel ?? "lanczos3";
    if (!KERNELS.has(kernel)) die(`src/art.json: unknown resize kernel "${kernel}" on ${key}.`);
    img = sharp(await img.png().toBuffer()).resize(nw, nh, { kernel, fit: "fill" });
    const rs = (v, f) => Math.round(v * f);
    slice = { top: rs(slice.top, nh / h), bottom: rs(slice.bottom, nh / h), left: rs(slice.left, nw / w), right: rs(slice.right, nw / w) };
    if (outset) outset = { top: outset.top * (nh / h), bottom: outset.bottom * (nh / h), left: outset.left * (nw / w), right: outset.right * (nw / w) };
    density *= nh / h;
    w = nw;
    h = nh;
  }
  if (o.density) density = o.density;
  let { data } = await img.raw().toBuffer({ resolveWithObject: true });
  data = Buffer.from(data);
  if (data.length !== w * h * 4) die(`${key}: expected ${w}x${h} RGBA, got ${data.length} bytes.`);
  // Colour work on straight RGBA, in this order: saturate, darken, tint, opacity.
  if (o.saturate !== undefined || o.darken !== undefined || o.tint || o.opacity !== undefined) {
    const sat = o.saturate ?? 1;
    const mul = o.darken ?? 1;
    const tint = o.tint ? hexRgb(o.tint).map((c) => c / 255) : [1, 1, 1];
    const op = o.opacity ?? 1;
    for (let i = 0; i < data.length; i += 4) {
      let r = data[i];
      let g = data[i + 1];
      let b = data[i + 2];
      if (sat !== 1) {
        const l = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        r = l + (r - l) * sat;
        g = l + (g - l) * sat;
        b = l + (b - l) * sat;
      }
      data[i] = Math.max(0, Math.min(255, Math.round(r * mul * tint[0])));
      data[i + 1] = Math.max(0, Math.min(255, Math.round(g * mul * tint[1])));
      data[i + 2] = Math.max(0, Math.min(255, Math.round(b * mul * tint[2])));
      if (op !== 1) data[i + 3] = Math.round(data[i + 3] * op);
    }
  }
  // 1.12 art (groups vframes, vcontrols, …) is pixel art at 1x: lossless data URIs, no round
  const classic = /^v[a-z]+\//.test(o.from ?? key);
  const out = { key, data, w, h, density, slice, hasSlice, outset, kind: o.kind ?? m.kind ?? "sprite", opts: o, classic, notes: m.notes ?? "" };
  processedCache.set(key, out);
  return out;
}

// Cut a rectangle out of RGBA pixels.
function cut(s, x, y, w, h) {
  const data = Buffer.alloc(w * h * 4);
  for (let r = 0; r < h; r++) s.data.copy(data, r * w * 4, ((y + r) * s.w + x) * 4, ((y + r) * s.w + x + w) * 4);
  return { data, w, h };
}

// A part of a sprite: "" (all), a row t|m|b, a column l|c|r, or a cell such as ml.
const ROWS = "tmb";
const COLS = "lcr";
function partRect(s, part, where) {
  if (!part) return { x: 0, y: 0, w: s.w, h: s.h };
  let row = null;
  let col = null;
  if (part.length === 1) ROWS.includes(part) ? (row = part) : COLS.includes(part) ? (col = part) : null;
  else if (part.length === 2 && ROWS.includes(part[0]) && COLS.includes(part[1])) [row, col] = part;
  if (!row && !col) die(`${where}: "#${part}" is not a part. Use a row (t, m, b), a column (l, c, r) or a cell (tl, mc, br …).`);
  const { top, right, bottom, left } = s.slice;
  if (row && !(top || bottom)) die(`${where}: wrong kind: ${s.key} has no top or bottom slice, so it has no rows. Give it one in src/art.json ("slice").`);
  if (col && !(left || right)) die(`${where}: wrong kind: ${s.key} has no left or right slice, so it has no columns. Give it one in src/art.json ("slice").`);
  const ys = { t: [0, top], m: [top, s.h - top - bottom], b: [s.h - bottom, bottom] };
  const xs = { l: [0, left], c: [left, s.w - left - right], r: [s.w - right, right] };
  const [y, h] = row ? ys[row] : [0, s.h];
  const [x, w] = col ? xs[col] : [0, s.w];
  if (w <= 0 || h <= 0) die(`${where}: part "#${part}" of ${s.key} is empty (slice ${top},${right},${bottom},${left} of ${s.w}x${s.h}).`);
  return { x, y, w, h };
}

// ---------------------------------------------------------------------------------------
// CSS scanning: strings, url(), comments and code
// ---------------------------------------------------------------------------------------
function tokenize(css, file) {
  const out = [];
  let i = 0;
  let code = "";
  const flush = () => {
    if (code) out.push({ t: "code", v: code });
    code = "";
  };
  while (i < css.length) {
    const c = css[i];
    if (c === "/" && css[i + 1] === "*") {
      const e = css.indexOf("*/", i + 2);
      if (e < 0) die(`${file}: unterminated comment.`);
      flush();
      out.push({ t: "comment", v: css.slice(i, e + 2) });
      i = e + 2;
    } else if (c === '"' || c === "'") {
      let j = i + 1;
      while (j < css.length && css[j] !== c) {
        if (css[j] === "\\") j++;
        if (css[j] === "\n") die(`${file}: unterminated string near ${JSON.stringify(css.slice(i, i + 30))}.`);
        j++;
      }
      if (j >= css.length) die(`${file}: unterminated string near ${JSON.stringify(css.slice(i, i + 30))}.`);
      flush();
      out.push({ t: "string", v: css.slice(i, j + 1) });
      i = j + 1;
    } else if ((c === "u" || c === "U") && /^url\(/i.test(css.slice(i, i + 4)) && !/[\w-]/.test(css[i - 1] ?? "")) {
      let j = i + 4;
      while (/\s/.test(css[j] ?? "")) j++;
      let e;
      if (css[j] === '"' || css[j] === "'") {
        const q = css[j];
        e = j + 1;
        while (e < css.length && css[e] !== q) {
          if (css[e] === "\\") e++;
          e++;
        }
        e = css.indexOf(")", e);
      } else e = css.indexOf(")", j);
      if (e < 0) die(`${file}: unterminated url( near ${JSON.stringify(css.slice(i, i + 30))}.`);
      flush();
      out.push({ t: "url", v: css.slice(i, e + 1) });
      i = e + 1;
    } else {
      code += c;
      i++;
    }
  }
  flush();
  return out;
}

// Minify without touching strings or url().
function minify(css, file) {
  const toks = tokenize(css, file).filter((t) => t.t !== "comment" || true);
  let out = "";
  let pendingSpace = false;
  const DROP_AFTER = new Set(["{", "}", ";", ",", ">", "(", ":"]);
  const DROP_BEFORE = new Set(["{", "}", ";", ",", ">", ")"]);
  const emit = (s) => {
    if (!s) return;
    if (pendingSpace) {
      const last = out[out.length - 1];
      const drop = out === "" || DROP_AFTER.has(last) || DROP_BEFORE.has(s[0]) || (s[0] === "!" && /^!\s*important/i.test(s));
      if (!drop) out += " ";
      pendingSpace = false;
    }
    if (s[0] === "}" && out.endsWith(";")) out = out.slice(0, -1);
    out += s;
  };
  for (const tk of toks) {
    if (tk.t === "comment") {
      pendingSpace = true;
      continue;
    }
    if (tk.t !== "code") {
      emit(tk.v);
      continue;
    }
    // split code into runs of non-space; every whitespace run becomes one pending space
    const parts = tk.v.split(/(\s+)/);
    for (const p of parts) {
      if (!p) continue;
      if (/^\s+$/.test(p)) {
        pendingSpace = true;
        continue;
      }
      // inside a run, drop nothing; but handle punctuation glued to it one character at a time
      let buf = "";
      for (const ch of p) {
        if (ch === "}" || ch === "{" || ch === ";" || ch === "," || ch === ">" || ch === ")" || ch === "(" || ch === ":") {
          emit(buf);
          buf = "";
          emit(ch);
        } else buf += ch;
      }
      emit(buf.replace(/(^|[^\w.#-])0\.(\d)/g, "$1.$2").replace(/^(-?)0\.(\d)/, "$1.$2"));
    }
  }
  return out.trim();
}

// ---------------------------------------------------------------------------------------
// Macros
// ---------------------------------------------------------------------------------------
const MACRO = /(?<![0-9.\w])%([a-z0-9]+)\(([^()]*)\)/g;
const SPRITE_MACROS = new Set(["spr", "at", "mid", "fit", "top", "bot", "lft", "rgt", "v3", "h3", "x3", "y3", "img", "9", "9w", "tile", "w", "h", "n"]);
const OTHER_MACROS = new Set(["wall", "wallcolor", "data"]);
const EDGE_OF = { top: "T", bot: "B", lft: "L", rgt: "R" }; // the box edge a cap sits on

const requests = new Map(); // `${key}#${part}` -> Set of roles ("free", "T", "B", "L", "R")
const uris = new Map(); // key -> { name, url, bytes, format }
const inlineData = []; // { label, chars }
let wallUsed = false;

function parseSpriteArgs(name, args, where) {
  const words = args.trim().split(/\s+/).filter(Boolean);
  if (!words.length) die(`${where}: %${name}() needs a sprite: %${name}(group/name …).`);
  const [ref, ...rest] = words;
  const [key, part = ""] = ref.split("#");
  if (!/^[a-z0-9-]+\/[a-z0-9-]+$/i.test(key)) die(`${where}: "${ref}" is not a sprite reference (group/name).`);
  const o = { key, part, k: null, target: null, flags: new Set(), words: [] };
  for (const wd of rest) {
    if (/^-?\d*\.?\d+$/.test(wd)) o.k = Number(wd);
    else if (/^[wh]=\d*\.?\d+$/.test(wd)) o.target = [wd[0], Number(wd.slice(2))];
    else if (/^[a-z-]+$/.test(wd)) (o.flags.add(wd), o.words.push(wd));
    else die(`${where}: can't read "${wd}" in %${name}(${args}).`);
  }
  return o;
}
const scaleOf = (a, s, rect) => (a.target ? a.target[1] / (a.target[0] === "w" ? rect.w : rect.h) : a.k !== null ? a.k : 1 / s.density);

// First pass: note what each macro needs.
async function collect(name, args, where) {
  if (OTHER_MACROS.has(name)) {
    if (name === "wall" || name === "wallcolor") wallUsed = true;
    return;
  }
  if (!SPRITE_MACROS.has(name)) die(`${where}: unknown macro %${name}(). Known: ${[...SPRITE_MACROS, ...OTHER_MACROS].map((m) => `%${m}`).join(" ")}.`);
  const a = parseSpriteArgs(name, args, where);
  const s = await processed(a.key, where);
  const want = (part, role) => {
    partRect(s, part, where);
    const id = `${a.key}#${part}`;
    if (!requests.has(id)) requests.set(id, new Set());
    requests.get(id).add(role);
  };
  const wantUri = (id) => {
    if (!uris.has(id)) uris.set(id, { name: `--u${uris.size.toString(36)}` });
  };
  if (name === "spr" || name === "at" || name === "mid" || name === "fit") want(a.part, "free");
  else if (name === "x3" || name === "y3") {
    if (a.part) die(`${where}: %${name}() takes a whole sprite, not a part.`);
    const [p1, p2, ends] = name === "x3" ? ["l", "r", s.slice.left && s.slice.right] : ["t", "b", s.slice.top && s.slice.bottom];
    if (!ends) die(`${where}: wrong kind: %${name}(${a.key}) needs ${name === "x3" ? "a left and a right" : "a top and a bottom"} slice; ${a.key} is "${s.kind}" with slice ${s.slice.top},${s.slice.right},${s.slice.bottom},${s.slice.left}.`);
    for (const pt of [p1, name === "x3" ? "c" : "m", p2]) (partRect(s, pt, where), wantUri(`${a.key}#${pt}`));
  }
  else if (EDGE_OF[name]) want(a.part, EDGE_OF[name]);
  else if (name === "v3") {
    if (a.part) die(`${where}: %v3() takes a whole sprite, not a part.`);
    if (!s.slice.top || !s.slice.bottom) die(`${where}: wrong kind: %v3(${a.key}) needs a top and a bottom slice; ${a.key} is "${s.kind}" with slice ${s.slice.top},${s.slice.right},${s.slice.bottom},${s.slice.left}.`);
    want("t", "T"), want("b", "B"), want("m", "free");
  } else if (name === "h3") {
    if (a.part) die(`${where}: %h3() takes a whole sprite, not a part.`);
    if (!s.slice.left || !s.slice.right) die(`${where}: wrong kind: %h3(${a.key}) needs a left and a right slice; ${a.key} is "${s.kind}" with slice ${s.slice.top},${s.slice.right},${s.slice.bottom},${s.slice.left}.`);
    want("l", "L"), want("r", "R"), want("c", "free");
  } else if (name === "img" || name === "9" || name === "9w" || name === "tile") {
    if (a.part) die(`${where}: %${name}() takes a whole sprite, not a part.`);
    if ((name === "9" || name === "9w") && !((s.slice.top && s.slice.bottom) || (s.slice.left && s.slice.right)))
      die(`${where}: wrong kind: %${name}(${a.key}) needs slice insets on two opposite sides at least; ${a.key} is "${s.kind}" with slice ${s.slice.top},${s.slice.right},${s.slice.bottom},${s.slice.left}.`);
    if (name === "tile" && s.kind !== "tile") die(`${where}: wrong kind: %tile(${a.key}) needs a seamless tile; ${a.key} is "${s.kind}". If it does tile, say "kind":"tile" for it in src/art.json.`);
    if (name !== "9w" && !uris.has(a.key)) uris.set(a.key, { name: `--u${uris.size.toString(36)}` });
  }
}

// ---------------------------------------------------------------------------------------
// Wallpaper
// ---------------------------------------------------------------------------------------
async function wallpaper() {
  const o = art.wallpaper;
  if (!o) die("src/art.json: no \"wallpaper\".");
  const files = [].concat(o.file);
  const file = files.find((f) => fs.existsSync(P(f)));
  if (!file) die(`src/art.json: none of the wallpaper files exist: ${files.join(", ")}.`);
  if (file !== files[0]) warnings.push(`wallpaper: ${files[0]} is not here, used ${file} instead (it may be upscaled).`);
  const st = fs.statSync(P(file));
  const key = `wall-${sha(TOOL_VERSION, file, String(st.size), String(st.mtimeMs), o)}.rgb`;
  const W = o.width;
  const H = o.height;
  const data = await cached(key, async () => {
    const meta = await sharp(P(file)).metadata();
    // cover crop to the target aspect, with an optional focus point (0..1)
    const ar = W / H;
    let cw = meta.width;
    let ch = Math.round(cw / ar);
    if (ch > meta.height) {
      ch = meta.height;
      cw = Math.round(ch * ar);
    }
    const fx = o.focus?.[0] ?? 0.5;
    const fy = o.focus?.[1] ?? 0.5;
    const left = Math.round((meta.width - cw) * fx);
    const top = Math.round((meta.height - ch) * fy);
    let img = sharp(P(file)).extract({ left, top, width: cw, height: ch }).resize(W, H, { kernel: "lanczos3", fit: "fill" }).removeAlpha();
    if (o.saturate !== undefined && o.saturate !== 1) img = img.modulate({ saturation: o.saturate });
    let { data } = await img.raw().toBuffer({ resolveWithObject: true });
    data = Buffer.from(data);
    // darken, tint and vignette in one pass
    const mul = o.multiply ?? 1;
    const v = o.vignette ?? 0; // corners are darkened by this much
    const inner = o.vignetteInner ?? 0.35; // radius (0..1 of the half diagonal) where it starts
    const tint = o.tint ? hexRgb(o.tint).map((c) => c / 255) : [1, 1, 1];
    const cx = (W - 1) / 2;
    const cy = (H - 1) / 2;
    const rmax = Math.hypot(cx, cy);
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        let t = (Math.hypot(x - cx, y - cy) / rmax - inner) / (1 - inner);
        t = t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
        const f = mul * (1 - v * t);
        const i = (y * W + x) * 3;
        // a fixed 2x2 ordered dither hides banding in the dark gradient
        const d = [0, 2, 3, 1][((y & 1) << 1) | (x & 1)] / 4 - 0.375;
        data[i] = Math.max(0, Math.min(255, Math.round(data[i] * f * tint[0] + d)));
        data[i + 1] = Math.max(0, Math.min(255, Math.round(data[i + 1] * f * tint[1] + d)));
        data[i + 2] = Math.max(0, Math.min(255, Math.round(data[i + 2] * f * tint[2] + d)));
      }
    }
    return data;
  });
  // mean colour for the fallback under the wallpaper
  let r = 0;
  let g = 0;
  let b = 0;
  const step = 3 * 97;
  let n = 0;
  for (let i = 0; i + 2 < data.length; i += step) (r += data[i]), (g += data[i + 1]), (b += data[i + 2]), n++;
  const hex = `#${[r, g, b].map((c) => Math.round(c / n).toString(16).padStart(2, "0")).join("")}`;
  return { w: W, h: H, rgb: data, color: hex, file };
}

// ---------------------------------------------------------------------------------------
// Packing
// ---------------------------------------------------------------------------------------
// T7 puts caps on the atlas's rim: a cap for the box's top edge sits on the atlas's bottom
// edge (nothing below it can show), a bottom cap on the top edge, a left cap on the right
// edge and a right cap on the left edge.
function pack(items, wall) {
  const G = atlasOpt.gutter;
  const MAX = atlasOpt.maxSize;
  const by = (role) => items.filter((i) => i.role === role).sort((a, b) => a.id.localeCompare(b.id));
  const topRow = by("B"); // bottom caps -> atlas top edge
  const botRow = by("T"); // top caps -> atlas bottom edge
  const leftCol = by("R"); // right caps -> atlas left edge
  const rightCol = by("L"); // left caps -> atlas right edge
  const free = items.filter((i) => i.role === "free").sort((a, b) => b.h - a.h || b.w - a.w || a.id.localeCompare(b.id));
  const max = (list, f) => list.reduce((m, i) => Math.max(m, f(i)), 0);
  const sum = (list, f) => list.reduce((m, i) => m + f(i) + G, -G);
  const topH = max(topRow, (i) => i.h);
  const botH = max(botRow, (i) => i.h);
  const leftW = max(leftCol, (i) => i.w);
  const rightW = max(rightCol, (i) => i.w);
  const x0 = leftW ? leftW + G : 0;
  const rpad = rightW ? rightW + G : 0;
  const wallW = wall ? wall.w : 0;
  const want = art.atlas?.width ?? 0;
  let W = Math.max(want, x0 + wallW + rpad, sum(topRow, (i) => i.w), sum(botRow, (i) => i.w), x0 + max(free, (i) => i.w) + rpad, 64);
  W = Math.ceil(W / 4) * 4;
  if (W > MAX) die(`atlas: needs ${W} px of width, the limit is ${MAX}. Shrink the wallpaper or the edge caps in src/art.json.`);
  const y0 = topH ? topH + G : 0;
  let y = y0;
  if (wall) {
    wall.x = x0;
    wall.y = y;
    y += wall.h + G;
  }
  // shelves for the free sprites
  let x = x0;
  let rowH = 0;
  const innerRight = W - rpad;
  for (const it of free) {
    const e = it.extrude ?? 0;
    const w = it.w + 2 * e;
    const h = it.h + 2 * e;
    if (x + w > innerRight && x > x0) {
      x = x0;
      y += rowH + G;
      rowH = 0;
    }
    it.x = x + e;
    it.y = y + e;
    x += w + G;
    rowH = Math.max(rowH, h);
  }
  y += rowH ? rowH + G : 0;
  const colH = Math.max(sum(leftCol, (i) => i.h), sum(rightCol, (i) => i.h), 0);
  let H = Math.max(y, y0 + (colH > 0 ? colH + G : 0)) + botH;
  H = Math.ceil(H / 4) * 4;
  if (H > MAX) die(`atlas: needs ${H} px of height, the limit is ${MAX}. Use fewer or smaller atlas sprites, or a smaller wallpaper.`);
  let cx = 0;
  for (const it of topRow) (it.x = cx), (it.y = 0), (cx += it.w + G);
  cx = 0;
  for (const it of botRow) (it.x = cx), (it.y = H - it.h), (cx += it.w + G);
  let cy = y0;
  for (const it of leftCol) (it.x = 0), (it.y = cy), (cy += it.h + G);
  cy = y0;
  for (const it of rightCol) (it.x = W - it.w), (it.y = cy), (cy += it.h + G);
  for (const it of items) {
    if (it.w >= W || it.h >= H) die(`atlas: ${it.id} (${it.w}x${it.h}) is as large as the atlas (${W}x${H}); T3 and T7 need it smaller.`);
  }
  // overlap check (cheap insurance for the corner cases of the rim)
  const all = [...items, ...(wall ? [{ id: "wallpaper", x: wall.x, y: wall.y, w: wall.w, h: wall.h }] : [])];
  for (let i = 0; i < all.length; i++)
    for (let j = i + 1; j < all.length; j++) {
      const a = all[i];
      const b = all[j];
      if (a.x < b.x + b.w + G && b.x < a.x + a.w + G && a.y < b.y + b.h + G && b.y < a.y + a.h + G) {
        if (a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h) die(`atlas: ${a.id} and ${b.id} overlap; this is a packer bug.`);
        die(`atlas: ${a.id} and ${b.id} are closer than the ${G} px gutter; this is a packer bug.`);
      }
    }
  return { W, H };
}

// ---------------------------------------------------------------------------------------
// Data URIs
// ---------------------------------------------------------------------------------------
const MIME = { webp: "image/webp", avif: "image/avif", png: "image/png" };
async function encode(s, enc) {
  const fmt = enc.format ?? "webp";
  if (!MIME[fmt]) die(`src/art.json: ${s.key}: unknown uri format "${fmt}" (webp, avif, png).`);
  const key = `uri-${sha(TOOL_VERSION, s.data, String(s.w), enc)}.${fmt}`;
  return cached(key, async () => {
    const img = sharp(s.data, { raw: { width: s.w, height: s.h, channels: 4 } });
    if (fmt === "webp")
      return enc.lossless ?? enc.quality === undefined
        ? img.webp({ lossless: true, effort: 6, ...(enc.nearLossless ? { nearLossless: true, quality: enc.nearLossless } : {}) }).toBuffer()
        : img.webp({ quality: enc.quality, alphaQuality: enc.alphaQuality ?? 100, effort: 6, smartSubsample: true }).toBuffer();
    if (fmt === "avif") return img.avif({ quality: enc.quality ?? 60, lossless: !!enc.lossless, effort: 9, chromaSubsampling: enc.chroma ?? "4:4:4" }).toBuffer();
    return img.png({ compressionLevel: 9, effort: 10, ...(enc.colours ? { palette: true, colours: enc.colours, dither: enc.dither ?? 0 } : {}) }).toBuffer();
  });
}

// ---------------------------------------------------------------------------------------
// --try: compare encodings of one sprite
// ---------------------------------------------------------------------------------------
async function tryEncodings(key) {
  const s = await processed(key, "--try");
  const cands = [
    { format: "webp", lossless: true },
    { format: "webp", nearLossless: 60 },
    ...[90, 80, 65, 50, 35].map((q) => ({ format: "webp", quality: q })),
    ...[80, 65, 50, 35].map((q) => ({ format: "avif", quality: q })),
    { format: "png" },
    { format: "png", colours: 64 },
    { format: "png", colours: 24 },
  ];
  const rows = [];
  const Z = Math.max(1, Math.min(6, Math.floor(420 / Math.max(s.w, s.h))));
  const cellW = s.w * Z;
  const cellH = s.h * Z;
  const tiles = [];
  for (const enc of cands) {
    const buf = await encode(s, enc);
    const dec = await sharp(buf).ensureAlpha().raw().toBuffer();
    let err = 0;
    let worst = 0;
    for (let i = 0; i < dec.length; i += 4) {
      const a0 = s.data[i + 3] / 255;
      const a1 = dec[i + 3] / 255;
      for (let c = 0; c < 3; c++) {
        const d = Math.abs(s.data[i + c] * a0 - dec[i + c] * a1);
        err += d;
        worst = Math.max(worst, d);
      }
      worst = Math.max(worst, Math.abs(s.data[i + 3] - dec[i + 3]));
    }
    const label = `${enc.format}${enc.lossless ? " lossless" : ""}${enc.nearLossless ? ` near${enc.nearLossless}` : ""}${enc.quality ? ` q${enc.quality}` : ""}${enc.colours ? ` ${enc.colours}c` : ""}`;
    rows.push({ label, bytes: buf.length, chars: Math.ceil(buf.length / 3) * 4, mean: err / (dec.length * 0.75), worst });
    const up = await sharp(dec, { raw: { width: s.w, height: s.h, channels: 4 } }).resize(cellW, cellH, { kernel: "nearest" }).png().toBuffer();
    tiles.push({ label: `${label}  ${Math.ceil(buf.length / 3) * 4} ch`, up });
  }
  console.log(`${key}: ${s.w}x${s.h} px after src/art.json, density ${num(s.density)}`);
  for (const r of rows) console.log(`  ${r.label.padEnd(16)} ${String(r.bytes).padStart(6)} bytes ${String(r.chars).padStart(6)} chars   mean error ${r.mean.toFixed(2)}  worst ${Math.round(r.worst)}`);
  // sheet: every candidate on a dark and a mid-grey ground, enlarged with nearest neighbour
  const pad = 12;
  const lab = 18;
  const cols = Math.max(1, Math.min(tiles.length, Math.floor(2400 / (2 * cellW + 3 * pad))));
  const cw = 2 * cellW + 3 * pad;
  const chh = cellH + lab + 2 * pad;
  const sheetW = cols * cw;
  const sheetH = Math.ceil(tiles.length / cols) * chh;
  const comp = [];
  let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${sheetW}" height="${sheetH}"><rect width="100%" height="100%" fill="#15151a"/>`;
  tiles.forEach((t, i) => {
    const x = (i % cols) * cw;
    const y = Math.floor(i / cols) * chh;
    svg += `<rect x="${x + pad + cellW + pad}" y="${y + lab + pad}" width="${cellW}" height="${cellH}" fill="#8a8478"/><text x="${x + pad}" y="${y + 14}" font-family="DejaVu Sans, sans-serif" font-size="12" fill="#ffd100">${t.label}</text>`;
    comp.push({ input: t.up, left: x + pad, top: y + lab + pad }, { input: t.up, left: x + pad + cellW + pad, top: y + lab + pad });
  });
  svg += "</svg>";
  const out = P(OUT, `try-${key.replace("/", "-")}.png`);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  await sharp(Buffer.from(svg)).composite(comp).png().toFile(out);
  console.log(`  sheet (x${Z}, dark and grey ground): ${out}`);
}

// ---------------------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------------------
async function main() {
  const tryAt = argv.indexOf("--try");
  if (tryAt >= 0) {
    if (!argv[tryAt + 1]) die("--try needs a sprite: node tools/build.mjs --try group/name");
    await tryEncodings(argv[tryAt + 1]);
    return;
  }

  const themeMeta = readJson(`${SRC}/theme.json`);
  const colors = readJson(`${SRC}/colors.json`);
  const budget = readJson(`${SRC}/budget.json`);
  const cssDir = P(SRC, "css");
  // --parts 00-base,20-sidebar builds only those files (to look at one part without the others)
  const only = opt("parts", "");
  const wanted = only ? only.split(",").map((x) => x.trim()).filter(Boolean) : null;
  const files = fs.readdirSync(cssDir).filter((f) => /^\d\d-.*\.css$/.test(f)).filter((f) => !wanted || wanted.some((w) => f.startsWith(w))).sort();
  if (!files.length) die("src/css has no NN-name.css files.");

  // pass 1: find the macros (never inside strings, url() or comments)
  const sources = [];
  for (const f of files) {
    const raw = fs.readFileSync(path.join(cssDir, f), "utf8");
    const toks = tokenize(raw, f).filter((t) => t.t !== "comment");
    let line = 1;
    for (const tk of toks) {
      if (tk.t === "code") {
        for (const m of tk.v.matchAll(MACRO)) {
          const where = `src/css/${f}: %${m[1]}(${m[2]})`;
          try {
            await collect(m[1], m[2], where);
          } catch (e) {
            if (e instanceof BuildError) fail(e.message);
            else throw e;
          }
        }
        const stray = tk.v.replace(MACRO, "").match(/%[a-z][a-z0-9]*\s*\(/i);
        if (stray) fail(`src/css/${f}: "${stray[0]}" looks like a macro but can't be read (nested brackets, or a digit before the %?).`);
      }
      line += (tk.v.match(/\n/g) ?? []).length;
    }
    sources.push({ file: f, toks });
  }
  if (errors.length) return;

  // atlas items
  const items = [];
  const placeOf = new Map(); // `${key}#${part}@${role}` -> item
  for (const [id, roles] of [...requests].sort((a, b) => a[0].localeCompare(b[0]))) {
    const [key, part] = id.split("#");
    const s = await processed(key, "atlas");
    const r = partRect(s, part, "atlas");
    const edges = [...roles].filter((x) => x !== "free").sort();
    const mk = (role) => {
      const it = { id: `${key}${part ? `#${part}` : ""}${role === "free" ? "" : `@${role}`}`, key, part, role, ...cut(s, r.x, r.y, r.w, r.h), density: s.density, extrude: role === "free" ? (s.opts.extrude ?? 0) : 0 };
      items.push(it);
      return it;
    };
    if (!edges.length) placeOf.set(`${id}@free`, mk("free"));
    else {
      for (const e of edges) placeOf.set(`${id}@${e}`, mk(e));
      if (roles.has("free")) placeOf.set(`${id}@free`, placeOf.get(`${id}@${edges[0]}`));
    }
  }
  const wall = wallUsed ? await wallpaper() : null;
  if (!wall && !items.length) warnings.push("nothing uses the atlas: no %wall() and no atlas sprite.");
  const { W, H } = pack(items, wall);

  // compose the atlas
  const canvas = Buffer.alloc(W * H * 4);
  if (wall) {
    for (let y = 0; y < wall.h; y++) {
      let o = ((wall.y + y) * W + wall.x) * 4;
      let i = y * wall.w * 3;
      for (let x = 0; x < wall.w; x++) {
        canvas[o++] = wall.rgb[i++];
        canvas[o++] = wall.rgb[i++];
        canvas[o++] = wall.rgb[i++];
        canvas[o++] = 255;
      }
    }
  }
  for (const it of items) {
    for (let y = 0; y < it.h; y++) it.data.copy(canvas, ((it.y + y) * W + it.x) * 4, y * it.w * 4, (y + 1) * it.w * 4);
    const e = it.extrude;
    if (e) {
      // repeat the edge pixels outwards so a stretched opaque sprite keeps solid edges
      for (let y = -e; y < it.h + e; y++) {
        const sy = Math.max(0, Math.min(it.h - 1, y));
        for (let x = -e; x < it.w + e; x++) {
          if (y >= 0 && y < it.h && x >= 0 && x < it.w) continue;
          const sx = Math.max(0, Math.min(it.w - 1, x));
          const ty = it.y + y;
          const tx = it.x + x;
          if (ty < 0 || ty >= H || tx < 0 || tx >= W) continue;
          it.data.copy(canvas, (ty * W + tx) * 4, (sy * it.w + sx) * 4, (sy * it.w + sx) * 4 + 4);
        }
      }
    }
  }
  const canvasHash = sha(TOOL_VERSION, canvas, String(W));
  const encOpt = { quality: atlasOpt.quality, alphaQuality: atlasOpt.alphaQuality, effort: atlasOpt.effort };
  const atlasBuf = await cached(`atlas-${sha(canvasHash, encOpt)}.webp`, () =>
    sharp(canvas, { raw: { width: W, height: H, channels: 4 }, limitInputPixels: false }).webp({ ...encOpt, smartSubsample: true }).toBuffer(),
  );
  if (atlasBuf.length > 16 * 1024 * 1024) fail(`atlas: ${(atlasBuf.length / 1048576).toFixed(1)} MB is over T3's 16 MB limit for the image file.`);
  if (atlasBuf.length > (atlasOpt.targetBytes ?? 4 * 1024 * 1024)) warnings.push(`atlas: ${(atlasBuf.length / 1048576).toFixed(2)} MB is over the ${((atlasOpt.targetBytes ?? 4194304) / 1048576).toFixed(0)} MB target.`);

  // data URIs
  for (const [id, u] of uris) {
    const [key, part] = id.split("#");
    let s = await processed(key, "data URI");
    if (part) {
      const r = partRect(s, part, "data URI");
      s = { ...s, ...cut(s, r.x, r.y, r.w, r.h), key: id };
    }
    let enc = s.opts.uri ?? { format: "webp", lossless: true };
    let buf;
    if (s.classic) {
      const msg = `${key}: 1.12 pixel art as a lossy data URI smears; leave "uri" out and the build picks the smaller lossless encoding.`;
      if (s.opts.uri && !s.opts.uri.lossless && s.opts.uri.format !== "png" && !warnings.includes(msg)) warnings.push(msg);
      if (!s.opts.uri) {
        const w = await encode(s, { format: "webp", lossless: true });
        const pn = await encode(s, { format: "png" });
        [buf, enc] = pn.length < w.length ? [pn, { format: "png" }] : [w, { format: "webp", lossless: true }];
      }
    }
    buf ??= await encode(s, enc);
    u.url = `url(data:${MIME[enc.format ?? "webp"]};base64,${buf.toString("base64")})`;
    u.bytes = buf.length;
    u.enc = enc;
    u.size = `${s.w}x${s.h}`;
  }

  // pass 2: expand
  const A = "var(--A)"; // the atlas image alone: the wallpaper's longhands
  const R = "var(--R)"; // the atlas image with no-repeat: every atlas layer starts with it, so none spells no-repeat out
  const place = (a, role, where) => {
    const it = placeOf.get(`${a.key}#${a.part}@${role}`);
    if (!it) die(`${where}: no atlas place for ${a.key}#${a.part}@${role}; this is a build bug.`);
    return it;
  };
  const layer = {
    at: (p, k) => `${R} ${px(-p.x * k)} ${px(-p.y * k)}/${px(W * k)} auto`,
    fit: (p) => `${R} ${pcPos(p.x / (W - p.w), W / p.w)} ${pcPos(p.y / (H - p.h), H / p.h)}/${pc(W / p.w)} ${pc(H / p.h)}`,
    top: (p, k) => `${R} ${pcPos(p.x / (W - p.w), W / p.w)} ${px(-(H - p.h) * k)}/${pc(W / p.w)} ${px(H * k)}`,
    bot: (p, k) => `${R} ${pcPos(p.x / (W - p.w), W / p.w)} calc(100% + ${px((H - p.h) * k)})/${pc(W / p.w)} ${px(H * k)}`,
    lft: (p, k) => `${R} ${px(-(W - p.w) * k)} ${pcPos(p.y / (H - p.h), H / p.h)}/${px(W * k)} ${pc(H / p.h)}`,
    rgt: (p, k) => `${R} calc(100% + ${px((W - p.w) * k)}) ${pcPos(p.y / (H - p.h), H / p.h)}/${px(W * k)} ${pc(H / p.h)}`,
  };
  const four = (v, f) => {
    const s = v.map(f);
    if (s[1] === s[3]) {
      if (s[0] === s[2]) return s[0] === s[1] ? s[0] : `${s[0]} ${s[1]}`;
      return `${s[0]} ${s[1]} ${s[2]}`;
    }
    return s.join(" ");
  };
  async function expand(name, args, where) {
    if (name === "wall") {
      if (args.trim()) die(`${where}: %wall() takes no arguments.`);
      const r = (n) => trim(n, 6);
      return [
        `--bw:max(calc(100vw*${r(W / wall.w)}),calc(100vh*${r(W / wall.h)}))`,
        `background-image:${A}!important`,
        "background-repeat:no-repeat!important",
        "background-attachment:fixed!important",
        "background-size:var(--bw) auto!important",
        `background-position:calc((100vw - var(--bw)*${r(wall.w / W)})/2 - var(--bw)*${r(wall.x / W)}) calc((100vh - var(--bw)*${r(wall.h / W)})/2 - var(--bw)*${r(wall.y / W)})!important`,
      ].join(";");
    }
    if (name === "wallcolor") return wall.color;
    if (name === "data") {
      const rel = args.trim();
      const file = P(rel);
      if (!rel || !fs.existsSync(file)) die(`${where}: no file at ${rel}.`);
      const ext = path.extname(rel).slice(1).toLowerCase();
      const mime = { woff2: "font/woff2", woff: "font/woff", svg: "image/svg+xml", png: "image/png", webp: "image/webp", avif: "image/avif" }[ext];
      if (!mime) die(`${where}: don't know the type of .${ext}.`);
      const b64 = fs.readFileSync(file).toString("base64");
      const url = `url(data:${mime};base64,${b64})`;
      inlineData.push({ label: rel, chars: url.length, bytes: fs.statSync(file).size });
      return url;
    }
    const a = parseSpriteArgs(name, args, where);
    const s = await processed(a.key, where);
    const rect = partRect(s, a.part, where);
    const k = scaleOf(a, s, rect);
    switch (name) {
      case "w":
        return num(rect.w * k);
      case "h":
        return num(rect.h * k);
      case "n": {
        const keyName = a.words[0];
        const table = { w: rect.w, h: rect.h, t: s.slice.top, r: s.slice.right, b: s.slice.bottom, l: s.slice.left, ot: s.outset?.top, or: s.outset?.right, ob: s.outset?.bottom, ol: s.outset?.left };
        if (!(keyName in table)) die(`${where}: %n(sprite key [k]) takes one of ${Object.keys(table).join(", ")}.`);
        if (table[keyName] === undefined) die(`${where}: ${a.key} has no outset in its manifest.`);
        return num(table[keyName] * k);
      }
      case "at":
        return layer.at(place(a, "free", where), k);
      case "spr": {
        const p = place(a, "free", where);
        return `width:${px(p.w * k)};height:${px(p.h * k)};background:${layer.at(p, k)}`;
      }
      case "mid": {
        // centred at its own size; only for boxes no larger than the sprite (plus the gutter)
        const p = place(a, "free", where);
        return `${R} calc(50% + ${px((W / 2 - p.x - p.w / 2) * k)}) calc(50% + ${px((H / 2 - p.y - p.h / 2) * k)})/${px(W * k)} auto`;
      }
      case "fit":
        return layer.fit(place(a, "free", where));
      case "x3":
      case "y3": {
        const u = (pt) => `var(${uris.get(`${a.key}#${pt}`).name})`;
        const r = (pt) => partRect(s, pt, where);
        const [l, c, rr] = name === "x3" ? [r("l"), r("c"), r("r")] : [r("t"), r("m"), r("b")];
        // x3: "top" or "bottom" pins the strip to that edge (default: centred); y3: "left" or "right"
        const ax = a.flags.has("top") ? "0" : a.flags.has("bottom") ? "100%" : a.flags.has("left") ? "0" : a.flags.has("right") ? "100%" : "50%";
        for (const fl of a.flags) if (!["top", "bottom", "left", "right"].includes(fl)) die(`${where}: %${name}() doesn't know "${fl}" (top, bottom, left, right).`);
        if (name === "x3")
          return `${u("l")} 0 ${ax}/${px(l.w * k)} ${px(l.h * k)} no-repeat border-box,${u("r")} 100% ${ax}/${px(rr.w * k)} ${px(rr.h * k)} no-repeat border-box,${u("c")} 0 ${ax}/${px(c.w * k)} ${px(c.h * k)} repeat-x padding-box`;
        return `${u("t")} ${ax} 0/${px(l.w * k)} ${px(l.h * k)} no-repeat border-box,${u("b")} ${ax} 100%/${px(rr.w * k)} ${px(rr.h * k)} no-repeat border-box,${u("m")} ${ax} 0/${px(c.w * k)} ${px(c.h * k)} repeat-y padding-box`;
      }
      case "top":
      case "bot":
      case "lft":
      case "rgt":
        return layer[name](place(a, EDGE_OF[name], where), k);
      case "v3": {
        const kk = a.target ? a.target[1] / (a.target[0] === "w" ? s.w : s.h) : k;
        if (a.target?.[0] === "h") die(`${where}: %v3() stretches to the box's width and height; give a scale or w=, not h=.`);
        return [`${layer.top(place({ ...a, part: "t" }, "T", where), kk)} border-box`, `${layer.bot(place({ ...a, part: "b" }, "B", where), kk)} border-box`, `${layer.fit(place({ ...a, part: "m" }, "free", where))} padding-box`].join(",");
      }
      case "h3": {
        const kk = a.target ? a.target[1] / (a.target[0] === "w" ? s.w : s.h) : k;
        if (a.target?.[0] === "w") die(`${where}: %h3() stretches to the box's width and height; give a scale or h=, not w=.`);
        return [`${layer.lft(place({ ...a, part: "l" }, "L", where), kk)} border-box`, `${layer.rgt(place({ ...a, part: "r" }, "R", where), kk)} border-box`, `${layer.fit(place({ ...a, part: "c" }, "free", where))} padding-box`].join(",");
      }
      case "img":
        return `var(${uris.get(a.key).name})`;
      case "tile":
        return `var(${uris.get(a.key).name}) 0 0/${px(s.w * k)} ${px(s.h * k)}`;
      case "9w":
        return four([s.slice.top, s.slice.right, s.slice.bottom, s.slice.left], (v) => px(v * k));
      case "9": {
        const sl = [s.slice.top, s.slice.right, s.slice.bottom, s.slice.left];
        // 1.12 art: never round (uneven pixels); the manifest's notes say whether an edge is flat enough to stretch
        const classicMode = /flat enough to stretch|stretch or repeat both work|middle is flat/i.test(s.notes) && !/textured/i.test(s.notes) ? "stretch" : "repeat";
        const mode = ["round", "stretch", "repeat", "space"].find((m) => a.flags.has(m)) ?? (s.classic ? classicMode : "round");
        if (s.classic && mode === "round") warnings.push(`${where}: round on 1.12 art draws uneven pixels; use repeat or stretch.`);
        let outset = "0";
        if (a.flags.has("out")) {
          if (!s.outset) die(`${where}: ${a.key} has no outset in its manifest.`);
          outset = four([s.outset.top, s.outset.right, s.outset.bottom, s.outset.left], (v) => px(v * k));
        }
        for (const fl of a.flags) if (!["round", "stretch", "repeat", "space", "fill", "out"].includes(fl)) die(`${where}: %9() doesn't know "${fl}" (fill, out, round, stretch, repeat, space).`);
        return `var(${uris.get(a.key).name}) ${four(sl, (v) => String(v))}${a.flags.has("fill") ? " fill" : ""}/${four(sl, (v) => px(v * k))}/${outset}${mode === "stretch" ? "" : ` ${mode}`}`;
      }
    }
    die(`${where}: unknown macro %${name}().`);
  }

  const perFile = [];
  const chunks = [];
  for (const src of sources) {
    let text = "";
    const before = inlineData.length;
    for (const tk of src.toks) {
      if (tk.t !== "code") {
        text += tk.v;
        continue;
      }
      let out = "";
      let last = 0;
      for (const m of tk.v.matchAll(MACRO)) {
        out += tk.v.slice(last, m.index);
        try {
          out += await expand(m[1], m[2], `src/css/${src.file}: %${m[1]}(${m[2]})`);
        } catch (e) {
          if (e instanceof BuildError) fail(e.message);
          else throw e;
        }
        last = m.index + m[0].length;
      }
      text += out + tk.v.slice(last);
    }
    const min = minify(text, src.file);
    const inline = inlineData.slice(before).reduce((n, d) => n + d.chars, 0);
    perFile.push({ file: src.file, chars: min.length - inline, inline });
    chunks.push(min);
  }
  if (errors.length) return;

  const prelude = `:root{--A:var(--theme-background-image,none);--R:var(--A) no-repeat${[...uris.values()].map((u) => `;${u.name}:${u.url}`).join("")}}`;
  const css = prelude + chunks.join("");

  // checks on the final text
  for (const tk of tokenize(css, "built css")) {
    if (tk.t === "code") {
      if (tk.v.includes("\\")) fail(`built css: a backslash outside a quoted string near ${JSON.stringify(tk.v.slice(Math.max(0, tk.v.indexOf("\\") - 40), tk.v.indexOf("\\") + 20))}. T3 drops that declaration.`);
      if (/@import/i.test(tk.v)) fail("built css: @import is removed by T3.");
      if (/image-set\(/i.test(tk.v)) fail("built css: image-set( is dropped by T3.");
    } else if (tk.t === "url") {
      const body = tk.v.slice(4, -1).trim().replace(/^["']|["']$/g, "");
      if (!/^data:/i.test(body) && !body.startsWith("#")) fail(`built css: ${tk.v.slice(0, 60)} is not a data: or #id url; T3 drops that declaration.`);
      if (!/^\s*url\(\s*["']/i.test(tk.v) && tk.v.includes("\\")) fail(`built css: a backslash in an unquoted url(): ${tk.v.slice(0, 60)}`);
    }
  }
  if (css.length > LIMIT) fail(`built css: ${css.length.toLocaleString("en")} characters, the limit is ${LIMIT.toLocaleString("en")}. See theme/report.txt for where they went.`);

  // budgets
  const dataRows = [
    { label: "atlas aliases --A, --R and :root wrapper", chars: prelude.length - [...uris.values()].reduce((n, u) => n + u.name.length + u.url.length + 2, 0) },
    ...[...uris].map(([key, u]) => ({ label: `${u.name} ${key} (${u.size}, ${u.enc.format ?? "webp"}${u.enc.format === "png" ? "" : u.enc.lossless ?? u.enc.quality === undefined ? " lossless" : ` q${u.enc.quality}`})`, chars: u.name.length + u.url.length + 2 })),
    ...inlineData.map((d) => ({ label: `inline ${d.label}`, chars: d.chars })),
  ];
  const dataTotal = dataRows.reduce((n, r) => n + r.chars, 0);
  const lines = [];
  const row = (label, chars, cap) => {
    const over = cap !== undefined && chars > cap;
    lines.push(`${label.padEnd(58)} ${String(chars).padStart(7)}${cap === undefined ? "" : `  of ${String(cap).padStart(6)}${over ? `  OVER by ${chars - cap}` : `  (${cap - chars} left)`}`}`);
    if (over) warnings.push(`budget: ${label.trim()} uses ${chars} characters, ${chars - cap} over its ${cap}.`);
  };
  lines.push("Azeroth theme build report", `built from src/ by tools/build.mjs`, "", "CSS characters after minifying (data URIs counted apart)", "-".repeat(90));
  let known = 0;
  for (const f of perFile) {
    const id = f.file.replace(/\.css$/, "");
    const cap = budget[id];
    if (cap === undefined) warnings.push(`budget: src/budget.json has no entry for ${id}.`);
    else known += cap;
    row(`  ${f.file}`, f.chars, cap);
  }
  lines.push("", "Data URIs", "-".repeat(90));
  for (const r of dataRows) row(`  ${r.label}`.slice(0, 58), r.chars);
  row("  data URIs in total", dataTotal, budget.data);
  lines.push("", "Total", "-".repeat(90));
  row("  css", css.length, LIMIT);
  const planned = known + (budget.data ?? 0) + (budget.spare ?? 0);
  lines.push(`  budgets add up to ${planned} (files ${known}, data ${budget.data ?? 0}, spare ${budget.spare ?? 0})${planned === LIMIT ? "" : `  NOTE: not ${LIMIT}`}`);
  const overs = perFile.reduce((n, f) => n + Math.max(0, f.chars - (budget[f.file.replace(/\.css$/, "")] ?? 0)), 0) + Math.max(0, dataTotal - (budget.data ?? 0));
  lines.push(`  overruns taken from the spare: ${overs} of ${budget.spare ?? 0}`);
  if (overs > (budget.spare ?? 0)) warnings.push(`budget: overruns (${overs}) are larger than the spare (${budget.spare ?? 0}).`);
  const decoded = W * H * 4;
  lines.push(
    "",
    "Atlas",
    "-".repeat(90),
    `  ${OUT}/${THEME_ID}.webp   ${W}x${H} px, ${(atlasBuf.length / 1024).toFixed(0)} KB (${(atlasBuf.length / 1048576).toFixed(2)} MB), quality ${atlasOpt.quality}`,
    `  decoded in memory: ${(decoded / 1048576).toFixed(1)} MB (RGBA)`,
    `  sprites: ${items.length} (${items.filter((i) => i.role !== "free").length} on the rim for T7), gutter ${atlasOpt.gutter} px`,
    wall ? `  wallpaper: ${wall.w}x${wall.h} at ${wall.x},${wall.y} from ${wall.file}, mean colour ${wall.color}` : "  wallpaper: none",
  );
  if (warnings.length) lines.push("", "Warnings", "-".repeat(90), ...warnings.map((w) => `  ${w}`));
  if (errors.length) {
    // the theme is not written, but the report is: it shows where the characters went
    fs.mkdirSync(P(OUT), { recursive: true });
    fs.writeFileSync(P(OUT, "report.txt"), `${[...lines, "", "Errors: the theme was NOT written", "-".repeat(90), ...errors.map((e) => `  ${e}`)].join("\n")}\n`);
    return;
  }

  // outputs
  fs.mkdirSync(P(OUT), { recursive: true });
  const themeJson = { version: 1, ...themeMeta, colors, css };
  fs.writeFileSync(P(OUT, `${THEME_ID}.json`), `${JSON.stringify(themeJson, null, 1)}\n`);
  fs.writeFileSync(P(OUT, `${THEME_ID}.webp`), atlasBuf);
  const map = {
    atlas: { width: W, height: H, bytes: atlasBuf.length, gutter: atlasOpt.gutter },
    wallpaper: wall ? { x: wall.x, y: wall.y, w: wall.w, h: wall.h, color: wall.color } : null,
    sprites: Object.fromEntries(items.sort((a, b) => a.id.localeCompare(b.id)).map((i) => [i.id, { x: i.x, y: i.y, w: i.w, h: i.h, edge: i.role === "free" ? null : { T: "bottom", B: "top", L: "right", R: "left" }[i.role], density: Number(num(i.density)) }])),
    dataUris: Object.fromEntries([...uris].map(([k, u]) => [k, { var: u.name, bytes: u.bytes, chars: u.url.length }])),
  };
  fs.writeFileSync(P(OUT, "atlas-map.json"), `${JSON.stringify(map, null, 1)}\n`);
  fs.writeFileSync(P(OUT, "report.txt"), `${lines.join("\n")}\n`);

  // labelled debug view
  const dbgKey = `debug-${sha(canvasHash, map.sprites)}.jpg`;
  const dbg = await cached(dbgKey, async () => {
    const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const colour = { free: "#35e0ff", T: "#ffd100", B: "#ff8a3d", L: "#7dff6a", R: "#ff6ad5" };
    let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">`;
    if (wall) svg += `<rect x="${wall.x + 2}" y="${wall.y + 2}" width="${wall.w - 4}" height="${wall.h - 4}" fill="none" stroke="#ffffff" stroke-width="4"/><text x="${wall.x + 20}" y="${wall.y + 50}" font-family="DejaVu Sans, sans-serif" font-size="36" fill="#fff" stroke="#000" stroke-width="1">wallpaper ${wall.w}x${wall.h} at ${wall.x},${wall.y}</text>`;
    for (const it of items) {
      const c = colour[it.role];
      const fs_ = Math.max(11, Math.min(22, Math.floor(it.w / 9)));
      const inside = it.h > 2 * fs_ + 8;
      const ty = inside ? it.y + fs_ + 3 : it.y > fs_ + 4 ? it.y - 4 : it.y + it.h + fs_;
      svg += `<rect x="${it.x + 0.5}" y="${it.y + 0.5}" width="${it.w - 1}" height="${it.h - 1}" fill="none" stroke="${c}" stroke-width="1"/>`;
      svg += `<text x="${it.x + 3}" y="${ty}" font-family="DejaVu Sans, sans-serif" font-size="${fs_}" fill="${c}" stroke="#000" stroke-width="3" paint-order="stroke">${esc(it.id)}</text>`;
      if (inside) svg += `<text x="${it.x + 3}" y="${ty + fs_ + 2}" font-family="DejaVu Sans, sans-serif" font-size="${fs_}" fill="${c}" stroke="#000" stroke-width="3" paint-order="stroke">${it.w}x${it.h} @${it.x},${it.y}</text>`;
    }
    svg += "</svg>";
    const scale = Math.min(1, 3000 / Math.max(W, H));
    return sharp(canvas, { raw: { width: W, height: H, channels: 4 }, limitInputPixels: false })
      .flatten({ background: "#3b2350" })
      .composite([{ input: Buffer.from(svg), left: 0, top: 0, limitInputPixels: false }])
      .jpeg({ quality: 82 })
      .toBuffer()
      .then((b) => (scale < 1 ? sharp(b).resize(Math.round(W * scale)).jpeg({ quality: 82 }).toBuffer() : b));
  });
  fs.writeFileSync(P(OUT, "atlas-debug.jpg"), dbg);

  if (!QUIET) {
    console.log(lines.join("\n"));
    console.log(`\nBuilt ${OUT}/${THEME_ID}.json and ${OUT}/${THEME_ID}.webp in ${((Date.now() - t0) / 1000).toFixed(1)} s.`);
  }
}

try {
  await main();
} catch (e) {
  if (e instanceof BuildError) fail(e.message);
  else throw e;
}
for (const w of warnings) console.error(`warning: ${w}`);
if (errors.length) {
  for (const e of errors) console.error(`error: ${e}`);
  console.error(`\nBuild failed with ${errors.length} error${errors.length === 1 ? "" : "s"}; the theme was not written.`);
  process.exit(1);
}
