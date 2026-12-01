# Plan: Azeroth, a World of Warcraft theme for T3 Code

Status: in progress. This file is the working plan; the checkboxes at the bottom show where we are.

## 1. Goal

Turn T3 Code into the World of Warcraft game screen, built from Blizzard's real interface art
instead of CSS imitations of it.

The starting point is the Azeroth theme in [zolem/t3-themes](https://github.com/zolem/t3-themes/tree/main/themes/azeroth).
Its idea is right (quest log sidebar, parchment replies, action bar composer). Its execution is
flat: every frame, icon and gryphon is a CSS gradient or a hand-drawn SVG, and the background is a
generated silhouette. Its README says so itself: "No game art is used."

Ours uses the game's own textures: the metal and gold window frames, quest parchment, red panel
buttons, tooltip borders, chat bubbles, the action bar and its gryphons, quest `!` and `?` icons,
the cast bar, and a real Azeroth vista behind it all.

- Theme id: `wow-azeroth`. Name: `Azeroth`. Appearance: dark.
- Art era: **the original 1.12 interface.** Simon supplied the game's own 1.12 interface files on
  27 Nov 2026 (every texture, 2,684 icons, and the game's layout code) and wants them used
  wherever possible. They are the first choice for every piece. The art is drawn for 1x, so it is
  shown at its native size and is softer on a 2x screen than modern art would be; that is the
  authentic look and we do not upscale or repaint it. Modern-era art (cut during the groundwork)
  fills a gap only where 1.12 has nothing, and each such gap is listed in the README.

## 2. What T3 allows, and how we get real art past it

Read from T3 0.1.11's own theme guide and client code:

| Limit | Consequence |
| --- | --- |
| `css` holds 100,000 characters (50,000 on v0.1.10 and older) | We target 100,000, so the theme needs T3 0.1.11 or later. |
| `url()` only takes `data:` or `#id`; no `@import`, `image-set()`, `src()` | Art must be inlined as data URIs or come from the one background file. |
| A declaration with a backslash outside a quoted string is dropped | No CSS escapes outside strings. The build fails on one. |
| One image file per theme: `<id>.jpg`, `.png` or `.webp`, up to 16 MB | See the atlas technique below. |
| CSS can't reach terminal text, file tree or diff internals | Color roles only for those. |
| The right panel's browser is a native view | No transforms or margins on that panel. |

### The atlas technique (the core idea)

T3 loads the theme's image file as a blob and sets `--theme-background-image: url("blob:…")` on
`<html>`. That variable works in any property that takes an image, on any element. So the one
file does not have to be only a wallpaper. We ship a **sprite atlas**: a WebP with alpha that holds
the wallpaper plus every large piece of interface art.

| # | Technique | Used for |
| --- | --- | --- |
| T1 | **Wallpaper from the atlas.** The wallpaper sits at the top of the atlas. `background-size: max(100vw, 100vh × W / Hw) auto` with a computed y offset gives true cover and centre. The sprites sit below the wallpaper, past the bottom of the window. | The world behind the interface |
| T2 | **Fixed-size sprite.** An element or pseudo-element sized to the sprite: `background: var(--theme-background-image) -x -y / W H no-repeat`. | Gryphons, quest icons, portrait rings, ornaments, cast bar spark |
| T3 | **Stretched sprite.** `background-size: (W/w × 100%) (H/h × 100%)` and `background-position: (x/(W−w) × 100%) (y/(H−h) × 100%)` make one sprite fill any box exactly, with nothing else from the atlas showing. Works on the element itself, in several layers. | Parchment, cast bar, banners, action bar, full-screen effects |
| T4 | **Nine-slice from a data URI.** Small border textures as WebP data URIs in a custom property, applied with `border-image`. | Window frames, tooltips, chat bubbles, buttons |
| T5 | **Tile from a data URI.** A small seamless tile as a repeating background. | Stone and dark panel fills |
| T6 | **Nine-slice from the atlas edge** (optional). `border-image-source` can be the atlas itself: its outer edge then forms one high-resolution frame at no CSS cost. Only if T4 quality falls short. | The main window frame |

Budget (`src/budget.json`): 61,000 characters for rules, 38,000 for data URIs, 1,000 spare. Atlas target under 4 MB.

## 3. Where the art comes from

- **Interface textures:** the 1.12 `Interface/` folder Simon supplied (`assets/raw/vanilla`, not in
  git), cut with the texture coordinates from the game's own FrameXML layout code into the
  `v*` sprite groups. The groundwork's modern-era cuts (from wago.tools, groups without the `v`)
  remain as gap fillers.
- **Layout facts** (sizes, colours, which font where): Blizzard's interface code,
  [Gethe/wow-ui-source](https://github.com/Gethe/wow-ui-source). We calibrate from the source,
  not from memory.
- **Wallpaper:** official Blizzard key art or wallpaper of an Azeroth vista.
- **Fonts:** the game uses Friz Quadrata (interface) and Morpheus (quest titles). Friz Quadrata is
  a commercial typeface, so it is not embedded. The theme uses it when it is installed and falls
  back to Optima, Palatino and Georgia.

`assets/sprites/` holds the cropped pieces the theme uses, and `assets/manifest.json` records
where each came from. Bulk downloads stay out of git (`assets/raw/`).

This is a non-commercial fan project. World of Warcraft and its art are © Blizzard Entertainment.
The README carries that notice, and the repo is not affiliated with or endorsed by Blizzard.

## 4. The design: what each part of T3 becomes

| T3 part | Becomes | Real art | Technique |
| --- | --- | --- | --- |
| Window background | The world: an Azeroth vista with a soft vignette | Key art | T1 |
| Sidebar | Quest Log window: metal frame, portrait ring in the corner, title plate | Metal frame, portrait ring, rock fill | T4, T5, T2 |
| Project header | Zone header in the quest log, with the collapse button | Quest log header art | T2/T3 |
| Thread row | A quest: title in quest yellow, branch and time as the quest's tags | Quest icons | T2 |
| Selected thread | The highlighted quest line | Quest highlight bar | T3 |
| Sidebar search, footer | Search box and the micro-menu buttons | Search border, micro buttons | T4 |
| Chat header | Window title bar: breadcrumb as chat-style tabs, title in gold | Frame header art | T4 |
| Assistant message | Quest text on parchment, dark ink, quest-title headings | Quest parchment | T3 |
| User message | A chat bubble ("say") | Chat bubble nine-slice and tail | T4 |
| Work log rows | Combat log lines | Colour and small icons | CSS |
| Code block | An item tooltip: dark panel, gold-white border, language as the item name | Tooltip nine-slice | T4 |
| Changed files card | Quest rewards: "Rewards" heading and item slots | Item slot border | T4 |
| Approval request | A gossip dialog with Accept and Decline | Gold dialog frame, red buttons | T4 |
| Composer | Chat edit box over the main action bar, gryphons at both ends, buttons in action slots | Action bar, gryphons, slot frames | T3, T2 |
| Under the composer | Experience bar | XP bar art | T3 |
| Thread details card | Objective tracker | Objective header line | T3 |
| Right panel | A second window (spellbook style) with real tabs | Metal frame, tab art | T4 |
| Terminal drawer | Chat frame showing the combat log, with chat tabs | Chat tab art | T4 |
| Menus, popovers, tooltips | Game tooltips and dropdowns | Tooltip nine-slice | T4 |
| Dialogs | Gold dialog box with a header plate | Dialog frame, header plate | T4 |
| Settings | Game options panel | Options frame art | T4, T5 |
| Buttons | Red panel buttons; hover glow, pressed, disabled | Red button | T4 |
| Switches, selects, inputs | Check buttons, dropdowns, edit boxes | Checkbox, dropdown, edit box art | T4/T2 |
| Scrollbars | The game's scrollbar thumb | Scrollbar art | T4 |
| Icons | Kept as T3's icons, recoloured gold, heavier stroke | none | CSS |

### What changes with a thread's state

| State | In the sidebar | On the screen |
| --- | --- | --- |
| Working | Silver `?` (quest in progress) | A real cast bar fills above the composer, with its spark |
| Finished while you watch | Gold `?` (ready to turn in), title in the quest log's green, row flashes once | A "Quest Complete" banner in the level-up art rises and fades |
| Needs approval or input | Gold `!` | The approval dialog gets the action-button proc glow |
| Failed or rate limited | Red skull | The game's low-health red vignette pulses at the screen edges |

All motion sits behind `prefers-reduced-motion`.

## 5. Repo layout

```
PLAN.md                  this file
README.md                description, screenshots, install
theme/wow-azeroth.json   the built theme (what T3 installs)
theme/wow-azeroth.webp   the built atlas
src/colors.json          T3 colour roles
src/css/NN-<part>.css    CSS source, one file per part of the app
src/art.json, src/art/<part>.json  options for the sprites the base and each part use
assets/sprites/          cropped pieces of real art, listed in assets/manifest/<group>.json
assets/raw/              bulk downloads (not in git)
tools/                   build (atlas packer, data URIs, bundler, checks) and the demo harness
docs/                    DOM hooks for this T3 version, interface reference notes, harness guide
screenshots/             shots for the README
```

`tools/build` packs the atlas, expands sprite macros in the CSS, inlines data URIs once each as
custom properties, minifies without touching strings, and fails on a backslash, a forbidden
`url()`, or more than 100,000 characters.

## 6. How we check our work

T3's guide says the agent "cannot see the result". We get around that with a private demo copy of
T3 on the box: its own data folder (never `~/.t3`), a fake project with three seeded threads, and
headless Chrome taking screenshots of every view and state. Each sub-agent gets its own copy and
port so parallel work never collides. The demo applies the theme through T3's real theme path, so
T3's CSS filter is exercised.

Checklist before calling it done: every sidebar row variant; new-thread screen; thread with details
card; right panel open (diff and file); terminal open; menu, tooltip, dialog, settings; each thread
state; 1280 px and 1920 px wide; reduced motion; text contrast on every surface; code stays
monospace; no art cut by scrollbars.

## 7. Phases and who does what

Sub-agents run in parallel within a phase. Each owns its own files.

1. **Groundwork** (parallel)
   - Harness: demo copy, screenshot and probe tools, proof that T1 to T6 work in the real app.
   - Interface art: fetch and crop the frames, buttons, icons and bars; write the manifest.
   - Wallpaper: find official Azeroth vistas, shortlist, recommend one.
   - Reference: sizes, colours and fonts from Blizzard's interface code; reference screenshots.
2. **Foundation** (one agent, then review): build tool, atlas, colours, fonts, wallpaper, the shared
   frame, button, input and scrollbar primitives.
3. **Parts** (parallel, one CSS file each): sidebar; header and conversation; composer and action
   bar; right panel and terminal; menus, dialogs and settings.
4. **State effects**: cast bar, Quest Complete, proc glow, low-health vignette.
5. **Review and polish**: independent visual critique against real game screenshots, the checklist
   in section 6, budget squeeze, fixes.
6. **Ship**: README with screenshots and install steps, final build, commit.

## 8. Risks

| Risk | Answer |
| --- | --- |
| A sprite bleeds into its neighbour when scaled | Transparent gutters around every sprite |
| CSS runs past 100,000 characters | Data URIs are the first thing to shrink: smaller, lossier, or moved to the atlas |
| T3 renames a hook | Stable selectors first; surveyed hooks listed in `docs/hooks.md` |
| Large atlas slows first paint | Keep it under 4 MB; fallback colours under every textured surface |
| Friz Quadrata not installed | Fallback stack tuned with metric overrides so rows don't clip |
| Art licensing | Fan project notice; no commercial fonts embedded; nothing pushed public until Simon says so |

## 9. Progress

- [x] Reference theme studied, T3 limits read from the app itself
- [x] Atlas technique confirmed in T3's client code (`--theme-background-image` is a plain `url()` variable on `<html>`)
- [x] Phase 1: groundwork (harness, 508 sprites cut from current game files, wallpaper chosen: the Hallowfall concept painting, interface reference notes)
- [x] Phase 2: foundation (build tool, atlas, fonts, wallpaper, shared frames and controls)
- [x] Phase 3, round 1: structure of every part, built on modern-era art
- [x] Phase 3, round 2: every part re-skinned with the 1.12 art; each part now owns its own window, the base keeps fonts, world, tokens and generic controls
- [x] Phase 4: state effects (cast bar, zone-text "Quest Complete", rim glow for requests, edge-only low-health glow)
- [x] Phase 5: review and polish (joined review: scrolled replies no longer show through the composer; independent review: 16 findings, all worked through by the part authors and re-checked on the joined build)
- [x] Phase 6: `theme/` built after the polish round and Simon's first remarks (84,787 of 100,000 characters, atlas 1.2 MB), README with fresh screenshots. Not pushed and not installed anywhere until Simon says so.
- [x] Simon's remarks on the first pictures: close button centred in its socket, title centred, header kept inside the frame line, Quest Log at least 300 px wide, stone texture behind the list, composer and action bar on the bottom edge of the window
- [x] Simon's second remarks: the list's stone as one large picture, painted by an image model from the game's list pane (no more tiling); search and tools end with the list, clear of the column with the X and the scroll bar; X half a pixel right of the game's own place
- [x] Simon's third remarks: the Quest Log's scroll bar as in the game: the list channel's own upper socket with its closing line and two nails, the arrows always in their sockets (grey when there is nothing to scroll or an end is reached), the knob travelling the whole channel
- [x] Simon's fourth remark: the Quest Log's bottom bar: T3's four buttons as one row of joined red panel buttons that fills the first socket like the game's Abandon Quest (no red between them, no empty remainder); the same clean edges and round corners on every red panel button in the theme
- [x] Simon's laptop (the desktop app, a 14 inch screen scaled 144 %): the Quest Log's search row, close button and the header's middle pieces follow the top bar's height (40 px in the desktop app, 52 in the browser) instead of assuming 52; T3's update button is a red panel button over the bar's last socket, where the game has Exit; the alert sign stands beside the heading when a confirmation holds a list (the update dialog); a stone-coloured backing under the frame's joints, so no hairlines show at fractional scaling.
- [x] Simon's sixth remarks, checked on the nightly build (the harness can now drive it): the Nightly label as the minimap's zone name plate with the moon of the day and night dial in its socket; the model menu's last row as the game's radio buttons (Standard, Fast), check button (Ultracode) and gold text (access); the cast bar's name 2 px higher, in the middle of the bar; the new-thread composer on the bottom edge on the nightly too.
- [x] Simon's seventh remarks: queued messages (written while the agent works) stand on a see-through wash of black, thinner than the work log's; the cast bar shows the name of a spell from the game instead of "Working", a new one with every cast (fifty at first, forty now, starting with Shadow Bolt), centred in the bar and held through the green flash at the end
- [x] Simon's eighth remark: a done thread's title and its (Done) tag stand in the quest log's green (QuestDifficultyColor standard, #40bf40); white when hovered or selected as in the game, where the selection band takes the title's colour (a green band for a done thread, which also flashes green when it finishes)
- [x] Simon's ninth remarks: a pinned thread's pin in the epic item purple (#a335ee), white while hovered (unpin); the account tag on a provider icon (e.g. "CP") round again as in T3, the one exception to the theme's square corners
- [x] Simon's tenth remark: the experience bar follows the thread's context window (T3's meter from the thread details panel, moved onto the bar): up to half the window in the XP purple, past half the rested blue over it from the left (500k purple, 1M blue for a 1M window); the plain decoration when the meter is not shown
- [x] Simon's eleventh remark: three milestone effects an agent plays on purpose with a marker block in its last reply (fx-levelup, fx-bosskill, fx-legendary), over the whole window for 6 s, once; Quest Complete untouched. The cast bar has forty spells now (ten of the plainer ones left out) to make room
