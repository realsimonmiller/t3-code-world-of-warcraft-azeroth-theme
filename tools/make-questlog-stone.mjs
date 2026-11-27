// The Quest Log's list background as one large picture.
//
// The game's own list pane is 304 x 98 pixels, far too small for a sidebar that is 250 x 900, and
// tiling it shows a grid. An image model was given that pane (levels opened up, enlarged four
// times) and asked to continue it as one tall texture in the same style. This script turns the
// model's picture into the sprite the theme uses: greyscale, at the theme's 1x pixel size, lighting
// evened out, and brought down to the darkness of the game's pane.
//
//   node tools/make-questlog-stone.mjs <model picture> [--width 480] [--mean 11] [--std 7.5]
//
// Writes assets/sprites/made/questlog-stone.png. The model's picture itself is not in the
// repository (assets/raw is ignored); the sprite is.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const sharp = require("sharp");
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i < 0 ? fallback : Number(args.splice(i, 2)[1]);
};
const W = opt("width", 480); // CSS pixels the texture covers before it ends
const MEAN = opt("mean", 11); // the game's pane: mean 9.8, standard deviation 6.9, brightest pixel 40
const STD = opt("std", 7.5);
const DRIFT = opt("drift", 70); // brightness changes wider than about this many pixels are taken out
const FADE = opt("fade", 48); // the right edge fades into the flat colour, for a log dragged wider than the texture
const src = args[0];
if (!src || !fs.existsSync(src)) {
  console.error("usage: node tools/make-questlog-stone.mjs <model picture> [--width 480] [--mean 11] [--std 7.5] [--drift 70] [--fade 48]");
  process.exit(1);
}

const meta = await sharp(src).metadata();
const H = Math.round((meta.height * W) / meta.width);
// one channel, whatever the picture came as
const one = async (img) => {
  const { data, info } = await img.raw().toBuffer({ resolveWithObject: true });
  if (info.width !== W || info.height !== H) throw new Error(`expected ${W}x${H}, got ${info.width}x${info.height}`);
  const g = Buffer.alloc(W * H);
  for (let i = 0; i < g.length; i++) g[i] = data[i * info.channels];
  return g;
};
// turned half round: the model's service cuts its label out of the top left corner and can leave a faint smear
// there, which then lies in the bottom right corner, inside the fade and under the last rows
const grey = await one(sharp(src).rotate(180).greyscale().resize(W, H, { kernel: "lanczos3", fit: "fill" }));
const soft = await one(sharp(grey, { raw: { width: W, height: H, channels: 1 } }).blur(DRIFT));
const v = new Float32Array(W * H);
let sum = 0;
for (let i = 0; i < v.length; i++) sum += grey[i];
const mean0 = sum / v.length;
let sq = 0;
for (let i = 0; i < v.length; i++) {
  v[i] = grey[i] - soft[i] + mean0;
  sq += (v[i] - mean0) ** 2;
}
const std0 = Math.sqrt(sq / v.length);
// a fixed pattern of noise, under one grey level, keeps the dark gradients from banding
let seed = 20261127;
const noise = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32) - 0.5;
const out = Buffer.alloc(W * H * 3);
for (let y = 0; y < H; y++)
  for (let x = 0; x < W; x++) {
    const i = y * W + x;
    let g = MEAN + ((v[i] - mean0) / std0) * STD;
    const edge = Math.min(1, (W - 1 - x) / FADE);
    g = MEAN + (g - MEAN) * edge * edge * (3 - 2 * edge);
    const c = Math.max(0, Math.min(255, Math.round(g + noise())));
    out[i * 3] = out[i * 3 + 1] = out[i * 3 + 2] = c;
  }
const file = path.join(ROOT, "assets/sprites/made/questlog-stone.png");
fs.mkdirSync(path.dirname(file), { recursive: true });
await sharp(out, { raw: { width: W, height: H, channels: 3 } }).png({ compressionLevel: 9 }).toFile(file);
console.log(`${path.relative(ROOT, file)}: ${W}x${H}, mean ${MEAN}, standard deviation ${STD} (the model's picture: ${meta.width}x${meta.height}, mean ${mean0.toFixed(1)}, ${std0.toFixed(1)})`);
console.log(`flat colour for the rest of the pane: rgb(${Math.round(MEAN)},${Math.round(MEAN)},${Math.round(MEAN)})`);
