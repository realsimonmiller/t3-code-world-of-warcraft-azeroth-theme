// Theme versions with an animated wallpaper: theme/wow-azeroth-<name>.json and .webp, one per entry in src/animated.json.
//   node tools/make-animated.mjs                 every variant
//   node tools/make-animated.mjs westfall cthun  some of them
//
// T3 gives a theme one image file and CSS that can only load data: URIs, so a video cannot play. The image can be an
// animated WebP, though, and the browser animates it wherever the CSS uses it. That image is also the atlas holding
// every sprite, so this tool writes the animation itself instead of letting an encoder repeat the whole atlas:
//   frame 1   the whole atlas as the normal build makes it (quality 96, with alpha), the clip's first frame as wallpaper
//   frame 2+  only the wallpaper's rectangle, lossy, each painted over the last (no blending, no disposal)
// so the sprites are stored once and the file stays a few MB. The wallpaper gets the same treatment as the build's
// (saturate, darken, vignette, dither; keys from src/art.json overridden per variant), at the clip's 1280x720.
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
const want = process.argv.slice(2);
const names = Object.keys(cfg.variants).filter((n) => !want.length || want.includes(n));
if (want.some((n) => !cfg.variants[n])) throw new Error(`unknown variant: ${want.filter((n) => !cfg.variants[n]).join(", ")}`);

const W = 1280, H = 720;
const fps = cfg.fps ?? 12;
const quality = cfg.quality ?? 72;

// --- WebP container helpers ------------------------------------------------------------------
const chunks = (buf) => {
  if (buf.toString("ascii", 0, 4) !== "RIFF" || buf.toString("ascii", 8, 12) !== "WEBP") throw new Error("not a WebP");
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
// the image chunks of a single-frame WebP (ALPH + VP8, or VP8L), for an ANMF frame
const frameData = (webp) => Buffer.concat(chunks(webp).filter((c) => ["ALPH", "VP8 ", "VP8L"].includes(c.id)).map((c) => chunk(c.id, c.data)));
const anmf = (x, y, w, h, ms, data) => {
  const b = Buffer.alloc(16);
  u24(b, 0, x / 2); u24(b, 3, y / 2); u24(b, 6, w - 1); u24(b, 9, h - 1); u24(b, 12, ms);
  b[15] = 0b10; // do not blend, do not dispose: the frame replaces its rectangle and stays
  return chunk("ANMF", Buffer.concat([b, data]));
};

// --- the build's wallpaper treatment ------------------------------------------------------------
function treat(rgb, o) {
  const data = Buffer.from(rgb);
  const mul = o.multiply ?? 1, v = o.vignette ?? 0, inner = o.vignetteInner ?? 0.35;
  const tint = o.tint ? [1, 3, 5].map((i) => parseInt(o.tint.slice(i, i + 2), 16) / 255) : [1, 1, 1];
  const cx = (W - 1) / 2, cy = (H - 1) / 2, rmax = Math.hypot(cx, cy);
  for (let y = 0; y < H; y++)
    for (let x = 0; x < W; x++) {
      let t = (Math.hypot(x - cx, y - cy) / rmax - inner) / (1 - inner);
      t = t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
      const f = mul * (1 - v * t), i = (y * W + x) * 3;
      const d = [0, 2, 3, 1][((y & 1) << 1) | (x & 1)] / 4 - 0.375;
      for (let c = 0; c < 3; c++) data[i + c] = Math.max(0, Math.min(255, Math.round(data[i + c] * f * tint[c] + d)));
    }
  return data;
}

for (const name of names) {
  const v = cfg.variants[name];
  const id = `wow-azeroth-${name}`;
  const t0 = Date.now();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), `anim-${name}-`));
  const frames = path.join(tmp, "frames");
  fs.mkdirSync(frames);
  // 1. the clip's frames at `fps` over its 5 s loop (the last frame repeats the first, so it is left out)
  execFileSync("ffmpeg", ["-v", "error", "-i", P(v.video), "-t", "5", "-vf", `fps=${fps},scale=${W}:${H}:flags=lanczos`, path.join(frames, "f%03d.png")]);
  const files = fs.readdirSync(frames).filter((f) => f.endsWith(".png")).sort();
  // 2. a normal build with the first frame as wallpaper, at the clip's size and the variant's treatment
  const src = path.join(tmp, "src");
  fs.cpSync(P("src"), src, { recursive: true });
  const wall = { ...art.wallpaper, ...v.wallpaper, file: path.relative(ROOT, path.join(frames, files[0])), width: W, height: H };
  fs.writeFileSync(path.join(src, "art.json"), JSON.stringify({ ...art, wallpaper: wall }, null, 1));
  const meta = JSON.parse(fs.readFileSync(path.join(src, "theme.json"), "utf8"));
  fs.writeFileSync(path.join(src, "theme.json"), JSON.stringify({ ...meta, name: v.name }, null, 1));
  const out = path.join(tmp, "out");
  execFileSync("node", [P("tools/build.mjs"), "--src", path.relative(ROOT, src), "--out", path.relative(ROOT, out), "--id", id, "--quiet"], { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"] });
  const map = JSON.parse(fs.readFileSync(path.join(out, "atlas-map.json"), "utf8"));
  const r = map.wallpaper;
  const atlasWebp = fs.readFileSync(path.join(out, `${id}.webp`));
  const { data: atlas, info } = await sharp(atlasWebp).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  // the frames' rectangle: the wallpaper's, its top left moved to even coordinates as WebP frames need
  const x0 = r.x & ~1, y0 = r.y & ~1, fw = r.x + r.w - x0, fh = r.y + r.h - y0;
  // 3. frames 2+: the wallpaper rectangle of the atlas with each treated frame in it
  const ms = files.map((_, i) => Math.round(((i + 1) * 5000) / files.length) - Math.round((i * 5000) / files.length));
  const parts = [];
  for (let i = 1; i < files.length; i++) {
    const rgb = await sharp(path.join(frames, files[i])).removeAlpha().modulate({ saturation: wall.saturate ?? 1 }).raw().toBuffer();
    const tw = treat(rgb, wall);
    const region = Buffer.alloc(fw * fh * 4);
    for (let y = 0; y < fh; y++) atlas.copy(region, y * fw * 4, ((y0 + y) * info.width + x0) * 4, ((y0 + y) * info.width + x0 + fw) * 4);
    for (let y = 0; y < H; y++)
      for (let x = 0; x < W; x++) {
        const s = (y * W + x) * 3, d = ((y + r.y - y0) * fw + x + r.x - x0) * 4;
        region[d] = tw[s]; region[d + 1] = tw[s + 1]; region[d + 2] = tw[s + 2]; region[d + 3] = 255;
      }
    const webp = await sharp(region, { raw: { width: fw, height: fh, channels: 4 } }).webp({ quality, alphaQuality: 100, effort: 6 }).toBuffer();
    parts.push(anmf(x0, y0, fw, fh, ms[i], frameData(webp)));
  }
  // 4. the animated file: VP8X (animation, alpha) + ANIM (loop forever) + frame 1 (the whole atlas) + the rest
  const vp8x = Buffer.alloc(10);
  vp8x[0] = 0b10010; // alpha + animation
  u24(vp8x, 4, info.width - 1); u24(vp8x, 7, info.height - 1);
  const anim = Buffer.alloc(6); // background transparent, loop count 0 = forever
  const body = Buffer.concat([Buffer.from("WEBP"), chunk("VP8X", vp8x), chunk("ANIM", anim), anmf(0, 0, info.width, info.height, ms[0], frameData(atlasWebp)), ...parts]);
  const riff = Buffer.alloc(8);
  riff.write("RIFF", 0, "ascii");
  riff.writeUInt32LE(body.length, 4);
  const file = Buffer.concat([riff, body]);
  if (file.length > 16 * 1048576) throw new Error(`${id}.webp is ${(file.length / 1048576).toFixed(1)} MB, over T3's 16 MB`);
  fs.copyFileSync(path.join(out, `${id}.json`), P("theme", `${id}.json`));
  fs.writeFileSync(P("theme", `${id}.webp`), file);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`theme/${id}.webp: ${info.width}x${info.height}, ${files.length} frames at ${fps} fps, ${(file.length / 1048576).toFixed(2)} MB (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
}
