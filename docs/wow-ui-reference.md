# WoW interface reference (for the Azeroth theme)

Facts from Blizzard's interface code (modern client, build 12.1.5) plus colours measured from real screenshots.
Sizes are in the game's logical pixels at UI scale 1, so they map 1:1 to CSS px. Source codes like `[PT]` are
explained in section 1; `S:` means a screenshot in `/home/agent/work/_ref/wow-ui-screens/`.

## 0. Cheat sheet

```
 1 Gold text        #ffd100  titles, labels, button text, tab text, quest titles   (data table says #ffd200)
 2 White text       #ffffff  body text on dark; gold text turns white on hover/selected
 3 Greys            #808080 disabled + quest-log zone headers | #cccccc objectives | #999999 hotkeys, done
 4 Dim gold         #bf9c00  tracker quest titles (hover -> #ffd100)
 5 Parchment ink    body #2e1f0f, title #000000 with a 1px #7d590d shadow; no black shadow on parchment
 6 Parchment        light #ddac68, mid #cda565, dark edge #ad7c4a (quest texture); lighter paper #e1c988
 7 Stone / panels   rock #302c28, flat panel #1f1e21 at 80%, options body #292535, title bar #393531
 8 Dialog / tooltip dialog fill near black #020302; tooltip #171730 tint (reads #11141d), light grey 1px line
 9 Red button       mid #620201, pressed #400101, hover adds red light (#db0202 additive), disabled #232323
10 Font stack       Friz Quadrata (all UI) | Morpheus (quest titles) | Arial Narrow (chat, numbers) | Skurri
11 Font sizes       10 small/tabs, 12 default, 13 quest body, 14 chat/headers, 16 big buttons, 18 quest title
12 Shadow recipe    text-shadow: 1px 1px 0 #000 (no blur) on every dark surface; 2px 2px for 32px+ banners
13 Outline recipe   numbers on icons: 1px black outline, Arial Narrow 12 (#999999 hotkey) / 14 (white count)
14 Button height    22 (standard), 36 (game-menu big red), 21 (pop-up); width = text + 40
15 Slot size        45x45, gap 2 (12 slots = 562 wide); classic look is 36x36
16 Title bar        20 high, gold 12px title centred; close button 24x24 top right; portrait 62x62 top left
17 Borders          tooltip 7px slice (1-2px visible line), inset 3px, scrollbar 8 wide, tabs 32 high
18 Hover rule       same art drawn again with additive blend at 40% alpha; never a flat colour change
19 Selection        soft gold band, bright in the middle, fading to nothing at both ends (#6d5c0f on #191611)
20 Quest log rows   zone header 22 high, Friz 15 grey | title 16 high, gold 12 at x=31 | "- " objectives #cccccc
21 Tracker          260 wide, header 26 high gold 14 with gold underline, lines 4px apart, block indent 20
22 Chat             Arial Narrow 14 + shadow, black wash at 25%, tabs 64x32 gold 10, edit box 32 high
23 Cast bar         208x11, gold fill #dec00c, spark 8x20, finish flash 0.2s then fade 0.3s
24 XP bar           frame 571x17, fill 563x9, purple #391a6f to #844598, rested blue #0d33bd
25 Effects          low health: red edge pulse 0.52s each way | proc glow: 30 frames in 1.0s, 1.4x the slot
```

## 1. Sources

Code: `Gethe/wow-ui-source`, branch `live`, commit `ab5cb85`, build 12.1.5.70961; local copy in
`/home/agent/work/_ref/wow-ui-source`. Paths below are relative to `Interface/AddOns/`.

| Code | File |
|---|---|
| FN | `Blizzard_Fonts_Shared/Shared/Fonts.xml`, `Mainline/Fonts.xml` |
| FS | `Blizzard_Fonts_Shared/Shared/FontStyles.xml`, `Shared/GameFontStyles.xml`, `Mainline/FontStyles.xml`, `Mainline/GameFontStyles.xml` |
| GC | GlobalColor data table (not in the code): `https://wago.tools/db2/GlobalColor` |
| CL | ChrClasses data table: `https://wago.tools/db2/ChrClasses` |
| AT | UiTextureAtlasMember data table (atlas sizes): `https://wago.tools/db2/UiTextureAtlasMember` |
| CC | `Blizzard_Colors/Shared/ColorConstants.lua` |
| K | `Blizzard_FrameXMLBase/Constants.lua` |
| NS | `Blizzard_SharedXML/Mainline/NineSliceLayouts.lua` |
| PT | `Blizzard_SharedXML/Mainline/SharedUIPanelTemplates.xml` |
| SP | `Blizzard_SharedXML/SecureUIPanelTemplates.xml` |
| DT | `Blizzard_SharedXML/Shared/Dialog/DialogTemplates.xml` |
| GM | `Blizzard_SharedXML/Mainline/Frame/MainMenuFrameTemplates.xml`, `Blizzard_GameMenu/Shared/GameMenuFrame.xml` |
| PP | `Blizzard_StaticPopup_Game/GameDialog.xml` |
| IB | `Blizzard_SharedXML/Shared/InputBox/InputBoxTemplates.xml` |
| MN | `Blizzard_Menu/Mainline/MenuTemplates.xml` and `.lua`, `Blizzard_Menu/MenuVariants.lua` |
| CB | `Blizzard_SharedXML/Shared/Button/CheckButtonTemplates.xml` |
| SL | `Blizzard_SharedXML/Shared/Slider/MinimalSlider.xml`, `Shared/Scroll/MinimalScrollBar.xml` |
| ST | `Blizzard_Settings_Shared/*.xml` |
| QM | `Blizzard_UIPanels_Game/Mainline/QuestMapFrame.xml` and `.lua` |
| LT | `Blizzard_SharedXML/ListTemplates.xml` and `.lua` |
| QI | `Blizzard_UIPanels_Game/Mainline/QuestInfo.xml` and `.lua`, `QuestFrame.xml`, `QuestFrameTemplates.xml` |
| CF | `Blizzard_ChatFrameBase/Mainline/FloatingChatFrame.xml` and `.lua`, `ChatFrameEditBox.xml`, `ChatFrameOverrides.lua` |
| AB | `Blizzard_ActionBar/Mainline/ActionButtonTemplate.xml`, `MainActionBar.xml`, `Shared/ActionBar.lua` |
| XP | `Blizzard_ActionBar/Mainline/StatusTrackingBar.xml`, `ExpBar.xml`, `ExpBarOverrides.lua` |
| MM | `Blizzard_MicroMenu/Mainline/MainMenuBarMicroButtons.xml` |
| CA | `Blizzard_UIPanels_Game/Mainline/CastingBarFrame.xml`, `Shared/CastingBarFrameTemplates.xml`, `CastingBarFrame.lua` |
| OT | `Blizzard_ObjectiveTracker/Blizzard_ObjectiveTrackerModule.xml` and `.lua`, `…Shared.xml`, `…Block.xml`, `…Fonts.xml` |
| TT | `Blizzard_SharedXML/SharedTooltipTemplates.xml` and `.lua` |
| ET | `Blizzard_FrameXML/EventToastManager.xml` |
| AF | `Blizzard_FrameXML/Mainline/AlertFrameSystems.xml` |
| LH | `Blizzard_FrameXML/Mainline/LowHealthFrame.xml`, `Shared/LowHealthFrame.lua` |
| PG | `Blizzard_ActionBar/Shared/ActionButtonSpellAlerts.xml` and `.lua` |
| CG | `Blizzard_CombatLogBase/Mainline/CombatLogColors.lua` |
| CE | classic_era branch of the same repository (classic values) |

Atlas art is stored at double size ("-2x"): the logical size is half the pixel size of the art file.

## 2. Fonts

Font files: Friz Quadrata = `FRIZQT__.TTF`, Morpheus = `MORPHEUS.TTF`, Arial Narrow = `ARIALN.TTF`,
Skurri = `SKURRI.TTF` [FN]. Default shadow everywhere: offset 1 right, 1 down, black, no blur [FS].
Suggested web fallbacks (my suggestion, not from the code): Friz Quadrata Std; Metamorphous for Morpheus;
Archivo Narrow for Arial Narrow.

| Font object | Face, size | Shadow / outline | Colour | Used for | Src |
|---|---|---|---|---|---|
| GameFontNormal | Friz 12 | 1,1 black | gold #ffd100 | labels, button text, window titles | FS |
| GameFontHighlight | Friz 12 | 1,1 black | white | body text, hover state of gold text | FS |
| GameFontDisable | Friz 12 | 1,1 black | #808080 | disabled text | FS |
| GameFontNormalSmall / HighlightSmall / DisableSmall | Friz 10 | 1,1 black | gold / white / grey | tabs, cast bar text, hints | FS |
| GameFontNormalMed1 | Friz 13 | 1,1 black | gold | game menu header | FS |
| GameFontHighlightMedium | Friz 14 | 1,1 black | white | options category headers | FS |
| GameFontNormalLarge / HighlightLarge | Friz 16 | 1,1 black | gold / white | big red button text, section headers | FS |
| GameFontNormalHuge, Huge2, Huge3, Huge4 | Friz 20, 24, 25, 27 | 1,1 black (Huge2 none) | gold | large headings | FS |
| GameFont_Gigantic | Friz 32 | 1,1 black | gold | level-up / toast title | FS |
| Game15Font_Shadow | Friz 15 | 1,1 black | set by code | quest-log zone headers | FS |
| QuestFont | Friz 13 | none | black, recoloured to ink #2e1f0f | quest body text on parchment | FS, QI |
| QuestTitleFont | Morpheus 18 | 1,1 #7d590d | black (or gold on dark) | quest title, "Description", "Rewards" | FS, QI |
| QuestFont_Large / Huge / Super_Huge / Enormous | Morpheus 15 / 18 / 24 / 30 | none | ink / gold | bigger quest headings | FS |
| QuestFontNormalSmall | Friz 12 | none | #4c2e00 | small print on parchment | FS |
| ItemTextFontNormal / MailTextFontNormal | Morpheus 15 / Friz 15 | none | #2e1f0f | books, letters | FS |
| Fancy12–48Font | Morpheus 12–48 | varies | varies | scenario toasts, splash headers | FS |
| ChatFontNormal / ChatFontSmall | Arial Narrow 14 / 12 | 1,1 black | white (per line colour) | chat lines, chat edit box, input boxes | FS |
| NumberFontNormal | Arial Narrow 14 | outline | white | stack counts on icons | FS |
| NumberFontNormalSmallGray | Arial Narrow 12 | outline | #999999 | keybind text on slots | FS |
| NumberFontNormalHuge | Skurri 30 | outline | white | big numbers (damage style) | FS |
| GameTooltipHeaderText / GameTooltipText / …Small | Friz 14 / 12 / 10 | none | white | tooltip first line / other lines | FS |
| ObjectiveTrackerHeaderFont / LineFont | Friz 14 / 12 | 1,1 black | gold / per state | tracker headers / lines | OT |
| ZoneTextFont / SubZoneTextFont | Friz 32 / 26 | thick outline | #ffedc2 | zone name banner | FS |
| TextStatusBarText | Friz 10 | outline | white | text on XP and health bars | FS |
| SystemFont_Shadow_Small … Huge4 | Friz 10, 11, 12, 14, 16, 18, 20, 24, 25, 27 | 1,1 black | – | the base scale all of the above inherit | FN |

Banner fonts of 32 px and more (`Game##Font_Shadow2`) use a 2,2 shadow [FN].

## 3. Colours from the game data

### Text and state colours [GC]

| Name | Hex | Name | Hex |
|---|---|---|---|
| NORMAL (gold) | #ffd200 (XML literal #ffd100) | HIGHLIGHT / WHITE | #ffffff |
| GRAY / DISABLED | #808080 | LIGHTGRAY | #999999 |
| DARKGRAY | #666666 | VERY_DARK_GRAY / VERY_LIGHT_GRAY | #262626 / #e5e5e5 |
| RED | #ff2020 | DIM_RED / DULL_RED | #cc1919 / #bf2626 |
| GREEN | #19ff19 | DIM_GREEN | #40c040 |
| YELLOW / LIGHTYELLOW | #ffff00 / #ffff99 | ORANGE / WARNING | #ff8040 / #ff4800 |
| BLUE | #00bff3 | LIGHTBLUE / LINK | #87abff / #66bbff |
| PASSIVE_SPELL | #c4a300 | GOLD_FONT (coins) | #f2e699 |
| AREA_NAME | #ffeac2 | ACTIONBAR_HOTKEY | #cccccc |
| PANEL_BACKGROUND | #1f1e21 at alpha 0.8 | TOOLTIP_DEFAULT_BACKGROUND | #171730 |
| TOOLTIP_DEFAULT (border tint) | #ffffff | DEFAULT_CHAT_CHANNEL | #ffc0c0 |
| QUEST_OBJECTIVE | #cccccc (hover #ffffff) | QUEST_OBJECTIVE_DISABLED | #7f7f7f (hover #999999) |
| OBJECTIVE_TRACKER_BLOCK_HEADER | #bf9c00 | QUEST_OBJECTIVE_COMPLETED (on parchment) | #333333 |
| SPELLBOOK_FONT (ink) | #2e1b0f | PAPER_FRAME_EXPANDED | #edc99e |
| PARCHMENT green / red (readable on paper) | #134404 / #ac0303 | CASTBAR_CLASSIC yellow, green, red, grey | #ffb300, #00ff00, #ff0000, #b3b3b3 |

### Parchment and other "material" inks [CC, applied in QI lines 66–88]

| Material | Body text | Title text | Note |
|---|---|---|---|
| Parchment (default) | #2e1f0f | #000000 | title keeps the QuestTitleFont shadow #7d590d |
| ParchmentLarge | #240000 | #350000 | |
| Stone | #ffffff | #ffffff | |
| Marble | #000000 | #edd100 | |
| Silver / Bronze | – | #edd100 | |

On a dark quest panel (quest log detail) the same title is drawn gold #edd100 and the body white (S:questlog-detail-1x.png).

### Quest difficulty [K line 210]

| Level | Colour | Hover | Level | Colour |
|---|---|---|---|---|
| Impossible | #ff1a1a | #ff6666 | Trivial | #808080 |
| Very difficult | #ff8040 | #ffbf70 | Zone header | #b3b3b3 |
| Difficult (the usual yellow) | #ffd100 | #ffff1a | Disabled | #7f7f7f |
| Standard | #40bf40 | #6eed6e | | |

### Item quality [GC]

| Poor | Common | Uncommon | Rare | Epic | Legendary | Artifact | Heirloom |
|---|---|---|---|---|---|---|---|
| #9d9d9d | #ffffff | #1eff00 | #0070dd | #a335ee | #ff8000 | #e6cc80 | #00ccff |

Slot border tints for the same qualities: #a8a8a8, –, #15b300, #0091f2, #c845fa, #ff8000, #e6cc80, #00ccff [GC].

### Class colours [CL]

| Warrior | Paladin | Hunter | Rogue | Priest | Death Knight | Shaman |
|---|---|---|---|---|---|---|
| #c69b6d | #f48cba | #aad372 | #fff468 | #ffffff | #c41e3a | #0070dd |

| Mage | Warlock | Monk | Druid | Demon Hunter | Evoker |
|---|---|---|---|---|---|
| #3fc7eb | #8788ee | #00ff98 | #ff7c0a | #a330c9 | #33937f |

### Chat types (not in the interface code; community lists, see section 15)

| Say | Emote | Yell | Guild | Officer | Whisper | Party | Channel | System | Raid (unconfirmed) |
|---|---|---|---|---|---|---|---|---|---|
| #ffffff | #ff8040 | #ff4040 | #40ff40 | #40c040 | #ff80ff | #aaaaff | #ffc0c0 | #ffff00 | #ff7f00 |

### Combat log [CG]

| Own names | Friendly | Hostile | Unknown | Default spell | Default damage |
|---|---|---|---|---|---|
| #b3b3b3 | #57a3ff | #bf0d0d | #bfbfbf | #ffffff | #ffff00 |

| Physical | Holy | Fire | Nature | Frost | Shadow | Arcane |
|---|---|---|---|---|---|---|
| #ffff00 | #ffe680 | #ff8000 | #4dff4d | #80ffff | #8080ff | #ff80ff |

## 4. Colours measured from pixels

Median of a clean area for surfaces; mean of the brightest 3% of pixels for text. "tex" rows come from the
extracted game textures in `assets/sprites/`, the rest from screenshots.

| Surface | Hex | Where |
|---|---|---|
| Parchment, light centre | #ddac68 | tex `quest/questbg-parchment.png` (centre) |
| Parchment, dark to light range | #ad7c4a / #cda565 / #e0b470 | same, 10th / 50th / 90th percentile |
| Parchment, classic quest page | #a06a2c / #c89850 / #e8b870 | tex `frames/parchment-quest-classic.png` |
| Paper pop-up, centre / burnt edge | #e1c988 / #8e5f05 | S:parchment-dialog-red-button-1x.jpg |
| Spellbook page, centre / edge | #b38651 / #9c6436 | S:spellbook-frame-tabs.jpg |
| Ink on paper (title / spell names) | #300100 / #150000 | parchment dialog / spellbook |
| Stone panel background | #302c28 – #383028 | tex `frames/rock-tile.png` |
| Inset background (dark marble) | #0a0a0a – #101110 | tex `frames/marble-tile.png` |
| Window title bar | #393531 | S:options-panel-1x.png, S:map-questlog-events-1x.png |
| Metal frame edge, dark / mid / light | #23221f / #383631 / #737067 | S:map-questlog-events-1x.png |
| Options body / category column | #292535 / #1f1c29 | S:options-panel-1x.png (see-through, purple scene behind) |
| Quest-log list background | #191611 – #231b11 | S:map-questlog-events-1x.png, S:questlog-list-1x.png |
| Quest detail body / rewards band | #222220 / #3b1806 | S:questlog-detail-1x.png |
| Dialog fill (game menu) | #020302 | S:game-menu-1x.png |
| Tooltip background | #11141d | S:item-tooltip-1x.jpg |
| Tooltip border line | #949b99 – #dbdede | S:item-tooltip-1x.jpg |
| Red button mid-tone | #620201 (#5d0201 – #620201 in four shots) | tex `controls/red-button.png`, S:game-menu, S:options-panel |
| Red button pressed / disabled / hover light | #400101 / #232323 / #db0202 | tex `controls/red-button-*.png` |
| Close button red, dark to light | #560a07 / #99130f, gold X #ffda01 | tex `controls/close-button.png` |
| Selected row, strongest gold | #6d5c0f (mid #4c3c10) on #191611 | S:map-questlog-events-1x.png |
| Selected row in options | #584a27 (mid #40382b) on #282433 | S:options-panel-1x.png |
| Selected list art (source gold) | #ffd202 | tex `controls/list-active.png` |
| Gold text | #ffd100 (#ffd200 in tracker header) | options, quest list, map title |
| White text / grey zone header / objective | #ffffff / #808080 / #cccccc | S:questlog-list-1x.png |
| Tracker quest title | #bf9c00 | S:objective-tracker-1x.png |
| Morpheus quest title on dark | #edd100 | S:questlog-detail-1x.png |
| Yellow tick | #fae610 (tex #ffff50) | S:options-panel-1x.png |
| Slot frame metal / hover ring | #5d5a54 – #78746d / #ffe369 | tex `hud/actionbar-iconframe*.png` |
| Gryphon stone, dark / mid / light | #272727 / #3c3b3a / #686562 | tex `hud/actionbar-gryphon-left.png` |
| Cast fill gold / channel green | #a96b00 / #dec00c / #fff873, #6eb014 | tex `hud/castingbar-filling-*.png` |
| Cast interrupted / not interruptible / track | #c8162b / #958c7b / #47423b | tex `hud/castingbar-*.png` |
| Cast spark | #ffff95 | tex `hud/castingbar-pip.png` |
| XP fill / rested / track | #391a6f → #844598 / #0d33bd / #494743 | tex `hud/experiencebar-*.png` |
| Toast gold line | #ffd335 | tex `fx/levelup-bar-gold.png` |
| Loot toast plate / label | #211d19 / #e3ce72 | S:loot-toast-1x.jpg |

## 5. Frame anatomy

| Part | Numbers | Src |
|---|---|---|
| Portrait window (PortraitFrameTemplate) | default 338x424; metal corners `UI-Frame-PortraitMetal-CornerTopLeft` at -13,+16, top right at +4,+16, bottom corners at -13,-3 and +4,-3 | NS, PT |
| Window without portrait | top left corner at -8,+16, others as above | NS |
| Metal art sizes | top corners 75x75, bottom corners 32x32, top edge 75 high, bottom edge 32 high, side edges 75 wide; most of it is transparent or lies over the content, and the title bar is part of the top edge. Outside the content box the rim reaches 16 px up, 8 px left (13 with portrait), 4 px right, 3 px down | AT, NS |
| Title bar | 20 high, from x=58 (after the portrait) to 24 before the right edge, 1 px below the top; title GameFontNormal centred, 5 px down | PT |
| Portrait | 62x62 circle at -5,+7 from the top left corner, so it overlaps the frame corner | PT |
| Close button | 24x24, top right, +1,0; art `RedButton-Exit` 18x19; hover `RedButton-Highlight` additive | PT |
| Background | `UI-Background-Rock` tiled from 2,-21 to -2,2; glossy streak strip `_UI-Frame-TopTileStreaks` (43 high) under the title bar; flat variant = #1f1e21 at 0.8 | PT, GC |
| Inset (sunken content area) | from 4,-60 to -6,26; corners 6x6, edges 3 thick, dark marble fill | PT, NS |
| Bottom tabs | 32 high, hang below the frame; art `uiframe-tab-*` (36 high), selected `uiframe-activetab-*` (42 high); text gold 10 → white when hovered or selected, 2 px above centre; hover = same art additive at 0.4 | PT |
| Dialog border | `UI-Frame-DiamondMetal` corners 64x64 with matching edges; fill `UI-DialogBox-Background` inset 7 px | NS, DT |
| Dialog header plate | 200x39 minimum, sits 11 px above the top edge; side caps 32x39; text GameFontNormal 13 px down; plate width = text + 64 | DT |
| Game menu | 260 wide; padding top 48, bottom 34, sides 28; buttons 200x36 stacked with no gap, 20 px gap between groups; button text is white 16 in the current code, gold in S:game-menu-1x.png (earlier build) and gold on every other red button | GM |
| Confirmation pop-up | 320x72 minimum + 16 padding; text white 12; buttons 128x21 side by side; no close button | PP |
| Options panel | 920x724; category column 175 wide; category header 30 high white 14 at x=20; category row 20 high gold 12 at x=36; section header 45 high white 16; row hover = white at 0.1 | ST |
| Tooltip | corners 7x7, edges 7 thick, fill starts 4 px inside, tinted #171730 | NS, GC |
| Chat bubble | corners and edges 16x16, tail 16x16 | NS |

## 6. Controls

| Control | Numbers | Src |
|---|---|---|
| Standard button (UIPanelButtonTemplate) | 22 high, min 40 wide, width = text + 40; three slices with 12 px caps; gold 12 text → white on hover → #808080 disabled; hover = highlight art additive; pressed = darker art | PT |
| Big red button | three-slice `128-RedButton` (caps 114 and 292 px of a 128 px high art) scaled to the height; default 200x30 with gold 12 text → white on hover (larger variant: gold 14); states -Pressed, -Disabled; gold rim, dark red face | `Blizzard_SharedXML/Shared/Button/ThreeSliceButtonTemplate.xml`, AT |
| Pop-up button | 128x21 (`UI-DialogBox-Button-*`), hover additive | PP |
| Text input | 20 high, caps 8 px (`common-search-border-*`), font Arial Narrow 14 | IB |
| Search box | magnifier 10x10 at left +1; clear button 17x17 at right -3 (icon at 0.5 alpha); text inset 16 left, 20 right; placeholder Friz 10 in #595959 | IB |
| Dropdown button | 120x25, `common-dropdown-textholder` + arrow button; text white 12 at 8,-8 | MN |
| Dropdown menu | dark panel `common-dropdown-bg` at 0.925 alpha; padding 8 left/top/right, 15 bottom; rows 20 high; hover = `UI-QuestTitleHighlight` additive; divider row 13 high; yellow tick in a small square | MN |
| Check box | classic 32x32; modern 30x29 (`checkbox-minimal`); tick is bright yellow and larger than the box | CB |
| Slider | 200x19, small diamond thumb, arrow steppers 11x19 | SL |
| Scrollbar | 8 wide, thumb at least 23 long, small arrow caps; states -over and -down | SL |
| List header (collapsible) | 26 high three-slice (`Options_ListExpand_*`), +/- box at the right | LT |

Pressed-text offset is not set in the templates (engine default); other templates use 1 px right and down.

## 7. Quest log and quest text

| Part | Numbers | Src |
|---|---|---|
| Zone header | 289x22; text Friz 15 with shadow at x=8; grey #808080, white on hover; collapse box 20x20 at right -6; hover band additive 0.4 | QM, LT |
| Quest title row | 290 wide, 16 high (grows with wrapped text); Friz 12 at x=31, 8 px top padding; colour = difficulty colour (usually #ffd100), hover = its highlight variant | QM |
| Row highlight | `questlog-quest-glow-yellow` (295x50), 4 px above and below the text, additive | QM |
| Track check box | 14x14 at the right, yellow tick 17x14 | QM |
| Type icons | 18x18 (daily, repeatable …), storyline icon 20x20 | QM |
| Objective row | 220x16; "- " dash + text 205 wide; #cccccc, white on hover | QM |
| Campaign header | 304x31 with yellow header glow (307x20), selected glow additive, divider 15 high | QM |
| Log frame art | `questlog-frame` border, filigree 48x19 at the top, background 307x510, parchment for details 299x407 | QM, AT |
| Quest window (from an NPC) | 338x496, scroll area 300x403, buttons 78x22 or 120x22 ("Accept", "Decline", "Complete Quest", "Continue") | QI |
| Text column | 285 wide (275 inside the log) | QI |
| Vertical rhythm | title at 10,-10; body 5 below; "Quest Objectives" header 15 below; its text 5 below; rewards 15 below; objective lines 2 apart | QI |
| Headings | title, "Description", "Quest Objectives", "Rewards" = Morpheus 18; body and "You will receive:" = Friz 13 | QI |
| Reward item button | 147x41: icon 39x39, name plate to the right overlapping the icon by 10, name white 12 (90x36), count bottom right in Arial Narrow 14 outline | QI |
| Small reward | icon 30x30 + plate 102x30, name Friz 9 white | QI |
| Rewards layout | 2 px between rows, 5 px between groups | QI |

## 8. Chat frame

| Part | Numbers | Src |
|---|---|---|
| Text | Arial Narrow 14, shadow 1,1 black, wrapped lines indented, up to 128 lines, lines fade after 120 s | CF |
| Background | plain black at alpha 0.25, extends 2 px left/right, 3 above, 6 below the text | CF |
| Tabs | 64x32 above the frame's top left; three slices with 16 px caps; text gold 10, 5 px below centre | CF |
| Tab alpha | selected 1.0 on hover, 0.4 idle; others 0.6 on hover, 0.2 idle; a tab with news glows (additive) at 1.0 | CF |
| Tab timing | appear after 0.2 s hover, fade in 0.15 s, stay 1 s after leaving, fade out 2.0 s | CF |
| Edit box | 32 high strip under the frame (`UI-ChatInputBorder-*`), brighter border when focused; prefix such as "Say:" at x=15 in the chat type's colour | CF |
| Scrollbar | the 8 px minimal scrollbar | CF |

## 9. Action bar, XP bar, micro menu

| Part | Numbers | Src |
|---|---|---|
| Slot | 45x45; frame art `UI-HUD-ActionBar-IconFrame` 46x45; states -Down, -Mouseover, -Flash; icons have slightly rounded corners (mask) | AB |
| Spacing | 2 px between slots; 12 slots = 562 wide | AB |
| Keybind text | Arial Narrow 12 outline #999999, top right at -5,-5, right aligned | AB |
| Count text | Arial Narrow 14 outline white, bottom right at -5,+5 | AB |
| Macro name | Friz 10 outline white, bottom centre, 36 wide | AB |
| Cooldown | dark sweep, black at alpha 0.64, inset 3 px | AB |
| Gryphons | drawn 104.5x98; overlap the bar ends by 8–9 px and hang 22 px below it; wyvern art is the alternative | AB |
| Bar border | `UI-HUD-ActionBar-Frame` reaches 4 px outside at the top left and 7–8 px at the bottom right | AB |
| Classic look | 36x36 slots, dwarf/human end caps 128x128 | CE |
| XP bar | frame 571x17, fill 563x9 inside, pip 10x14; text outline white 10 | XP |
| XP colours | modern art is purple (see section 4); classic flat colours are #94008c normal and #0063e0 rested | XP, CE |
| Micro menu button | 32x40 | MM |

## 10. Cast bar

| Part | Numbers | Src |
|---|---|---|
| Bar | 208x11; frame art 214x16 (2 px rim); track 1 px larger than the fill | CA |
| Fills | gold while casting, green while channelling, brighter "full" art when done, red when interrupted, grey when it cannot be interrupted | CA |
| Text | spell name white 10, in a text box that hangs 12 px below the bar; cast time white 16 to the right | CA |
| Spark | 8x20, centred on the leading edge, with an additive glow 37x12 trailing it | CA |
| Finish | flash 0 → 1 in 0.2 s, then fade to 0 in 0.3 s after a 0.2 s hold; a glow line sweeps up in 0.5 s | CA |
| Interrupted | holds 1.0 s then fades in 0.3 s; red outer glow fades over 1.0 s; bar shakes 4 times, 0.05 s per step, 1–2 px | CA |
| Classic | flat #ffb300 gold, #00ff00 channel, #ff0000 failed; spark 32x32 additive; flash 0.08 s | CE, GC |

## 11. Objective tracker

| Part | Numbers | Src |
|---|---|---|
| Width | 260 | OT |
| Section header | 260x26; faint gold line art under it; text gold 14 with shadow at x=7; minimize button 16x16 at the right | OT |
| Offsets | first block 10 below the header; blocks indented 20; blocks 10 apart; lines 4 apart | OT |
| Quest title | Friz 12 with shadow, #bf9c00 → #ffd100 on hover | OT, GC |
| Objective line | "- " prefix, #cccccc → #ffffff on hover; done #999999; failed #cc1919 → #ff2020 | OT, GC |
| Icons | tick 19x19, quest item button 26x26 | OT |

## 12. Tooltip

| Part | Numbers | Src |
|---|---|---|
| First line | Friz 14 white (items: the quality colour) | TT |
| Other lines | Friz 12 white; no text shadow | TT |
| Border | 7 px nine-slice, rounded corners, thin light-grey line; fill #171730 | NS, GC |
| Padding (measured) | about 10 px between the border line and the text on every side | S:item-tooltip-1x.jpg |
| Line pitch (measured) | about 16 px for 12 px lines (2 px gap); about 19 px from the title line to the next | S:item-tooltip-1x.jpg |
| Two-column rows | left text and right text on one line ("Head … Leather") | S:item-tooltip-1x.jpg |
| Typical line colours | name by quality, item level gold-ish, stats white, bonus green #19ff19, inactive grey #808080, hint light blue | S:item-tooltip-1x.jpg, GC |
| Position | bottom right of the screen, 9 px from the right, 85 px up | TT |

## 13. Alerts and effects

| Effect | Numbers | Src |
|---|---|---|
| Level-up / event banner | at the top centre, 190 px down; two gold lines (418x7) grow from the middle outwards in 0.5 s; black shade between them at 0.6 alpha; title Friz 32 gold, subtitle Friz 16; fades in 0.5 s, out 1.0 s | ET |
| Banner content | fades in over 0.5 s after a 1.8 s delay; fades out over 0.5 s after a 1.8 s hold | ET |
| Scenario banner | title Morpheus 30; plate grows from the centre in 0.33 s while the title fades in | ET |
| Loot toast | 276x96; fades in 0.2 s, stays 4.05 s, fades out 1.5 s | AF |
| Quest-complete toast (world quest) | 337x78 with a 45x45 icon | AF |
| Low health | full-screen red edge texture, additive; pulses 0.52 s each way (about 1.05 s per cycle) between 0.15 and 1.0 alpha, calming to 0.15–0.5 after 2–3 s; starts at 35% health or less | LH |
| Proc glow on a slot | 1.4 times the slot; a 30-frame start burst in 0.7 s, then a 30-frame loop every 1.0 s | PG |
| Spell highlight pulse | 0.35 s out, 0.35 s in, additive at 0.4 | AB |
| Hover highlights | additive blend almost everywhere (buttons, tabs at 0.4, quest rows at 0.4, chat tabs, close button) | PT, QM, CF |

## 14. What makes it look like WoW

1. Gold is for names and controls, white is for content. Titles, labels, tabs and button text are #ffd100; body text and values are white (S:options-panel-1x.png).
2. Gold text turns white on hover and on the selected tab; it never gets brighter gold [PT].
3. Every text on a dark surface has a hard 1 px black shadow down and right, no blur. Text on parchment has none [FS].
4. Dark surfaces are never flat: stone, marble or near-black with a texture, and usually 80–90% opaque so the world shows through (S:options-panel-1x.png).
5. Windows have a thin 20 px title bar with a small centred gold title, not a big heading (S:map-questlog-events-1x.png).
6. The red close button sits in the top right corner and a round portrait overlaps the top left corner; both break the frame outline.
7. Frames are metal rims with heavier corners: grey with rivets on windows, gold on dialogs. The rim is drawn art, not a CSS line.
8. Content sits in a sunken inset with a 3 px dark inner edge, one step darker than the frame.
9. Buttons are dark blood red (#620201) with a thin gold rim and gold text; pressed is darker, disabled is grey with grey text (S:game-menu-1x.png).
10. Hover adds light (additive blend at about 40%); nothing changes its base colour.
11. Selection is a soft gold glow band that fades out at both ends, not a filled rectangle (S:map-questlog-events-1x.png).
12. Lists use three tiers: grey zone header with a small +/- box, yellow quest title indented, grey objectives with a "- " dash (S:questlog-list-1x.png).
13. Parchment is light in the middle and burnt darker at the edges, with dark brown ink (#2e1f0f), never pure black body text.
14. Quest titles and section words on quest pages use Morpheus (a blackletter-like display face); everything else is Friz Quadrata.
15. Chat and numbers use a narrow sans (Arial Narrow), which is what makes chat look like chat next to the serif UI.
16. Chat has no panel: coloured lines over a barely visible black wash; tabs are small and mostly transparent until hovered (S:chat-frame-tabs-1x.jpg).
17. Tooltips are dark navy boxes with a thin light rim and rounded corners; the first line is larger and coloured, lines are tight (S:item-tooltip-1x.jpg).
18. Action slots are square with a dark metal rim, keybind in the top right and count in the bottom right, both outlined (S:actionbar-row-1x.png).
19. The action bar ends in stone gryphons that are taller than the bar and hang below it (S:actionbar-gryphons-1x.png).
20. Ticks are bright yellow and overflow their box; check boxes are dark squares (S:options-panel-1x.png).
21. Tabs hang off the bottom edge of a window; the selected one is taller and brighter.
22. Scrollbars are thin (8 px) with small arrow caps, and stay inside the inset.
23. Section headers in the tracker are gold text with a thin gold line under them and a tiny minimize button at the right (S:objective-tracker-1x.png).
24. Banners and toasts grow from the centre outwards with thin gold lines and a soft black shade, then fade.
25. Item names always carry their quality colour (green, blue, purple, orange), wherever they appear.

## 15. Screenshots and what was not found

21 screenshots with sources are listed in `/home/agent/work/_ref/wow-ui-screens/index.md`. Best for calibration:
`options-panel-1x.png`, `map-questlog-events-1x.png`, `questlog-list-1x.png`, `questlog-detail-1x.png`,
`item-tooltip-1x.jpg`, `parchment-dialog-red-button-1x.jpg`.

Not found, or only partly:

- Chat type colours are not in the interface code (it holds placeholders; the client loads the real values).
  The table in section 3 is from community lists; only the channel colour is confirmed by the data table. Raid is from memory.
- Tooltip padding and line spacing are set by the engine; the values in section 12 are measured.
- Minimap ping animation: not in the interface code.
- The pressed-text offset of the standard button: engine default, not in the templates.
- The classic marching-ants proc border: no longer in the code; classic now uses the same flipbook.
- No real screenshot of: a quest-giver window with rewards on parchment (modern), the modern cast bar mid-cast,
  the level-up banner, the low-health effect, a confirmation pop-up, an open dropdown menu. Use the textures in
  `assets/sprites/` and the numbers above for these.
- Screenshot scale: the "1x" files are crisp crops, but the player's UI scale is unknown, so measure ratios
  from them and take absolute sizes from the code.
