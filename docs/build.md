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
- Scrollbars are the game's: **16 px wide**, a 16 px knob, 16 px up and down buttons at the ends.
  They must not cut a frame: give a framed scroller padding or put the frame on a parent.
  A scroll bar with nothing to scroll (`overflow:scroll`) shows the game's greyed arrows. A short
  scroller can add `animation:sbk linear both;animation-timeline:scroll(self)` (base): the knob
  then travels from one arrow to the other and the arrow at the end it has reached is greyed.
  Every scroll step restyles that scroller's children, so not for the conversation.
- Custom properties named `--u` plus one or two characters (`--u0` … `--ua` …) are the build's
  data URIs. Do not name your own that way.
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

### Drawing 1.12 art: native size, whole pixels

The `v*` groups (`vframes`, `vcontrols`, `vhud`, `vquest`, `vfx`, `vicons`) are 1x pixel art. The `made` group holds what is not game art: `made/questlog-stone`, the Quest Log's list background, painted by an image model from the game's list pane and prepared by `tools/make-questlog-stone.mjs` (it is drawn with `%lft`, as tall as the pane, with `image-rendering:auto`).

- **Draw it at k = 1** (one texture pixel to one CSS pixel), which is the macros' default for
  these groups. Never a fraction, never `h=`/`w=` that is not the native size.
- **The pixel rule.** On a whole-number screen density (2x, 3x) `00-base` sets
  `image-rendering:pixelated` on everything inside `body`, so each game pixel becomes a clean
  block; on other densities the browser smooths as usual. `img`, `video` and `canvas` (pictures in
  the conversation, the terminal) stay smooth.
- **Smooth where it must be:** add `image-rendering:auto` to the element (it inherits into its
  `::before`/`::after`). Use it for icons (64 px pictures drawn at 36 px or smaller, as the game
  does), soft glows, highlights stretched across a long row, gradients and full-window effects.
- **Nine-slices: `repeat` or `stretch`, never `round`** (uneven pixels). `%9()` picks for you on
  1.12 art: `stretch` when the manifest's notes say the edge is flat, `repeat` otherwise, and the
  build warns on `round`.
- **A three-slice's middle lies behind its caps**, across the whole padding box, and shows through
  whatever is clear in them. The red panel button's caps have a clear 2 px margin and round
  corners: give it transparent side borders of 4 px (`border:solid #0000;border-width:0 4px`), or
  the red middle shows outside its outline and squares its corners.
- **Atlas three-slices stretch their caps to the box's height** (`%h3`) or width (`%v3`): give
  the element the art's native height (a panel button is 22 px). For a strip that must repeat
  its middle, or keep its height in a taller box, use `%x3`/`%y3` (data URIs).
- **`%mid` and `%at` show neighbours** when the box is larger than the sprite (plus the 16 px
  gutter): keep such boxes at most the sprite's size.
- 1.12 data URIs are always lossless (the build picks the smaller of lossless WebP and PNG), and
  the atlas is stored at quality 96 so thin lines and grain survive.

### Build and shoot with your own instance

```bash
node tools/build.mjs                                   # prints the report; errors name the file and the macro
node tools/build.mjs --parts 00-base,30-chat           # only these files, when another part is mid-change
node tools/demo.mjs shot theme/wow-azeroth.json thread rich --instance <your-name>
```

Shots land in the instance's folder unless you pass `--out <dir>`; read the `.jpg`, crop the
`.png` when you need to see pixels (`--scale 2` is the default; check `--scale 1` too).
`docs/harness.md` lists the views and the `eval` and `run` commands. The harness browser shows
scrollbars. To build a private variant without touching `theme/`:
`node tools/build.mjs --out /some/dir --id <name>` and shoot `/some/dir/<name>.json`.

### Budget

`src/budget.json` holds the plan, in characters after minifying: data URIs 34,000; `00-base`
9,000; `20-sidebar` 9,000; `30-chat` 11,000; `40-composer` 9,000; `50-panels` 8,000;
`60-overlays` 11,000; `70-fx` 6,000; spare 3,000. Going over your number is a build warning, not
an error; over 100,000 in total is an error. `theme/report.txt` shows where you stand after every
build (it is written on a failed build too).

What costs: every atlas layer is about 70 characters, so a three-slice is about 220. Define a
face once as a custom property and use `var()`. Atlas art costs no data budget; a data URI
costs 1.33 characters per byte, once, however often it is used. A sprite used by two parts is
stored once.

### Shared tokens (on `:root`)

| Token | Value | For |
| --- | --- | --- |
| `--g` | `#ffd100` | names, titles, control labels and icons (GameFontNormal) |
| `--gy` | `#b3b3b3` | quiet text |
| `--ink` | `#2e1f0f` | text on parchment |
| `--nv` | `#11141d` | tooltip navy |
| `--dk` | `#0b0b0b` | near-black panel |
| `--sh` | `1px 1px 0 #000` | the game's text shadow |
| `--f` | Friz Quadrata if installed, else the embedded face, then Optima, Palatino, Georgia | interface font (also `--font-sans`) |
| `--fq` | Morpheus if installed, then Cinzel, Trajan Pro, then `--f` | quest titles, letters and books (QuestTitleFont, ItemTextFontNormal) |
| `--fc` | Arial Narrow, then Liberation Sans Narrow, Nimbus Sans Narrow, Roboto Condensed, Arial | chat, combat log, edit boxes, numbers (ChatFontNormal) |
| `--font-mono` | the app's own | code; `code, pre, kbd, [data-language], [data-inline-code], .xterm` are pinned to it |
| `--A` | `var(--theme-background-image,none)` | the atlas; what every atlas macro expands to |

Content text is white, from the colour roles in `src/colors.json`; terminal, file tree and diff
take their colours from the roles only. Sizes for chrome come from `docs/classic-pass.md`;
reading text stays at T3's size.

### Shared 1.12 pieces (on `:root`)

All at native size. **Frames** are `border-image` values with the background already in the
picture (`fill`), so set `background:none` under them. The frame always draws its own edge
width; your `border` width only says where the content starts.

| Token | Piece (native size) | Use exactly like this |
| --- | --- | --- |
| `--tip` | `vframes/tooltip-filled`, outer 8 px of each band kept: 32×32, 8 px edge, repeat | `border:5px solid #0000;border-image:var(--tip);background:none` (the game's text sits 10 px in: add `padding:5px`). Box at least 16×16. The fill is the game's see-through navy (73 %): under a menu or pop-up over busy content use `background:#000c padding-box` instead of `none`. |
| `--dlg` | `vframes/dialog-filled`, outer 16 px kept: 64×64, 16 px edge with the corner studs, repeat | `border:11px solid #0000;border-image:var(--dlg);background:none`. Box at least 32×32. Header plate: `vframes/dialog-header` (256×64, centred on the top edge, 12 px above it). |
| `--bub` | `vframes/chat-bubble-filled`, outer 16 px kept: 64×64, 16 px edge, repeat | `border:8px solid #0000;border-image:var(--bub);background:none`. Box at least 32×32. Tail: `vframes/chat-bubble-tail` (32×32). |
| `--sld` | `vcontrols/slider-border-filled`: 24×24, 8 px edge | `height:17px;border:solid #0000;border-width:6px 3px;border-image:var(--sld)` (OptionsSliderTemplate) |

**Faces** are `background` values (end the list with a fallback colour where one helps).

| Token | Piece (native size) | Use exactly like this |
| --- | --- | --- |
| `--btn` `--btnp` `--btnd` `--btnh` | `vcontrols/red-button-up`, `-down`, `-disabled`, `-highlight-alpha`: 80×22, caps 12, middle stretched | Applied by the base. Your own: `height:22px;border:solid #0000;border-width:0 1px;background:var(--btn)`; hover and focus `background:var(--btnh),var(--btn)`; pressed `var(--btnp)`; disabled `var(--btnd)`. The height must be 22. |
| `--drop` | `vcontrols/dropdown` rows 17 to 44: 104×28, caps 13; with `dropdown-button-up` (27×26) on the right cap | Applied by the base to `[data-slot=select-trigger]`. Your own: `height:28px;border:solid #0000;border-width:0 6px;padding-right:30px;background:var(--drop)` |
| `--edit` | `vcontrols/input`: 128×20, caps 8, middle repeats (data URIs) | `border:solid #0000;border-width:0 8px;background:var(--edit)`; the 20 px strip is centred in a taller box |
| `--chk` `--chkd` `--chkh` | `vcontrols/checkbox-up`, `checkbox-check`, `checkbox-highlight-alpha`: 32×32 files, 23×21 drawn, centred | `width:24px;height:22px;background:var(--chk)`; checked `background:var(--chkd),var(--chk)`; hover adds `var(--chkh)` first. Box at most 32×32. |
| `--rd` `--dot` | `vcontrols/radio-normal`, `radio-checked`: 16×16, centred | `width:16px;height:16px;background:var(--rd)`; checked `background:var(--dot)` |
| `--x` `--xp` `--xh` | `vcontrols/close-up`, `close-down`, `close-highlight-alpha`: 32×32, centred | `width:32px;height:32px;background:var(--x)`; hover `var(--xh),var(--x)`; pressed `var(--xp)` |
| `--sldt` | `vcontrols/slider-thumb`: 32×32 (12×19 drawn), centred | the thumb of a range input; box at most 32×32 |
| `--tab` `--taba` `--tabh` | `vcontrols/tab-inactive`, `tab-active` (64×32, caps 16), `tab-highlight-alpha` (stretched) | `height:32px;border:solid #0000;border-width:0 1px;background:var(--tab)`; selected `var(--taba)`; hover `var(--tabh),var(--tab)`. `--tabh` is blue: it is the game's own tab glow (`UI-Character-Tab-Highlight`, used by every 1.12 tab). Bottom tabs of a book window: `vcontrols/char-tab-*`, yours to declare. |
| `--sel` | `vcontrols/listbox-highlight-alpha`: gold, 128×16, stretched over the box | a selected row; add `image-rendering:auto` to the row when it is much longer than 128 px |
| `--hov` | `vcontrols/questlog-title-highlight-alpha`: white, 128×16, stretched | a hovered row (the quest log tints it by difficulty: lay a colour over it if you want that) |
| `--div` | `vcontrols/dialog-divider` art (193×16, caps 8 and 12, middle repeats) on the box's bottom edge | `background:var(--div)` on any box; the 16 px strip sits on its bottom edge |
| `--brk` | `vcontrols/horizontal-break`: 256×32, centred, the parchment ornament | `height:32px;background:var(--brk)` |
| `--thumb` `--track` | `vcontrols/scroll-knob` (16×16) centred in the thumb; a dark wash (1.12 draws no track) | applied by the base to every scrollbar |

Modern leftovers, still defined until the parts are joined, **do not use**: `--metal --inset
--rock --marble --parch`.

**Applied by `00-base`** (restyle through your own file, do not copy): the fonts; the wallpaper
and the cleared layers; the panel button on `button` with class `bg-primary`, `border-input` or
`bg-destructive` (not icon-sized ones) and on `[data-slot=inline-button]`, 22 px, 12 px Friz,
gold, white on hover, `#808080` when disabled; borderless buttons as gold icons that turn white
on hover; a 1 px gold focus ring on buttons, links, switches and tabs; edit boxes
(`[data-slot=input-control]`, `[data-slot=input-group]`, 14 px chat face); drop-downs
(`[data-slot=select-trigger]`, 10 px white); multi-line fields (`div.border-input`) in the tooltip
border; switches and check boxes as check boxes; scrollbars; the pixel rule. Each part draws its
own window.

## Sprite macros

A macro is `%name(group/name …)` in a CSS value. The sprite is `group/name` from
`assets/manifest/<group>.json`, or a name defined in `src/art.json` or `src/art/<part>.json`.
Using a macro is what puts a sprite in the atlas or in the data URIs; nothing is declared
elsewhere. `k` is CSS pixels per stored pixel and defaults to 1 ÷ the sprite's density (1 for
every `v*` piece); `h=28` or `w=120` sets the drawn size instead (not for 1.12 art).
`#part` picks a piece of a sliced sprite: rows `#t #m #b`, columns `#l #c #r`, cells
`#tl #tc #tr #ml #mc #mr #bl #bc #br`.

| Macro | Gives | Technique |
| --- | --- | --- |
| `%spr(g/n [k])` | `width;height;background` declarations for a fixed-size sprite | T2 |
| `%at(g/n [k])` | the same sprite as one background layer, at the box's top left | T2 |
| `%mid(g/n [k])` | one layer: the sprite at its own size, centred in the box (box at most the sprite's size) | T2 |
| `%fit(g/n[#part])` | one layer that stretches the sprite over the box | T3 |
| `%top(…[#part] [k])`, `%bot`, `%lft`, `%rgt` | one layer: the sprite along that edge, full length, `k` thick | T7 |
| `%v3(g/n [k\|w=N])` | three layers: top cap, bottom cap, stretched middle | T7 |
| `%h3(g/n [k\|h=N])` | three layers: left cap, right cap, stretched middle | T7 |
| `%x3(g/n [k] [top\|bottom])` | three layers from data URIs: left cap, right cap, middle **repeated**, all at native height, centred (or on the top or bottom edge) | T4, T5 |
| `%y3(g/n [k] [left\|right])` | the same vertically: top cap, bottom cap, middle repeated | T4, T5 |
| `%img(g/n)` | `var(--uN)`, the sprite as a data URI defined once on `:root` | T4, T5 |
| `%9(g/n [k] [fill] [out] [round\|stretch\|repeat\|space])` | a whole `border-image` value with the slices (a three-slice works too); `out` adds the manifest's outset; default `round`, and for 1.12 art `repeat` or `stretch` from the manifest's notes | T4 |
| `%9w(g/n [k])` | the matching border widths | T4 |
| `%tile(g/n [k])` | `var(--uN) 0 0/W H`, a repeating tile layer | T5 |
| `%w(g/n [k])`, `%h(…)`, `%n(g/n key [k])` | a plain number: width, height, or `t r b l` slice, `ot or ob ol` outset | sizes |
| `%wall()` | the wallpaper declarations for `body`; `%wallcolor()` its mean colour | T1 |
| `%data(path)` | a file as `url(data:…)` (fonts) | |

One of each kind:

```css
.a::before{content:"";position:absolute;%spr(vquest/quest-available)}            /* fixed sprite */
.b{background:%fit(vcontrols/listbox-highlight-alpha),#000}                      /* stretched, composed */
.c{height:22px;background:%h3(vcontrols/red-button-up);border:solid #0000;border-width:0 4px}   /* see below */
.d{border:5px solid #0000;border-image:%9(vframes/tooltip-filled fill)}          /* nine-slice from a data URI */
.e{background:%tile(vframes/dialog-bg)}                                          /* tile from a data URI */
.f{height:calc(%h(vcontrols/dialog-divider)*1px)}                                /* a number */
```

Layers compose: a macro's layers can sit in one `background` list with others and with a final
colour. Macros are not read inside strings, comments or `url()`, and cannot be nested.

## `src/art.json`

```json
{
  "wallpaper": { "file": ["first choice.jpg", "fallback.jpg"], "width": 3200, "height": 1800,
                 "multiply": 0.66, "saturate": 0.9, "vignette": 0.45, "vignetteInner": 0.35 },
  "atlas": { "quality": 96, "gutter": 16 },
  "sprites": { "group/name": { … } }
}
```

Wallpaper: cover-cropped to `width`×`height` (optional `focus: [x, y]` in 0 to 1), then
`saturate`, `multiply` (darken), optional `tint`, and a vignette that reaches `vignette` at the
corners and starts `vignetteInner` of the way out. Atlas: `quality` (96: lower smears the grain
and thin gold lines of pixel art), `alphaQuality` (default 100), `effort`, `gutter` (at least
16), `maxSize` (default 4096), `targetBytes` (default 4 MB, a warning).

Per sprite, all optional, applied in this order:

| Option | Does |
| --- | --- |
| `from` | makes a new sprite under this key from a manifest sprite (`"base/tip": {"from": "vframes/tooltip-filled", …}`); it stays 1.12 art if its source is |
| `crop: [x, y, w, h]` | cuts a region |
| `clear: [[x, y, w, h], …]` | makes rectangles transparent (pixels after the crop): for a sliver of a neighbouring pane that a cut left behind |
| `flatten: sigma`, `wrap: n` | a seamless tile from art that was never meant to repeat: `flatten` takes out brightness drift wider than about `sigma` pixels (grain and mean colour stay), `wrap` cross-fades the last `n` columns and rows into the first `n`, so the tile comes out `n` smaller each way and its edges meet. Give the result `"kind": "tile"` |
| `squeeze: {from: {top,right,bottom,left}, to: {…}}` | resamples the four border bands to new sizes and sets the slices to `to` (modern art only: it resamples) |
| `trim: {top,right,bottom,left}` | keeps the outer n pixels of each border band and drops the rest of the band: a smaller nine-slice, pixel-exact, for frames whose bands end in flat fill |
| `resize` | a factor, or `{ "w": n }` / `{ "h": n }`; `kernel` picks the filter (not for 1.12 art) |
| `saturate`, `darken`, `tint: "#rrggbb"`, `opacity` | colour changes |
| `slice: {top,right,bottom,left}` | overrides the manifest's slices (in stored pixels, after the steps above) |
| `density` | stored pixels per CSS pixel, when the manifest's is wrong for this use |
| `kind` | `"tile"` lets `%tile()` take a sprite the manifest does not call a tile |
| `extrude: n` | repeats the edge pixels n px into the gutter, for an opaque sprite stretched very far |
| `uri` | the data URI encoding: `{ "format": "webp"\|"avif"\|"png", "quality", "lossless", "nearLossless", "alphaQuality", "chroma", "colours" }`; default lossless WebP, and for 1.12 art the smaller of lossless WebP and PNG (leave it out) |

### Choosing an encoding

```bash
node tools/build.mjs --try frames/dialog-gold
```

prints bytes, characters and pixel error for lossless and lossy WebP, AVIF and PNG at several
qualities and writes `theme/try-frames-dialog-gold.png`, each one drawn on dark and on light at
2x. For modern art take the smallest that looks right, then set `uri`. For 1.12 art do nothing:
lossy encodings smear pixel art, so the build stays lossless and warns if `uri` asks otherwise.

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
overruns, an atlas over 4 MB, `round` on 1.12 art and a lossy data URI of 1.12 art are warnings.

## The embedded font

`tools/make-font.py --upem 400` builds `assets/fonts/azeroth-ui.woff2` from Artifika (SIL OFL
1.1, see `assets/fonts/README.md`): ASCII plus `æøåÆØÅäöüÄÖÜéèáíóú’“”–—…•·`, no hinting or
kerning, the capital I redrawn with shorter serifs. It needs Python with `fonttools` and
`brotli`. Friz Quadrata is never embedded; it is used through `local()` when installed.
