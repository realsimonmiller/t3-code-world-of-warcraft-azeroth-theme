# Techniques: what works in T3 Code 0.1.11

Everything here was run in the real app (web client of T3 0.1.11, Chrome 158, Linux) through
`t3 theme set`, with a throwaway labelled atlas. Nothing is stated that was not seen. Evidence
is in `/home/agent/work/t3-wow-demo/proof/` (screenshots, `gen.mjs` that wrote the test themes,
`filter-result.txt`).

| | Technique | Verdict |
| --- | --- | --- |
| T1 | Wallpaper from the atlas, cover and centre | Works at 1280×800, 1600×1000, 2560×1080, 1000×1400 |
| T2 | Fixed-size sprite on a pseudo-element | Works at 1x, 0.5x, 1.5x, device scale 1 and 2 |
| T3 | Stretched sprite by percentages, several layers | Works, also on a real element with two layers |
| T4 | Nine-slice from a data URI in a custom property | Works: WebP, PNG and AVIF all pass the filter and render |
| T5 | Repeating tile from a data URI | Works |
| T6 | Nine-slice from the atlas's outer edge | Works with `repeat` only; costs the atlas's whole rim |

Symbols: the atlas is `W`×`H` px. A sprite sits at `x`,`y` and is `w`×`h`. The wallpaper sits
at `wx`,`wy` and is `ww`×`wh`. The test atlas was 2656×3008 with the wallpaper 2560×1440 at
48,48, sprites below it, 16 px transparent gutters.

## How the image reaches CSS

T3 fetches `<id>.webp|png|jpg`, makes a blob URL and sets
`--theme-background-image: url("blob:…")` inline on `<html>`. It works in `background`,
`background-image` in several layers, `border-image-source`, and through another variable
(`--a: var(--theme-background-image)`).

- Until it is set, the variable does not exist: every declaration that uses it computes to
  `none` (measured: `background-image: none`, `border-image-source: none`). Put a
  `background-color` under every textured surface.
- Timing on this box, 3000×3000 WebP with alpha, 3.4 MB: the variable was set 1.15 to 1.45 s
  after the page started loading (four reloads) and the image decoded in about 0.3 s. A 100 KB
  atlas took 1.7 to 2.0 s on first open, so the wait is the app starting, not the file size.
  It loads on every page load.
- A 3000×3000 alpha WebP loads and renders with no problem.

## T1 wallpaper: true cover and centre, never showing sprites

```css
body{
  --bw:max(calc(100vw*W/ww),calc(100vh*W/wh));
  background-color:#000!important;
  background-image:var(--theme-background-image)!important;
  background-repeat:no-repeat!important;
  background-attachment:fixed!important;
  background-size:var(--bw) auto!important;
  background-position:
    calc((100vw - var(--bw)*ww/W)/2 - var(--bw)*wx/W)
    calc((100vh - var(--bw)*wh/W)/2 - var(--bw)*wy/W)!important
}
```

Write `W/ww` and the others as plain numbers, for example `100vw*2656/2560`. `--bw` is the
width the whole atlas is drawn at; the scale is `--bw / W`. With the wallpaper at 0,0 the last
term of each offset is zero.

Measured (`run-wallpaper.mjs`): the atlas region on screen was inside the wallpaper rectangle
and centred on its centre at all four sizes.

| Window | `background-size` | Visible atlas region |
| --- | --- | --- |
| 1280×800 | 1475.56px | 176,48 2304×1440 |
| 1600×1000 | 1844.44px | 176,48 2304×1440 |
| 2560×1080 | 2656px | 48,228 2560×1080 |
| 1000×1400 | 2582.22px | 813.7,48 1028.6×1440 |

The layers that hide it (found with `tools/probes/opaque.js`, cleared in the proof):

```css
[data-slot="sidebar-inner"],[data-slot="sidebar-inset"],[data-slot="sidebar-inset"]>div,
[data-workspace-area="conversation"],[data-timeline-loading]{background:transparent!important;background-image:none!important}
```

`[data-timeline-loading]` covers the new-thread screen only. Still opaque after that, and not
cleared in the proof: `[data-chat-header]` (solid canvas colour), the terminal drawer
(`[data-workspace-area="terminal"]` and two inner `div`s), the right panel
(`[data-workspace-area="panel"]`, its content `div`, `diffs-container`, the file tree `aside`),
the settings modal. `[data-thread-details-card]` is translucent (alpha 0.84, 16 px backdrop
blur).

## T2 fixed-size sprite

At scale `k` (1 for art drawn at 1x, 0.5 for 2x art shown at half size):

```css
X::before{
  content:"";position:absolute;pointer-events:none;
  width:calc(w*k)px;height:calc(h*k)px;
  background:var(--theme-background-image) calc(-x*k)px calc(-y*k)px/calc(W*k)px calc(H*k)px no-repeat
}
```

Work the products out; they are plain pixel numbers. Example, sprite 256×128 at 64,1520 in the
2656×3008 atlas, `k`=0.5: `width:128px;height:64px;background:var(--theme-background-image) -32px -760px/1328px 1504px no-repeat`.
No neighbour showed at any tested scale with 16 px gutters.

## T3 stretched sprite

One layer fills the element's padding box with exactly one sprite, whatever the box's size or
proportions:

```css
background-image:var(--theme-background-image);
background-repeat:no-repeat;
background-size:calc(W/w*100)% calc(H/h*100)%;
background-position:calc(x/(W - w)*100)% calc(y/(H - h)*100)%;
```

Again as numbers. Example, sprite 600×300 at 448,1520: `background-size:442.6667% 1002.6667%;background-position:21.7899% 56.1300%`.
Four decimals were used and no edge error showed.

Several layers, first on top: repeat the image and give each list one value per layer.

```css
background-image:var(--theme-background-image),var(--theme-background-image);
background-repeat:no-repeat;
background-size:885.3333% 1002.6667%,442.6667% 1002.6667%;
background-position:62.8183% 56.13%,21.7899% 56.13%;
```

Seen: one sprite filling 300×150, 520×110 and 150×330 boxes; three layers accepted on a
pseudo-element (the top one opaque, so only it shows); two layers, a half-transparent sprite
over an opaque one, both visible on `[data-chat-composer-surface]` and clipped by its own
rounded corners.

- The sprite may not be as wide or as tall as the atlas (`W - w` would be zero).
- The percentages refer to the padding box. A border or `background-origin` changes the box.
- Stretching distorts; for frames use T4.

## T4 nine-slice from a data URI

```css
:root{--n9:url("data:image/webp;base64,…")}
X{border:32px solid transparent;border-image:var(--n9) 32 fill/32px/0 round}
```

`32` is the slice in image pixels, `32px` the drawn border width. For 2x art:
`border:16px solid transparent;border-image:var(--n9) 32 fill/16px/0 round`. `fill` paints the
centre slice; leave it out for a frame only.

- WebP (lossless, with alpha), PNG and AVIF data URIs all passed T3's filter, decoded and
  rendered. The AVIF test file had no alpha, so AVIF alpha is not verified.
- Quoted and unquoted (`url(data:…)`) both pass.
- `stretch` and `round` both render as CSS defines them.

## T5 tile from a data URI

```css
:root{--tile:url("data:image/webp;base64,…")}
X{background:var(--tile) 0 0/32px 32px repeat}
```

Shown at 32 px and at 16 px (2x art).

## T6 nine-slice from the atlas's outer edge

```css
X{
  border:48px solid transparent;
  border-image-source:var(--theme-background-image);
  border-image-slice:48;
  border-image-width:48px;
  border-image-repeat:repeat
}
```

The four corners of the atlas became the box's corners and its edges the box's edges; the
interior was not painted (no `fill`).

- **Only `repeat` is usable.** An edge strip is the atlas's whole edge between the corners
  (`W - 2·slice` px long on top and bottom, `H - 2·slice` on the sides) and counts as one tile.
  `round` and `stretch` squeeze that whole strip into the box's side: at 24 px the 2560 px strip
  was crushed into 420 px. `repeat` keeps the scale and shows the centre of the strip, so the
  art must be one seamless pattern along the atlas's entire edge.
- A smaller `border-image-width` scales the frame (48 px slice at 24 px draws at half size).
- It costs the whole rim of the atlas: the wallpaper must be inset by the slice (T1's `wx`,`wy`
  handle that) and no sprite may touch the rim.

## What T3's CSS filter does

`t3 theme set` stores the CSS as given. The client parses it into a stylesheet and then removes
things from the parsed result. So the unit that is dropped is a **declaration**, not a rule,
and what counts is the value as the browser re-serialises it.

| Input | Result |
| --- | --- |
| `content:"\201C"`, `content:"a\A b"`, `content:"a\"b"` | **Kept.** Backslashes inside quoted strings are fine. |
| `--v:"\201C"` | Kept |
| `.sel\:escape{…}` | Kept |
| `font-family:Foo\ Bar` | Kept (the browser rewrites it to `"Foo Bar"`) |
| `--v:a\62 c` (backslash outside a string, in a custom property) | That declaration dropped; the rest of the rule stays |
| `/* comment with \ */` | Comment gone, rule kept |
| `url("https://…")`, `url(a.png)` | Declaration dropped |
| `image-set(…)` | Declaration dropped |
| `url("data:…")`, `url(data:…)`, `url(#id)` | Kept |
| `@import` | Removed |
| `@font-feature-values`, `@counter-style`, `@view-transition` | Rule removed |
| `@font-face`, `@property`, `@keyframes`, `@media`, `@supports`, `@layer`, `@container`, `@scope`, `@starting-style`, `@position-try`, `@page`, nested rules (`&:hover`) | Kept |
| `::-webkit-scrollbar{width:14px}`, `::-webkit-scrollbar-thumb{background:…!important}` | Kept and applied (measured on `.messages-timeline-scroll`) |

PLAN.md's "any rule with a backslash is dropped" is too strict for 0.1.11: `content:"\A"` works.
Older T3 versions were not tested.

## Fonts

- `@font-face{font-family:"X";src:local("DejaVu Serif")}` survives and works: text set in `X`
  measured the same width as DejaVu Serif.
- `@font-face{font-family:"X";src:url("data:font/woff2;base64,…") format("woff2")}` survives
  and the face loads (tested with a 6.9 KB file, 9,303 characters of CSS).
- A remote `src:url("https://…")` is dropped; the `@font-face` rule stays, empty.

## The size limit

`css` of exactly 100,000 characters is accepted and installed. 100,001 is rejected by
`t3 theme set` with `ThemeFileInvalidError … Expected a value with a length of at most 100000 at ["css"]`:
the whole theme is refused and nothing is truncated. Counted on the decoded string; tested with
ASCII only.

## State hooks seen working

```css
[data-thread-item]:has([aria-label*=", Working"]){…}
.messages-timeline-scroll:has(:is([data-timeline-row-kind="working"],[data-timeline-row-kind="work-live"]))::before{content:"…";position:sticky;top:0;…}
```

Both matched during a real turn (frames in `proof/turn/`). The second stopped matching within
0.1 s of the turn ending. See `docs/hooks.md` for the state words.

## Gotchas

- The theme is an adopted stylesheet, after the app's own CSS. Every proof that restyled an app
  element (`body`, the cleared layers, the composer surface) used `!important` on each
  declaration; whether each one is needed was not tested.
- `position:fixed` pseudo-elements on `html`, `body`, `#root`, `[data-slot="sidebar-wrapper"]`,
  `[data-slot="sidebar-inset"]`, `[data-chat-column]`, `[data-chat-canvas]` and
  `[data-chat-header]` all drew at viewport coordinates and were not clipped.
- An invalid value is dropped by the browser before T3's filter, and the harness's drop report
  cannot see it. Check with `getComputedStyle` (`tools/demo.mjs eval`).
