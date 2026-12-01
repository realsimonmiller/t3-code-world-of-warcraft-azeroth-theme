# Azeroth: a World of Warcraft theme for T3 Code

T3 Code as the original World of Warcraft game screen, built from the game's own 1.12 interface
art instead of CSS imitations of it. Every frame, button, bar, icon and quest mark is the real
texture, drawn at its original size and pixel-exact on high-density screens.

![A conversation in the Azeroth theme](screenshots/thread.jpg)

| | |
| --- | --- |
| ![A new thread](screenshots/new.jpg) | ![A long reply](screenshots/rich.jpg) |
| ![Right panel and terminal](screenshots/panels.jpg) | ![An approval request while the agent works](screenshots/approval.jpg) |
| ![A question from the agent](screenshots/input.jpg) | ![Settings](screenshots/settings.jpg) |
| ![The cast bar while the agent works](screenshots/working.jpg) | ![The moment a turn finishes](screenshots/quest-complete.jpg) |

Close up, at the size a 2x screen shows it:

![The action bar](screenshots/detail-action-bar.png)

| | |
| --- | --- |
| ![The Quest Log sidebar](screenshots/detail-quest-log.png) | ![A reply as quest text, with a code block as a tooltip](screenshots/detail-quest-text.jpg) |

## What each part becomes

| T3 Code | In the theme |
| --- | --- |
| Sidebar | The Quest Log window: the book in the portrait ring, the title bar, the red close button in its socket, the list on one large dark stone picture with the game's scroll bar in its channel (arrows in their sockets, grey when there is nothing to scroll), the footer as a row of joined red panel buttons where the game has Abandon Quest. It is at least 300 px wide and can be dragged wider |
| Threads | Quests, with the game's marks for their state (see below) |
| Replies | Quest text on parchment in the tooltip border, headings in the quest title face |
| Your messages | Say bubbles |
| Code blocks | Game tooltips |
| Changed files | Quest reward slots |
| Approval requests | The game's pop-up with the warning sign and red buttons |
| Composer | The chat edit box over the stone action bar, on the bottom edge of the window as in the game, with the gryphons and the experience bar; the model picker and access mode are the game's drop-downs |
| Right panel | A book window with the game's tabs |
| Terminal | The chat frame with chat tabs |
| Menus, tooltips, dialogs | The game's drop-down lists, tooltips and dialog boxes |
| Settings | The options window: check boxes, drop-downs, sliders and panel buttons |

### What changes with a thread's state

| State | In the sidebar | On the screen |
| --- | --- | --- |
| Working | Grey `?` | A cast bar fills above the composer, naming a spell from the game with every cast |
| Finished while you watch | Gold `?`, the title in the quest log's green | "Quest Complete" appears as the game's zone text, with a star flash |
| Pinned | The pin in the purple of an epic item | |
| Needs approval or an answer | Gold `!` | The request, in the game's dialog frame, gets a pulsing gold rim |
| Failed | Skull | The game's low-health red glow pulses at the window edges |

All motion respects the reduced-motion setting.

## Versions

The same interface over six backgrounds. Hallowfall is the main theme; the others use Blizzard's
World of Warcraft Classic launch art (3840x2160, scaled to the theme's 3200x1800) and the throne
room of the Imperial Chamber.

| | | |
| --- | --- | --- |
| ![Hallowfall](screenshots/versions/hallowfall.jpg) **Azeroth: Hallowfall** | ![Thousand Needles](screenshots/versions/thousand-needles.jpg) **Azeroth: Thousand Needles** | ![Westfall](screenshots/versions/westfall.jpg) **Azeroth: Westfall** |
| ![Andorhal](screenshots/versions/andorhal.jpg) **Azeroth: Andorhal** | ![C'Thun](screenshots/versions/cthun.jpg) **Azeroth: C'Thun** | ![Imperial Chamber](screenshots/versions/imperial-chamber.jpg) **Azeroth: Imperial Chamber** |

Each version is its own pair of files in `theme/`: `wow-azeroth.json` (Hallowfall),
`wow-azeroth-thousand-needles.json`, `-westfall`, `-andorhal`, `-cthun` and `-imperial-chamber`,
each with the `.webp` of the same name.

## Install

Needs T3 Code 0.1.11 or later (the theme is about 96,000 characters of CSS; older versions stop
at 50,000).

Copy a version's two files from `theme/` into T3's themes folder and pick it in Settings,
Appearance (**Azeroth: Hallowfall** for the main one):

```sh
mkdir -p ~/.t3/userdata/themes
cp theme/wow-azeroth.json theme/wow-azeroth.webp ~/.t3/userdata/themes/
# or every version:
cp theme/wow-azeroth*.json theme/wow-azeroth*.webp ~/.t3/userdata/themes/
```

### The experience bar as the context window

The experience bar above the action bar shows how much of the thread's context window is used, once T3
draws that meter: open the thread details panel, then **Choose what to show → Context window** (it
comes with Usage limits; T3 shows both only when usage details are turned on). Up to half the window
fills the bar with the game's purple experience; past half, the rested blue fills over the purple from
the left, so a full window is a full blue bar (a 1M window: 500k purple, 1M blue). With the panel
closed or the item hidden, the bar stays the plain decoration. Hovering the bar shows T3's own tooltip
(beside the details panel).

### Milestone effects an agent can play

Besides Quest Complete at the end of every turn, the theme has three big effects an agent plays on
purpose, for a milestone. The agent ends its last reply with a fenced code block whose language names
the effect and whose one line names the milestone:

````
```fx-levelup
Tests all green
```
````

| Language | Effect |
| --- | --- |
| `fx-levelup` | gold flash, the burst turning behind, a pillar of light, **Level Up!** over the level-up bars |
| `fx-bosskill` | the window flashes red and shakes, the boss banner's skull on red lightning, **Victory!** |
| `fx-legendary` | orange flash, the legendary star glow, **Legendary!** and the dragon toast with the milestone as the item |

The block itself is not shown; the effect runs for 6 seconds over the window when the turn ends. It
plays once: not when the thread is opened later, and not again on later turns. It must be in the last
reply, at most 2 seconds before the turn ends (an agent that keeps working after writing it gets none).
Other themes show the block as a small code block.

## Fonts

The game uses Friz Quadrata for its interface and Morpheus for quest titles. Both are used when
they are installed. Neither can be shipped here, so the theme embeds a small subset of Artifika
(SIL Open Font License, see `assets/fonts/README.md`) as its interface face and falls back to
Cinzel, Optima, Palatino and Georgia.

## How it works

A T3 theme is one JSON file with up to 100,000 characters of CSS, plus one picture file. CSS in
a theme cannot load other files. The picture file here is therefore a sprite atlas: the world
behind the interface at the top, and every large piece of interface art below it. T3 exposes
that picture to CSS as a variable, so any element can show a piece of it. Small repeating pieces
travel inside the CSS as data. `PLAN.md` explains the technique, `docs/techniques.md` has the
recipes, and `docs/build.md` describes the build.

```sh
cd tools && npm install && cd ..
node tools/build.mjs          # writes theme/wow-azeroth.json and theme/wow-azeroth.webp
```

`tools/demo.mjs` runs a private copy of T3 with made-up data and takes the screenshots
(`docs/harness.md`). The cutting scripts (`tools/cut-vanilla-*.py`) rebuild `assets/sprites/v*`
from a 1.12 `Interface` folder placed at `assets/raw/vanilla`; that folder is not in this
repository.

## Art

This is a non-commercial fan project. World of Warcraft and all of its art are © Blizzard
Entertainment. This project is not affiliated with or endorsed by Blizzard.

- The interface art is the original 1.12 interface, cut with the texture coordinates from the
  game's own layout files and drawn as it is: not upscaled, not repainted. One piece is
  recoloured: the parchment behind replies is the 1.12 parchment tile, tinted to the tan of the
  quest log so that long text stays easy to read.
- The dark stone behind the quest list is not game art. The game's list pane is 304 × 98 pixels,
  far too small for a sidebar, and tiling it shows a grid. An image model (Seedream 4.7) was given
  that pane and painted one large texture in its style; `tools/make-questlog-stone.mjs` makes it
  greyscale, evens it out and darkens it to the pane's own levels.
- One piece is not from 1.12: the painting behind the interface is Blizzard's concept art of
  Hallowfall. The 1.12 files hold no picture large enough for a full screen (the largest scene
  is 512 × 284 pixels).
- T3 Code's own small icons are kept and coloured gold.
