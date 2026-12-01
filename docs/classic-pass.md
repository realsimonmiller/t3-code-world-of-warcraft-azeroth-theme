# Round two: the 1.12 art

The person who owns this theme supplied the original game interface, version 1.12, and wants it
used wherever possible. Round one built every part's structure on modern-era art. Round two
swaps the art. Everything in `docs/authors.md` still holds (your files, your budget, your own
instance and out folder, the bar, the report); this page adds what is new.

## The rule

Every sprite in your part comes from a `v*` group (`vframes`, `vcontrols`, `vhud`, `vquest`,
`vfx`, `vicons`): the person's own files, cut with the game's own texture coordinates. A
modern-era sprite (a group without the `v`) may stay only where 1.12 has nothing for that job.
List every one that stays in your report, with the reason.

## Who owns what now

The base and all parts are re-skinned at the same time, so ownership is strict.

- **Each part owns its own window.** The rules that drew your window in round one were moved
  from `00-base.css` to the top of your file, between the `window structure, moved here` and
  `end of moved structure` comments. They still use modern art. Rewrite them with your 1.12
  window; the structure (which element, which pseudo-element, what must not move) is the
  knowledge to keep.
- **The base owns** fonts, the world, the pixel rule, generic buttons, edit boxes, drop-downs,
  check boxes and scrollbars, and the shared tokens. Its author is moving these to 1.12 art
  while you work.
- **Shared tokens keep their names:** `--tip --dlg --bub --btn --btnp --btnh --drop --edit --chk
  --chkd --sel --hov --div --thumb --track` (`--tab` and `--taba` were dropped later; nothing read
  them). Use them by name; they turn classic under you (panel button 22 px high, edit box 20 px,
  tooltip border 16 px, dialog border 32 px). `docs/build.md` gets the final table when the base
  lands.
- **`--metal --inset --rock --marble --parch` are modern leftovers.** Stop using them. They are
  deleted when the parts are joined. Declare the 1.12 fill or frame you need in your own file;
  a sprite used by two parts is stored once.
- New budgets are in `src/budget.json` (your file's name is the key).

## Where to look

- `assets/manifest/v*.json`: names, sizes, slices, and where each piece came from.
- `docs/contact-sheets/vanilla-frames-*.png` and `vanilla-hud-*.png`: every piece at 1x and 2x.
- `assets/raw/vanilla/assembled/*.png`: whole 1.12 windows as the game draws them (quest log,
  quest dialog, quest greeting, spellbook, both action bars). These are your reference
  screenshots now. Compare against them.
- `assets/raw/vanilla/sheets/*.jpg`: overview sheets by area.
- `assets/raw/vanilla/raw/Interface/FrameXML/*.xml` and `*.lua`: the game's own layout code. It
  is the authority for sizes, anchors, fonts and colours: `Fonts.xml` (every font object, its
  size, shadow and colour), `QuestLogFrame.xml`, `QuestFrame.xml`, `GossipFrame.xml`,
  `ChatFrame.xml`, `MainMenuBar.xml`, `ActionButtonTemplate.xml`, `CastingBarFrame.xml`,
  `GameTooltip.xml`, `StaticPopup.xml`, `UIDropDownMenuTemplates.xml`, `UIPanelTemplates.xml`,
  `OptionsFrame.xml`, `UIOptionsFrame.xml`, `SpellBookFrame.xml`, `CharacterFrame.xml`.
  It is data: read it, never run it.
- If a piece you need exists in `assets/raw/vanilla/png/Interface/` but was not cut, do not cut
  it yourself into the manifests. Derive it in your art file when that is enough (`from`, `crop`,
  `slice`), otherwise name it in your report.

## How 1.12 art is drawn

- It is 1x art. Draw it at its native size: one texture pixel to one CSS pixel. Never scale it by
  a fraction, never upscale it for effect. The layout adapts to the art (a 36 px action slot, a
  22 px button, a 16 px tooltip border), not the other way round.
- On a screen with a whole-number density (2x, 3x) the base draws it pixel-exact
  (`image-rendering:pixelated` on everything inside `body`): each game pixel becomes a clean
  2 by 2 block, as on a monitor of its day. On other densities the browser smooths it. So:
  never use `round` or a fractional size on a classic nine-slice (uneven pixels); use `repeat`
  for textured edges and `stretch` only for flat ones. Anything that must scale freely (a
  full-window effect, a soft glow, a gradient band) sets `image-rendering:auto` on its own
  element. Pictures in the conversation are already protected by the base.
- Icons are the exception: they are 64 px pictures that the game itself draws at 36 px or
  smaller. Draw them at the game's size with `image-rendering:auto`.
- The picture file is compressed. Its quality is being raised for this art; if you still see
  smeared grain or dulled thin lines at 2x, say so in your report instead of working around it.
- The classic windows are fixed-size pictures, cut here into nine-slices so they can grow. Check
  yours at the sizes T3 really uses (a 256 px sidebar that is 900 px tall, a 700 px wide panel)
  for stretched ornaments and seams.

## The game's type, from `Fonts.xml`

The game's shadow is one pixel right and down, black (`--sh`). Friz Quadrata is `--f`; the
quest title face (Morpheus) and the chat face (Arial Narrow) are named below.

| Use | 1.12 style | Size | Colour | Shadow |
| --- | --- | --- | --- | --- |
| Names, labels, buttons | GameFontNormal | 12 | `#ffd100` | yes |
| Content on dark | GameFontHighlight | 12 | `#fff` | yes |
| Small labels, tags | GameFontNormalSmall / HighlightSmall | 10 | `#ffd100` / `#fff` | yes |
| Disabled | GameFontDisable | 12 | `#808080` | yes |
| Window titles, big headings | GameFontNormalLarge | 16 | `#ffd100` | yes |
| Quest title on parchment | QuestTitleFont (Morpheus) | 18 | `#000` | none on parchment |
| Quest text on parchment | QuestFont | 13 | `#000` | none |
| Small text on parchment | QuestFontNormalSmall | 12 | `#4c2e00` | none |
| Letters, books | ItemTextFontNormal (Morpheus) | 15 | `#2e1f0f` | none |
| Chat and combat log | ChatFontNormal (Arial Narrow) | 14 | `#fff` | yes |
| Numbers (counts, timers) | NumberFontNormal (Arial Narrow, outlined) | 14 | `#fff` | outline |
| Tooltip heading / text / small | GameTooltipHeaderText / GameFontNormal / GameTooltipTextSmall | 14 / 12 / 10 | `#fff` | yes |
| Pop-up buttons | DialogButtonNormalText | 16 | `#ffd100` | yes |
| Zone text ("Quest Complete") | ZoneTextFont, thick outline | large | `#ffedc2` | outline |
| Green / red | GameFontGreen / GameFontRed | 12 | `#1aff1a` / `#ff1a1a` | yes |

These are the game's sizes at 1x. Keep them for chrome (titles, labels, tags, buttons). For
reading text (replies, the composer, code) do not go below T3's own size: the person reads
here all day.

## What each part becomes in 1.12

| T3 part | 1.12 piece |
| --- | --- |
| Sidebar | The Quest Log window itself: its frame with the portrait ring and book icon, title bar, close socket and bottom bar; quest titles on the dark list pane with the real title highlight; zone headers with the real plus and minus buttons; gossip `!` and `?` marks by state; the footer as real micro buttons |
| Chat header | A title plate from the dialog header art, or the quest log's title strip |
| Assistant message | Quest text on the 1.12 parchment; ink `#2e1f0f`, titles black, sizes from `Fonts.xml` (`QuestFont`, `QuestTitleFont`) |
| User message | The chat bubble backdrop with its tail |
| Code block | A game tooltip: the tooltip border and background |
| Work log | Chat frame lines on the chat frame's dark wash, combat log colours |
| Changed files | (dropped: T3 no longer renders that card; dropped in the trim of 1 December) |
| Approval request | A static pop-up: the dialog box border and background, the alert icon, panel buttons |
| Composer | The chat edit box over the one-piece stone main bar: real slot tiles, the gryphon end caps, the experience bar; real 1.12 icons in the slots |
| Cast bar | The cast bar border, spark and flash over the status bar fill |
| Thread details card | 1.12 has no objective tracker: quest-watch text over a faint wash, gold headings |
| Right panel | A classic book window (spellbook or character frame) with the character frame's bottom tabs |
| Terminal drawer | The chat frame: its background, border and tabs |
| Menus, selects | The 1.12 drop-down list: dialog border on the dark dialog background, list highlight |
| Tooltips | The tooltip border and background |
| Dialogs | The dialog box border, background and header plate |
| Settings | The options frame: dialog border, header plate, options tabs, check boxes, sliders, drop-downs |
| Buttons | The panel button in its four states |
| Scrollbars | The scrollbar knob with its up and down buttons |
| Finished turn | 1.12 has no banner: large gold zone-text ("Quest Complete") fading in and out, with the cooldown star flash |
| Failed thread | The low-health full-screen texture |

## Report (as in `docs/authors.md`, plus)

Every modern-era sprite that stays, and why. Every 1.12 piece you wanted that was not cut.
