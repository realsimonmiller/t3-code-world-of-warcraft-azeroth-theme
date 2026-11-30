// Theme versions with an animated wallpaper: theme/wow-azeroth-<name>.json and .webp, one per entry in src/animated.json.
// (A clip larger than the wallpaper, such as a 4K one, is scaled down on extraction: "clipWidth".)
//   node tools/make-animated.mjs                 every variant
//   node tools/make-animated.mjs westfall cthun  some of them
//
// T3 gives a theme one image file and CSS that can only load data: URIs, so a video cannot play. The image can be an
// animated WebP, which the browser animates wherever the CSS uses it, and that image is the atlas. So:
//   frame 1   the whole atlas as the normal build makes it, with the sharp 4K press still as the 3200x1800 wallpaper
//   frame 2+  only what moves: the clip, aligned and colour-matched to the still, upscaled to the wallpaper's scale and
//             blended into the still through a feathered motion mask. Each frame is the mask's bounding box; inside
//             the mask its pixels are opaque and already blended with the still, outside it they are clear, and the
//             frames are alpha-blended without disposal. So a frame replaces exactly the moving pixels with their
//             final value and nothing piles up from earlier frames (no ghosting at the soft edge).
// The clip (a video model's output) is zoomed in by a percent or two and shifted against the still, and graded a little
// differently: a scale and offset are fitted on its first frame, then a 3x4 colour transform, and both apply to every
// frame. The motion mask: per pixel the largest luma difference from the first frame over the loop, blurred,
// thresholded, grown and feathered (src/animated.json "mask", in clip pixels).
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const P = (...a) => path.join(ROOT, ...a);
const sharp = createRequire(P("tools/"))("sharp");
const cfg = JSON.parse(fs.readFileSync(P("src/animated.json"), "utf8"));
const art = JSON.parse(fs.readFileSync(P("src/art.json"), "utf8"));
const want = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const keepTmp = process.argv.includes("--keep");
const names = Object.keys(cfg.variants).filter((n) => !want.length || want.includes(n));
if (want.some((n) => !cfg.variants[n])) throw new Error(`unknown variant: ${want.filter((n) => !cfg.variants[n]).join(", ")}`);

const WW = art.wallpaper.width, WH = art.wallpaper.height; // the static theme's wallpaper size, 3200x1800
const fps = cfg.fps ?? 12;
const LIMIT = 16 * 1048576;

// --- WebP container helpers ------------------------------------------------------------------
const chunks = (buf) => {
  const out = [];
  for (let o = 12; o + 8 <= buf.length; ) {
    const id = buf.toString("ascii", o, o + 4), n = buf.readUInt32LE(o + 4);
    out.push({ id, data: buf.subarray(o + 8, o + 8 + n) });
    o += 8 + n + (n & 1);
  }
  return out;
};
const chunk = (id, data) => {
  const head = Buffer.alloc(8);
  head.write(id, 0, "ascii");
  head.writeUInt32LE(data.length, 4);
  return Buffer.concat([head, data, data.length & 1 ? Buffer.alloc(1) : Buffer.alloc(0)]);
};
const u24 = (b, o, v) => b.writeUIntLE(v, o, 3);
const frameData = (webp) => Buffer.concat(chunks(webp).filter((c) => ["ALPH", "VP8 ", "VP8L"].includes(c.id)).map((c) => chunk(c.id, c.data)));
const anmf = (x, y, w, h, ms, data, blend) => {
  const b = Buffer.alloc(16);
  u24(b, 0, x / 2); u24(b, 3, y / 2); u24(b, 6, w - 1); u24(b, 9, h - 1); u24(b, 12, ms);
  b[15] = blend ? 0 : 0b10; // bit 1: do not blend; bit 0 clear: no disposal
  return chunk("ANMF", Buffer.concat([b, data]));
};

// --- image helpers --------------------------------------------------------------------------------
const luma = (rgb, n) => {
  const l = new Float32Array(n);
  for (let i = 0; i < n; i++) l[i] = 0.299 * rgb[3 * i] + 0.587 * rgb[3 * i + 1] + 0.114 * rgb[3 * i + 2];
  return l;
};
const bilinear = (src, w, h, x, y, c) => {
  const x0 = Math.max(0, Math.min(w - 2, Math.floor(x))), y0 = Math.max(0, Math.min(h - 2, Math.floor(y)));
  const fx = Math.max(0, Math.min(1, x - x0)), fy = Math.max(0, Math.min(1, y - y0));
  const i = (y0 * w + x0) * 3 + c, j = i + w * 3;
  return (src[i] * (1 - fx) + src[i + 3] * fx) * (1 - fy) + (src[j] * (1 - fx) + src[j + 3] * fx) * fy;
};
// fit clip(x', y') = centre + s * (still(x, y) - centre) + (tx, ty) on luma, coarse to fine
function fitAlign(still, clip, w, h) {
  const cx = (w - 1) / 2, cy = (h - 1) / 2, step = 4, m = 24;
  const ls = luma(still, w * h), lc = luma(clip, w * h);
  const err = (s, tx, ty) => {
    let e = 0, n = 0;
    for (let y = m; y < h - m; y += step)
      for (let x = m; x < w - m; x += step) {
        const X = cx + s * (x - cx) + tx, Y = cy + s * (y - cy) + ty;
        const x0 = Math.floor(X), y0 = Math.floor(Y), fx = X - x0, fy = Y - y0, i = y0 * w + x0;
        const v = (lc[i] * (1 - fx) + lc[i + 1] * fx) * (1 - fy) + (lc[i + w] * (1 - fx) + lc[i + w + 1] * fx) * fy;
        const d = v - ls[y * w + x];
        e += d * d; n++;
      }
    return Math.sqrt(e / n);
  };
  let best = { s: 1, tx: 0, ty: 0, e: err(1, 0, 0) };
  const search = (ss, ts, rs, rt) => {
    const b = { ...best };
    for (let s = b.s - rs; s <= b.s + rs + 1e-9; s += ss)
      for (let tx = b.tx - rt; tx <= b.tx + rt + 1e-9; tx += ts)
        for (let ty = b.ty - rt; ty <= b.ty + rt + 1e-9; ty += ts) {
          const e = err(s, tx, ty);
          if (e < best.e) best = { s, tx, ty, e };
        }
  };
  search(0.004, 2, 0.04, 8);
  search(0.001, 0.5, 0.004, 2);
  search(0.00025, 0.125, 0.001, 0.5);
  return { ...best, e0: err(1, 0, 0) };
}
// warp a clip frame onto the still's frame (same size): out(x, y) = clip(centre + s * (x - centre) + t)
function warp(clip, w, h, a) {
  const out = Buffer.alloc(w * h * 3), cx = (w - 1) / 2, cy = (h - 1) / 2;
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const X = cx + a.s * (x - cx) + a.tx, Y = cy + a.s * (y - cy) + a.ty, o = (y * w + x) * 3;
      for (let c = 0; c < 3; c++) out[o + c] = Math.round(bilinear(clip, w, h, X, Y, c));
    }
  return out;
}
// least-squares 3x4 colour transform taking `from` to `to` (RGB buffers, same size), on every 5th pixel
function fitColour(from, to, n) {
  const A = Array.from({ length: 4 }, () => new Float64Array(4)), B = Array.from({ length: 3 }, () => new Float64Array(4));
  for (let i = 0; i < n; i += 5) {
    const f = [from[3 * i], from[3 * i + 1], from[3 * i + 2], 255];
    for (let r = 0; r < 4; r++) {
      for (let c = 0; c < 4; c++) A[r][c] += f[r] * f[c];
      for (let k = 0; k < 3; k++) B[k][r] += f[r] * to[3 * i + k];
    }
  }
  // solve A m = B[k] for each channel (Gauss-Jordan)
  return B.map((b) => {
    const M = A.map((row, r) => [...row, b[r]]);
    for (let c = 0; c < 4; c++) {
      let p = c;
      for (let r = c + 1; r < 4; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
      [M[c], M[p]] = [M[p], M[c]];
      for (let r = 0; r < 4; r++) if (r !== c) { const f = M[r][c] / M[c][c]; for (let k = c; k < 5; k++) M[r][k] -= f * M[c][k]; }
    }
    return M.map((row, r) => row[4] / row[r]);
  });
}
const applyColour = (rgb, T, n) => {
  const out = Buffer.alloc(n * 3);
  for (let i = 0; i < n; i++) {
    const r = rgb[3 * i], g = rgb[3 * i + 1], b = rgb[3 * i + 2];
    for (let k = 0; k < 3; k++) out[3 * i + k] = Math.max(0, Math.min(255, Math.round(T[k][0] * r + T[k][1] * g + T[k][2] * b + T[k][3] * 255)));
  }
  return out;
};
const rmse = (a, b, n) => {
  let e = 0;
  for (let i = 0; i < n * 3; i++) e += (a[i] - b[i]) ** 2;
  return Math.sqrt(e / (n * 3)) / 2.55; // percent of full scale
};
const gray = (buf, w, h) => sharp(buf, { raw: { width: w, height: h, channels: 1 } });

for (const name of names) {
  const v = cfg.variants[name];
  const id = `wow-azeroth-${name}`;
  const quality = v.quality ?? cfg.quality ?? 88;
  const mk = { blur: 1.5, threshold: 9, grow: 4, feather: 4, ...cfg.mask, ...v.mask };
  const t0 = Date.now();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), `anim-${name}-`));
  const log = (...a) => console.log(`${name}:`, ...a);

  // 1. the clip's frames at `fps` over its 5 s loop (its last frame repeats the first and is left out)
  const frames = path.join(tmp, "frames");
  fs.mkdirSync(frames);
  execFileSync("ffmpeg", ["-v", "error", "-i", P(v.video), "-t", "5", "-vf", `fps=${fps}${v.clipWidth ? `,scale=${v.clipWidth}:-2:flags=lanczos` : ""}`, path.join(frames, "f%03d.png")]);
  const files = fs.readdirSync(frames).filter((f) => f.endsWith(".png")).sort();
  const { width: cw, height: ch } = await sharp(path.join(frames, files[0])).metadata();
  const n = cw * ch;
  const raw = await Promise.all(files.map((f) => sharp(path.join(frames, f)).removeAlpha().raw().toBuffer()));

  // 2. align and colour-match the clip to the still, at the clip's size
  const stillSmall = await sharp(P(v.still)).resize(cw, ch, { fit: "fill", kernel: "lanczos3" }).removeAlpha().raw().toBuffer();
  const al = fitAlign(stillSmall, raw[0], cw, ch);
  const aligned = raw.map((f) => warp(f, cw, ch, al));
  const T = fitColour(aligned[0], stillSmall, n);
  const before = rmse(aligned[0], stillSmall, n);
  const matched = aligned.map((f) => applyColour(f, T, n));
  log(`aligned: scale ${al.s.toFixed(4)}, offset ${al.tx.toFixed(2)},${al.ty.toFixed(2)} px (luma error ${al.e0.toFixed(1)} -> ${al.e.toFixed(1)}); colour RMSE ${before.toFixed(1)}% -> ${rmse(matched[0], stillSmall, n).toFixed(1)}%`);

  // 3. the motion mask, at the clip's size, then at the wallpaper's
  const l0 = luma(matched[0], n), dmax = new Float32Array(n);
  for (const f of matched.slice(1)) {
    const l = luma(f, n);
    for (let i = 0; i < n; i++) dmax[i] = Math.max(dmax[i], Math.abs(l[i] - l0[i]));
  }
  // the warp leaves no clip data near the edges where it zoomed in: keep the still there
  { const so = Float32Array.from(dmax).sort(); log(`motion percentiles: 50% ${so[Math.floor(n*0.5)].toFixed(1)}, 90% ${so[Math.floor(n*0.9)].toFixed(1)}, 99% ${so[Math.floor(n*0.99)].toFixed(1)}, max ${so[n-1].toFixed(1)}`); }
  const edge = Math.ceil(Math.max(Math.abs(al.tx), Math.abs(al.ty)) + (al.s - 1) * Math.max(cw, ch) / 2) + 3;
  const d8 = Buffer.alloc(n);
  for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) d8[y * cw + x] = x < edge || y < edge || x >= cw - edge || y >= ch - edge ? 0 : Math.min(255, Math.round(dmax[y * cw + x]));
  let m = await gray(d8, cw, ch).blur(mk.blur).extractChannel(0).raw().toBuffer();
  m = Buffer.from(m.map((q) => (q >= mk.threshold ? 255 : 0)));
  if (mk.grow > 0) m = Buffer.from((await gray(m, cw, ch).blur(mk.grow).extractChannel(0).raw().toBuffer()).map((q) => (q > 24 ? 255 : 0)));
  if (mk.feather > 0) m = await gray(m, cw, ch).blur(mk.feather).extractChannel(0).raw().toBuffer();
  const alpha = await gray(m, cw, ch).resize(WW, WH, { kernel: "linear", fit: "fill" }).extractChannel(0).raw().toBuffer();
  let bx0 = WW, by0 = WH, bx1 = -1, by1 = -1, moving = 0;
  for (let y = 0; y < WH; y++) for (let x = 0; x < WW; x++) if (alpha[y * WW + x] > 0) { moving++; bx0 = Math.min(bx0, x); bx1 = Math.max(bx1, x); by0 = Math.min(by0, y); by1 = Math.max(by1, y); }
  log(`moving: ${((moving / (WW * WH)) * 100).toFixed(1)}% of the wallpaper, in ${bx1 - bx0 + 1}x${by1 - by0 + 1} at ${bx0},${by0}`);

  // 4. a normal build with the 4K still as the 3200x1800 wallpaper and the variant's treatment
  const src = path.join(tmp, "src");
  fs.cpSync(P("src"), src, { recursive: true });
  const wall = { ...art.wallpaper, ...v.wallpaper, file: v.still, width: WW, height: WH };
  fs.writeFileSync(path.join(src, "art.json"), JSON.stringify({ ...art, wallpaper: wall }, null, 1));
  const meta = JSON.parse(fs.readFileSync(path.join(src, "theme.json"), "utf8"));
  fs.writeFileSync(path.join(src, "theme.json"), JSON.stringify({ ...meta, ...(v.id ? { id: v.id } : {}), name: v.name }, null, 1));
  const out = path.join(tmp, "out");
  execFileSync("node", [P("tools/build.mjs"), "--src", path.relative(ROOT, src), "--out", path.relative(ROOT, out), "--id", id, "--quiet"], { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"] });
  const r = JSON.parse(fs.readFileSync(path.join(out, "atlas-map.json"), "utf8")).wallpaper;
  const atlasWebp = fs.readFileSync(path.join(out, `${id}.webp`));
  const { data: atlas, info } = await sharp(atlasWebp).ensureAlpha().raw().toBuffer({ resolveWithObject: true });

  // 5. frames 2+: the mask's box (top left on even atlas coordinates), opaque where the mask is, clear elsewhere
  const fx0 = (r.x + bx0) & ~1, fy0 = (r.y + by0) & ~1, fw = r.x + bx1 + 1 - fx0, fh = r.y + by1 + 1 - fy0;
  const mul = wall.multiply ?? 1, vg = wall.vignette ?? 0, inner = wall.vignetteInner ?? 0.35;
  const tint = wall.tint ? [1, 3, 5].map((i) => parseInt(wall.tint.slice(i, i + 2), 16) / 255) : [1, 1, 1];
  const vcx = (WW - 1) / 2, vcy = (WH - 1) / 2, rmax = Math.hypot(vcx, vcy);
  const ms = files.map((_, i) => Math.round(((i + 1) * 5000) / files.length) - Math.round((i * 5000) / files.length));
  const encodeAll = async (q) => {
    const parts = [];
    for (let k = 1; k < files.length; k++) {
      const up = await sharp(matched[k], { raw: { width: cw, height: ch, channels: 3 } })
        .resize(WW, WH, { kernel: "lanczos3", fit: "fill" }).modulate({ saturation: wall.saturate ?? 1 })
        .extract({ left: fx0 - r.x, top: fy0 - r.y, width: fw, height: fh }).raw().toBuffer();
      const px = Buffer.alloc(fw * fh * 4);
      for (let y = 0; y < fh; y++)
        for (let x = 0; x < fw; x++) {
          const wx = fx0 - r.x + x, wy = fy0 - r.y + y, o = (y * fw + x) * 4;
          const a = wx >= 0 && wy >= 0 ? alpha[wy * WW + wx] / 255 : 0;
          if (a <= 0) continue; // clear: the still underneath stays
          let t = (Math.hypot(wx - vcx, wy - vcy) / rmax - inner) / (1 - inner);
          t = t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
          const f = mul * (1 - vg * t), dth = [0, 2, 3, 1][((wy & 1) << 1) | (wx & 1)] / 4 - 0.375;
          const ai = ((fy0 + y) * info.width + fx0 + x) * 4, ui = (y * fw + x) * 3;
          for (let c = 0; c < 3; c++) {
            const moved = Math.max(0, Math.min(255, up[ui + c] * f * tint[c] + dth));
            px[o + c] = Math.round(atlas[ai + c] * (1 - a) + moved * a);
          }
          px[o + 3] = 255;
        }
      const webp = await sharp(px, { raw: { width: fw, height: fh, channels: 4 } }).webp({ quality: q, alphaQuality: 100, effort: 6 }).toBuffer();
      parts.push(anmf(fx0, fy0, fw, fh, ms[k], frameData(webp), true));
    }
    const vp8x = Buffer.alloc(10);
    vp8x[0] = 0b10010; // alpha + animation
    u24(vp8x, 4, info.width - 1); u24(vp8x, 7, info.height - 1);
    const body = Buffer.concat([Buffer.from("WEBP"), chunk("VP8X", vp8x), chunk("ANIM", Buffer.alloc(6)), anmf(0, 0, info.width, info.height, ms[0], frameData(atlasWebp), false), ...parts]);
    const riff = Buffer.alloc(8);
    riff.write("RIFF", 0, "ascii");
    riff.writeUInt32LE(body.length, 4);
    return Buffer.concat([riff, body]);
  };
  // the configured quality, lowered in steps if the file would come near T3's 16 MB
  let q = quality, file = await encodeAll(q);
  while (file.length > LIMIT * 0.85 && q > 60) file = await encodeAll((q -= 6));
  if (file.length > LIMIT) throw new Error(`${id}.webp is ${(file.length / 1048576).toFixed(1)} MB even at quality ${q}`);
  fs.copyFileSync(path.join(out, `${id}.json`), P("theme", `${id}.json`));
  fs.writeFileSync(P("theme", `${id}.webp`), file);
  if (!keepTmp) fs.rmSync(tmp, { recursive: true, force: true });
  log(`theme/${id}.webp: ${info.width}x${info.height}, ${files.length} frames at ${fps} fps, quality ${q}, ${(file.length / 1048576).toFixed(2)} MB (${((Date.now() - t0) / 1000).toFixed(0)} s)${keepTmp ? `, files in ${tmp}` : ""}`);
}
