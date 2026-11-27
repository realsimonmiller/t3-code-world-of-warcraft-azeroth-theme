# The build

`node tools/build.mjs` turns `src/` into what T3 installs:

| Output | What |
| --- | --- |
| `theme/wow-azeroth.json` | the theme: name, colours, and the CSS as one string |
| `theme/wow-azeroth.webp` | the atlas: the wallpaper plus every sprite the CSS uses |
| `theme/report.txt` | characters per source file and per data URI, the total, what is left of 100,000, atlas size |
| `theme/atlas-map.json` | where each sprite landed in the atlas |
| `theme/atlas-debug.jpg` | the atlas with every sprite outlined and named; look at it after adding art |

A cold build takes about 8 s, a repeat build about 0.5 s (encodes are cached in `tools/.cache/`,
which can be deleted at any time). The same sources give byte-identical outputs.

Options: `--src <dir>` (default `src`), `--out <dir>` (default `theme`), `--id <id>` (default
`wow-azeroth`), `--parts 00-base,20-sidebar` (build only those CSS files), `--quiet`,
`--try group/name` (see "Choosing an encoding").

Sprite options live in `src/art.json` (shared: wallpaper, atlas, the base sprites) and in
`src/art/<part>.json` (one file per part, `{ "group/name": { … } }`), merged at build time. A
sprite may be defined in one file only.

## For CSS authors

### Rules of the road

- You own one file, `src/css/NN-<part>.css`. Files are joined in name order, so a later file
  wins a tie. `00-base.css` is shared: ask before changing it.
- **Never write a backslash.** T3 drops a declaration with a backslash outside a quoted string,
  and the build fails on one. Inside a quoted string (`content:"\201C"`) it is fine.
- `url()` only through the macros below. No `@import`, no `image-set()`. The build fails on these.
- **Never move, pad, margin or transform the right panel's browser slot**
  (`[data-right-panel-surface-content]` and what is inside). The frame of that panel is an overlay
  (`[data-workspace-area=panel]::after`, `pointer-events:none`); keep it that way, and keep the
  `[role=separator]` at the panel's left edge reachable.
- Leave the top left 80×40 px free of art: the desktop app puts its window buttons there. The
  sidebar window starts at y 52 and the header strip moves right when the sidebar is collapsed.
- Scrollbars are 8 px wide and must not cut a frame: give a framed scroller padding or put the
  frame on a parent.
- `00-base` sets two global rules: `*{border-radius:0!important;box-shadow:none!important}`. The
  game has no rounded cards and no soft shadows. When you do want a radius or a glow, write it
  with `!important`; any selector of yours outranks `*`.
- `body` carries the game's text shadow (`--sh`) and it inherits everywhere. On a light surface
  (parchment) set `text-shadow:none`.
- The app's own rules lose to yours only with `!important` when they set the same property.
  Check with a screenshot, not by reading.
- Write attribute selectors without quotes where the value is a plain word
  (`[data-slot=sidebar-inner]`), use `#0000` for transparent, and nest (`&:hover{…}`): T3 keeps
  nested rules and each saves characters.
- Comments are free: the build strips them.

### Build and shoot with your own instance

```bash
node tools/build.mjs                                   # prints the report; errors name the file and the macro
node tools/demo.mjs shot theme/wow-azeroth.json thread rich --instance <your-name>
```

Shots land in the instance's folder unless you pass `--out <dir>`; read the `.jpg`, crop the
`.png` when you need to see pixels. `docs/harness.md` lists the views and the `eval` and `run`
commands. The harness browser now shows scrollbars. To build a private variant without touching
`theme/`: `node tools/build.mjs --out /some/dir --id <name>` and shoot `/some/dir/<name>.json`.

### Budget

`src/budget.json` holds the plan, in characters after minifying: data URIs 38,000; `00-base`
9,000; `20-sidebar` 9,000; `30-chat` 11,000; `40-composer` 9,000; `50-panels` 6,000;
`60-overlays` 8,000; `70-fx` 6,000; spare 4,000. Going over your number is a build warning, not
an error; over 100,000 in total is an error. `theme/report.txt` shows where you stand after every
build (it is written on a failed build too).

What costs: every atlas layer is about 70 characters, so a three-slice is about 220 and the
parchment about 330. Define a face once as a custom property and use `var()`. Atlas art costs
no data budget; a data URI costs 1.33 characters per byte, once, however often it is used.

### Shared tokens (on `:root`)

| Token | Value | For |
| --- | --- | --- |
| `--g` | `#ffd100` | names, titles, control labels and icons |
| `--gy` | `#b3b3b3` | quiet text |
| `--ink` | `#2e1f0f` | text on parchment |
| `--nv` | `#11141d` | tooltip navy |
| `--dk` | `#0b0b0b` | near-black panel |
| `--sh` | `1px 1px 0 #000` | the game's text shadow |
| `--f` | Friz Quadrata if installed, else the embedded face, then Optima, Palatino, Georgia | interface font (also set as `--font-sans`) |
| `--font-mono` | the app's own | code; `code, pre, kbd, [data-language], [data-inline-code], .xterm` are pinned to it |
| `--A` | `var(--theme-background-image,none)` | the atlas; what every atlas macro expands to |

Content text is white, from the colour roles in `src/colors.json`; terminal, file tree and diff
take their colours from the roles only.

### Shared primitives (on `:root`)

Frames, used as `border-image` (give the element `border:<width> solid #0000`):

| Property | Art | Use |
| --- | --- | --- |
| `--metal` | metal window frame with title strip, 2x | `border-width:22px 6px 6px 3px;border-image:var(--metal)`; fill with `background:var(--rock) padding-box #191611` |
| `--inset` | inset bevel | `border-image:var(--inset)` on any border, 6 px drawn |
| `--tip` | tooltip rim | `border:5px solid #0000;border-image:var(--tip);border-radius:5px!important;background:var(--nv)` |
| `--dlg` | dialog frame with corner studs, 2x | `border:12px solid #0000;border-image:var(--dlg);background:var(--marble) padding-box var(--dk)` |
| `--bub` | chat bubble, 2x, centre filled | `border:16px solid #0000;border-image:var(--bub)` |

Fills, bands and faces, used as `background` (end the list with a fallback colour where one helps:
`background:var(--btn),#620201`):

| Property | Art | Notes |
| --- | --- | --- |
| `--rock`, `--marble` | stone and black marble tiles | add `padding-box` to keep them inside a frame |
| `--parch` | torn parchment, any size | the element needs `border:solid #0000;border-width:10px 0` and 8 to 30 px of padding left and right, at most 30 px top and bottom |
| `--btn`, `--btnp`, `--btnh` | red button, pressed, hover glow | `border:solid #0000;border-width:0 6px`; hover is `background:var(--btnh),var(--btn)` |
| `--drop`, `--edit` | dropdown field (arrow on the right), edit box | same border as the button |
| `--chk`, `--chkd` | check box and its check mark | square boxes |
| `--tab`, `--taba` | options tab, active | `border-width:0 4px` |
| `--sel`, `--hov` | gold selection band, hover band | stretch to the box |
| `--div` | 2 px gold divider | sits on the bottom edge of the box |
| `--thumb`, `--track` | scrollbar thumb and track | already applied to every scrollbar |

Already applied by `00-base` (restyle through your own file, do not copy): the wallpaper and the
cleared layers; the sidebar window (`[data-slot=sidebar-inner]>div::before`, title strip at
y 52 to 74, empty: the sidebar part writes the title); the header strip (`[data-chat-header]::before`);
the right panel frame; the terminal drawer window; settings as a metal window; popups, details
card and composer with the tooltip rim; dialogs; a plain parchment on assistant messages and a
bubble on user messages; red buttons on `button` with class `bg-primary`, `border-input` or
`bg-destructive` and on `[data-slot=inline-button]`; borderless buttons as gold icons that turn
white on hover; selects, inputs, switches and checkboxes; right panel tabs; the selected and
hovered sidebar row; scrollbars.

## Sprite macros

A macro is `%name(group/name …)` in a CSS value. The sprite is `group/name` from
`assets/manifest/<group>.json`, or a name defined in `src/art.json`. Using a macro is what puts
a sprite in the atlas or in the data URIs; nothing is declared elsewhere. `k` is CSS pixels per
stored pixel and defaults to 1 ÷ the sprite's density (0.5 for 2x art); `h=28` or `w=120` sets
the drawn size instead. `#part` picks a piece of a sliced sprite: rows `#t #m #b`, columns
`#l #c #r`, cells `#tl #tc #tr #ml #mc #mr #bl #bc #br`.

| Macro | Gives | Technique |
| --- | --- | --- |
| `%spr(g/n [k])` | `width;height;background` declarations for a fixed-size sprite | T2 |
| `%at(g/n [k])` | the same sprite as one background layer, at the box's top left | T2 |
| `%fit(g/n[#part])` | one layer that stretches the sprite over the box | T3 |
| `%top(…[#part] [k])`, `%bot`, `%lft`, `%rgt` | one layer: the sprite along that edge, full length, `k` thick | T7 |
| `%v3(g/n [k\|w=N])` | three layers: top cap, bottom cap, stretched middle | T7 |
| `%h3(g/n [k\|h=N])` | three layers: left cap, right cap, stretched middle | T7 |
| `%img(g/n)` | `var(--uN)`, the sprite as a data URI defined once on `:root` | T4, T5 |
| `%9(g/n [k] [fill] [out] [round\|stretch\|repeat\|space])` | a whole `border-image` value with the manifest's slices; `out` adds the manifest's outset; default `round` | T4 |
| `%9w(g/n [k])` | the matching border widths | T4 |
| `%tile(g/n [k])` | `var(--uN) 0 0/W H`, a repeating tile layer | T5 |
| `%w(g/n [k])`, `%h(…)`, `%n(g/n key [k])` | a plain number: width, height, or `t r b l` slice, `ot or ob ol` outset | sizes |
| `%wall()` | the wallpaper declarations for `body`; `%wallcolor()` its mean colour | T1 |
| `%data(path)` | a file as `url(data:…)` (fonts) | |

One of each kind:

```css
.a::before{content:"";position:absolute;%spr(quest/questnormal 0.5)}         /* fixed sprite */
.b{background:%fit(controls/list-active),%fit(controls/list-hover)}          /* stretched, composed */
.c{background:%h3(controls/red-button h=28),#620201;border:solid #0000;border-width:0 6px}
.d{border:16px solid #0000;border-image:%9(frames/chat-bubble fill)}         /* nine-slice from a data URI */
.e{background:%tile(frames/rock-tile)}                                       /* tile from a data URI */
.f{height:calc(%h(controls/divider-questlog)*1px)}                           /* a number */
```

Layers compose: a macro's layers can sit in one `background` list with others and with a final
colour. Macros are not read inside strings, comments or `url()`, and cannot be nested.

## `src/art.json`

```json
{
  "wallpaper": { "file": ["first choice.jpg", "fallback.jpg"], "width": 3200, "height": 1800,
                 "multiply": 0.66, "saturate": 0.9, "vignette": 0.45, "vignetteInner": 0.35 },
  "atlas": { "quality": 90, "gutter": 16 },
  "sprites": { "group/name": { … } }
}
```

Wallpaper: cover-cropped to `width`×`height` (optional `focus: [x, y]` in 0 to 1), then
`saturate`, `multiply` (darken), optional `tint`, and a vignette that reaches `vignette` at the
corners and starts `vignetteInner` of the way out. Atlas: `quality`, `alphaQuality` (default
100), `effort`, `gutter` (at least 16), `maxSize` (default 4096), `targetBytes` (default 4 MB,
a warning).

Per sprite, all optional, applied in this order:

| Option | Does |
| --- | --- |
| `from` | makes a new sprite under this key from a manifest sprite (`"my/parch": {"from": "frames/parchment-panel", …}`) |
| `crop: [x, y, w, h]` | cuts a region |
| `squeeze: {from: {top,right,bottom,left}, to: {…}}` | resamples the four border bands to new sizes and sets the slices to `to` |
| `resize` | a factor, or `{ "w": n }` / `{ "h": n }`; `kernel` picks the filter |
| `saturate`, `darken`, `tint: "#rrggbb"`, `opacity` | colour changes |
| `slice: {top,right,bottom,left}` | overrides the manifest's slices (in stored pixels, after the steps above) |
| `density` | stored pixels per CSS pixel, when the manifest's is wrong for this use |
| `kind` | `"tile"` lets `%tile()` take a sprite the manifest does not call a tile |
| `extrude: n` | repeats the edge pixels n px into the gutter, for an opaque sprite stretched very far |
| `uri` | the data URI encoding: `{ "format": "webp"\|"avif"\|"png", "quality", "lossless", "nearLossless", "alphaQuality", "chroma", "colours" }`; default lossless WebP |

### Choosing an encoding

```bash
node tools/build.mjs --try frames/dialog-gold
```

prints bytes, characters and pixel error for lossless and lossy WebP, AVIF and PNG at several
qualities and writes `theme/try-frames-dialog-gold.png`, each one drawn on dark and on light at
2x. Take the smallest that looks right, then set `uri` in `src/art.json`. AVIF with alpha works
in T3 and wins from about 100×100 px up; small sprites are smaller as lossless WebP.

## How the atlas is laid out

The wallpaper sits in the middle. Sprites used by `%top`, `%bot`, `%lft`, `%rgt`, `%v3` and
`%h3` sit on the atlas's rim (a top cap on the bottom edge, a bottom cap on the top edge, a left
cap on the right edge, a right cap on the left edge: see T7 in `docs/techniques.md`). Everything
else is packed in rows under the wallpaper. Every sprite has a 16 px transparent gutter; the
packer checks for overlaps and fails if a side would pass 4096 px or the file 16 MB.

## What fails the build

Unknown sprite (with the nearest names), a macro used on the wrong kind of sprite, an unknown
macro, a backslash outside a quoted string, a `url()` that is not `data:` or `#id`, `@import`,
`image-set(`, more than 100,000 characters, an atlas over 16 MB or wider than 4096 px. Budget
overruns and an atlas over 4 MB are warnings.

## The embedded font

`tools/make-font.py --upem 400` builds `assets/fonts/azeroth-ui.woff2` from Artifika (SIL OFL
1.1, see `assets/fonts/README.md`): ASCII plus `æøåÆØÅäöüÄÖÜéèáíóú’“”–—…•·`, no hinting or
kerning, the capital I redrawn with shorter serifs. It needs Python with `fonttools` and
`brotli`. Friz Quadrata is never embedded; it is used through `local()` when installed.
