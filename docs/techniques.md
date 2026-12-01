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
| T7 | Three-slice from the atlas rim, vertical and horizontal, no pseudo-element | Works; what the build's `%v3`, `%h3`, `%top`, `%bot`, `%lft`, `%rgt` emit |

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
  rendered. AVIF with alpha works too: see "AVIF with alpha in a data URI" below.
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

## Moving a T3 element onto the theme's art (anchor positioning)

The experience bar follows T3's context meter, which lives in the thread details panel. The composer
footer is an anchor (`anchor-name:--xp`) and the meter's track becomes `position:fixed;
position-anchor:--xp`, placed with `anchor()` and `anchor-size()` over the bar. A fixed child only
escapes its panel when nothing above it makes a containing block or a clip: the details card has
`contain:paint`, a backdrop filter and `isolation:isolate`, and its list a fade `mask`; all four are
switched off with `:has()` on the ancestors of the meter only. The card's aside has the composer
overlay's `z-index` (20) and comes earlier, so it is raised to 21. The track is twice the bar's width,
clipped to its first half, with `container-type:inline-size`, so the fill's `::after` can draw the
part past half (`width:calc(100% - 50cqw)`, negative is nothing) in the rested blue.

## A one-shot effect an agent asks for (75-milestones)

A fenced code block in an assistant message is the trigger and the canvas at once. T3 renders it as
`.chat-markdown-codeblock[data-language=…]`, so `fx-levelup` etc. can be matched. The message row carries an
inline `contain: layout style paint` (the virtual list); lifting it with `contain:none!important` on the row that
holds the block lets the block go `position:fixed` over the whole window. The code text sits in `pre.diffs`, whose
background T3 clears at (0,3,0) specificity and whose spans carry inline colours, so the rules use `pre.diffs` and
`!important`.

The clock is one registered number, `--t`, transitioned 0 → 1 when the working row goes; every layer computes its
opacity, scale and position from it. Transitions never run on first render, so opening the thread later shows
nothing. For "only the new block": while working, the block is held at `--t:0` and gets
`animation:fxs 1s 2s infinite` (keyframes pinning `--t` to 1). In its 2 s delay the animation holds nothing, so a
block that arrived just before the turn ended transitions; a block that has been there longer is held by the
animation when the turn ends, and Chrome starts no transition on a property an animation holds (measured: same
release, 300 ms in plays, 2.5 s in does not). Claude's replies in T3 do not stream: the whole message arrives
about 0.6 s before the working row goes.

## Gotchas

- The theme is an adopted stylesheet, after the app's own CSS. Every proof that restyled an app
  element (`body`, the cleared layers, the composer surface) used `!important` on each
  declaration; whether each one is needed was not tested.
- `position:fixed` pseudo-elements on `html`, `body`, `#root`, `[data-slot="sidebar-wrapper"]`,
  `[data-slot="sidebar-inset"]`, `[data-chat-column]`, `[data-chat-canvas]` and
  `[data-chat-header]` all drew at viewport coordinates and were not clipped.
- `00-base.css` clears the background of every borderless button (`button[class~=border-transparent]`,
  specificity 0,1,1). A sprite on such a button needs at least that much: write `button[aria-label=…]`,
  not `[aria-label=…]`, or the art never shows (T3's "Add panel surface" button was invisible this way).
- An invalid value is dropped by the browser before T3's filter, and the harness's drop report
  cannot see it. Check with `getComputedStyle` (`tools/demo.mjs eval`).
- The top bar is not always 52 px. In the desktop app `<html>` has the class `wco` and
  `--workspace-topbar-height` is `max(40px, <the window title bar's height>)`: 40 px on Linux.
  Everything that flows under the bar moves with it, while a pseudo-element placed in pixels
  does not. Place such things with `var(--workspace-topbar-height,52px)` (the sidebar's search
  row and close button do). To see it in the harness: add the classes `wco` and `electron` to
  `<html>` and set `--workspace-topbar-height:40px` on it in a `run` script.
- On a screen scaled by a fraction (125 %, 144 %) the art is scaled smoothly, and two pieces
  that meet edge to edge each cover only part of the device pixel they share: whatever lies
  behind shows as a hairline. Three-slice and nine-slice pieces are safe (their middle lies
  under the end pieces). Pieces laid side by side need something opaque in a matching colour
  under the joint, as the sidebar's header and bottom bar have. Test with `--scale 1.44`.
- Text that changes by itself, with no script: a string in a custom property, changed by
  `@keyframes` with `step-end` (`2%{--sn:"Fireball"}`), shown with `content:var(--sn,"")`. The
  cast bar does this, fifty names over fifty casts. When the animation stops, the last string
  stays for a while with `transition:content 0s .5s allow-discrete` on the resting rule.
- A box whose fill grows cannot centre text in itself if the fill is the content box (the text
  lives in the same box). Draw the fill as a background layer whose width is a registered
  length (`@property --cw`, `0 0/var(--cw) 100% no-repeat`) and animate that length.

## T7 three-slice from the atlas rim, with no pseudo-element

Proved in the real app in both directions (`/home/agent/work/t3-wow-demo/proof/t7/`, built by
`tools/build.mjs`), and in use: the parchment, the red button, the dropdown, the edit box, the
tabs and the scrollbar thumb are all T7.

The idea: a background layer can be a fixed number of pixels in one direction and a percentage
of the box in the other. Scale the atlas so the cap is as wide as the box (T3's maths on one
axis) and pin the atlas's own edge to the box's edge on the other. A cap that touches the
atlas's rim has nothing beyond it, so nothing else from the atlas can show next to it.

| Cap | Where the sprite must sit | Layer (atlas `W`×`H`, sprite `x`,`y` `w`×`h`, scale `k`) |
| --- | --- | --- |
| top | touching the atlas's **bottom** edge | `var(--A) x/(W-w)% -(H-h)·k px / W/w% H·k px no-repeat` |
| bottom | touching the atlas's **top** edge | `var(--A) x/(W-w)% calc(100% + (H-h)·k px) / W/w% H·k px no-repeat` |
| left | touching the atlas's **right** edge | `var(--A) -(W-w)·k px y/(H-h)% / W·k px H/h% no-repeat` |
| right | touching the atlas's **left** edge | `var(--A) calc(100% + (W-w)·k px) y/(H-h)% / W·k px H/h% no-repeat` |

The reversal is the point: the top cap is drawn with the atlas hanging upwards out of the box,
so what would show below the cap is past the atlas's bottom edge, which is nothing. A middle
layer (plain T3) goes last in the list and fills the rest.

```css
/* vertical: top cap, bottom cap, stretched middle */
X{background:<top> border-box,<bottom> border-box,<middle T3> padding-box;border:solid #0000;border-width:10px 0}
/* horizontal: left cap, right cap, stretched middle */
X{background:<left> border-box,<right> border-box,<middle T3> padding-box;border:solid #0000;border-width:0 6px}
```

- **The box keyword per layer matters.** A cap with a torn or cut outline is transparent at its
  outer edge, and a middle layer under it would show through. Give the caps `border-box`, the
  middle `padding-box`, and the element a transparent border as deep as the cut (10 px for the
  parchment's burnt edge, 6 px for the button's cut corners).
- Five layers make a nine-slice with a tiled centre, which a stretched T3 cannot do. The
  parchment is `%top(#t) border-box, %bot(#b) border-box, %lft(#ml) padding-box, %rgt(#mr)
  padding-box, <tile from a data URI> padding-box content-box`: the side caps span only the
  padding box, so they do not peek out of the torn corners, and the tile is clipped to the
  content box, so it does not show through the torn sides. That needs 8 to 30 px of side padding.
- The caps stretch along the edge with the box. A cap cut from a 700 px wide scroll looks right
  from about 300 to 1,400 px.
- The build's packer puts every cap on the right rim, keeps 16 px gutters between rim sprites,
  and places the wallpaper inside the ring (T1's `wx`,`wy` handle the inset).
- It works on `::-webkit-scrollbar-thumb` too: custom properties reach scrollbar parts and the
  percentages resolve against the thumb.
- The stretched middle of `frames/parchment-scroll` shows a tonal step against its caps; that is
  the art, not the technique. `frames/parchment-panel` squeezed (`squeeze` in `src/art.json`)
  has none.

## The `--A` alias

`--theme-background-image` does not exist until the image has loaded, and a declaration that
uses a missing variable is invalid at computed-value time: the whole `background` falls back,
including a colour in the same shorthand. The build defines
`:root{--A:var(--theme-background-image,none)}` and every macro uses it, so before the
image arrives each layer is `none` and the fallback colour in the same declaration still paints.
Atlas layers are written `var(--R) position/size`, where `--R` is `var(--A) no-repeat`: a layer's
parts may stand in any order, so the alias carries the `no-repeat` every layer needs and none
spells it out (10 characters a layer, about 1,400 in all). Only the wallpaper, which is set with
longhands, uses `var(--A)` itself. Never add a repeat keyword after an atlas macro.
On this box T3 set the variable about 2 s after the page started loading.

## AVIF with alpha in a data URI

Works. `frames/dialog-gold`, `frames/metal-frame` and `frames/chat-bubble` ship as lossy AVIF
with alpha in `border-image` and render with clean transparent centres and edges
(`proof/t7/shots/crop-avif.png`, and every dialog in the theme). Sizes for the 384×384 dialog
frame: lossless WebP 22,920 characters, WebP q80 7,668, AVIF q60 3,200. Below about 100×100 px
AVIF's header outweighs the gain: the 30×30 tooltip rim is 530 characters as lossless WebP.

## Fonts, as shipped

- Friz Quadrata is never embedded. `@font-face{font-family:Friz;src:local("Friz Quadrata
  Std"),local("Friz Quadrata TT"),local("FrizQuadrataTT"),local("Friz Quadrata")}` is first in
  the stack and matches nothing on a machine without it.
- Second is an embedded stand-in, family `Azeroth`: Artifika (SIL OFL 1.1), subset to ASCII plus
  the Nordic, German and common accented letters and typographic punctuation, hinting and
  kerning removed, units per em reduced to 400, capital I redrawn. 7,544 bytes, 10,088
  characters of CSS. Compared at 12 to 16 px against Optima, Palatino and Georgia stand-ins and
  against Marcellus, Quando and Stoke: Artifika has Friz Quadrata's wedge serifs, wide round
  letters and low contrast, and holds up at 12 px. Marcellus was too light and its 1 and 0 read
  as I and O.
- Metric overrides on the embedded face: `size-adjust:94%;ascent-override:91%;
  descent-override:23%;line-gap-override:0%`, so 13 px text sits in T3's 20 px rows without
  clipping. `font-weight:100 600` on the face stops Chrome from synthesising bold for 500 and
  600; 700 uses the same outlines.
- After it: Optima, Palatino, Georgia, serif. Code stays on the app's `--font-mono`.

## Scrollbars and the harness

Playwright's headless Chrome hides scrollbars by default, so earlier shots never showed one.
`tools/lib/app.mjs` now launches with `ignoreDefaultArgs:["--hide-scrollbars"]`. T3 reserves
the gutter on both edges of the timeline (`scrollbar-gutter:stable both-edges`).

## Performance, measured

Scrolling the `rich` thread for 240 frames at 1600×1000, device scale 2, in the harness
(software rendering, no GPU): 22.0 ms a frame on average with the theme (95th percentile 27 ms),
20.0 ms with the wallpaper's `background-attachment` switched to `scroll`, 20.8 ms with no
wallpaper at all. The differences are inside the run-to-run noise, so the fixed wallpaper and
the atlas layers cost nothing that shows here. The atlas is 3320×1992 px, 0.44 MB as a file and
25 MB decoded.
