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
- It will be softer on a 2x screen than the modern art was. That is the authentic look; do not
  fight it with filters. `docs/build.md` says how the base renders 1x art; follow it.
- The classic windows are fixed-size pictures, cut here into nine-slices so they can grow. Check
  yours at the sizes T3 really uses (a 256 px sidebar that is 900 px tall, a 700 px wide panel)
  for stretched ornaments and seams.

## What each part becomes in 1.12

| T3 part | 1.12 piece |
| --- | --- |
| Sidebar | The Quest Log window itself: its frame with the portrait ring and book icon, title bar, close socket and bottom bar; quest titles on the dark list pane with the real title highlight; zone headers with the real plus and minus buttons; gossip `!` and `?` marks by state; the footer as real micro buttons |
| Chat header | A title plate from the dialog header art, or the quest log's title strip |
| Assistant message | Quest text on the 1.12 parchment; ink `#2e1f0f`, titles black, sizes from `Fonts.xml` (`QuestFont`, `QuestTitleFont`) |
| User message | The chat bubble backdrop with its tail |
| Code block | A game tooltip: the tooltip border and background |
| Work log | Chat frame lines on the chat frame's dark wash, combat log colours |
| Changed files | Quest reward items: the item name frame with a real icon in a slot |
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
