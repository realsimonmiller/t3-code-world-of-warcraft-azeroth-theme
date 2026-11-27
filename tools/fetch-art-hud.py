#!/usr/bin/env python3
"""Fetch and cut the HUD, quest, effects and icon art for the Azeroth theme.

Run from the repo root:
    uv run --with pillow python -I tools/fetch-art-hud.py

Idempotent: downloads are cached in assets/raw/hud/ (not in git); every sprite,
manifest and contact sheet is regenerated from scratch on each run.

Sources
- wago.tools: the game's UiTextureAtlas / UiTextureAtlasMember tables (atlas
  rectangles) and the game files themselves by FileDataID (BLP).
- File paths quoted in the manifests come from the wowdev community listfile.
Downloads are treated as data only: nothing from assets/raw/ is ever executed.
"""
import csv
import io
import json
import shutil
import struct
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "assets" / "raw" / "hud"
SPRITES = ROOT / "assets" / "sprites"
MANIFEST = ROOT / "assets" / "manifest"
SHEETS = ROOT / "docs" / "contact-sheets"
GROUPS = ["hud", "quest", "fx", "icons"]
UA = "Mozilla/5.0 (X11; Linux x86_64) asset-fetch/1.0"
WAGO = "https://wago.tools"

# ---------------------------------------------------------------- downloads

_last = [0.0]


def fetch(url, dest):
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        wait = 0.4 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if not data:
                raise IOError("empty response")
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            return dest
        except Exception as e:  # noqa: BLE001
            print(f"  retry {attempt + 1} {url}: {e}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    raise SystemExit(f"download failed: {url}")


def load_blp(path):
    """Decode a BLP. Pillow handles palettised and DXT; raw BGRA (encoding 3,
    used by many modern HUD atlases) is decoded here."""
    b = Path(path).read_bytes()
    if b[:4] == b"BLP2" and b[8] == 3:
        w, h = struct.unpack_from("<II", b, 12)
        off = struct.unpack_from("<16I", b, 20)[0]
        return Image.frombytes("RGBA", (w, h), b[off:off + w * h * 4], "raw", "BGRA")
    im = Image.open(io.BytesIO(b))
    return im.convert("RGBA")


_files = {}


def game_file(fid):
    if fid not in _files:
        p = fetch(f"{WAGO}/api/casc/{fid}", RAW / "casc" / f"{fid}.blp")
        _files[fid] = load_blp(p)
    return _files[fid]


# ---------------------------------------------------------------- atlas db

def load_db():
    a = fetch(f"{WAGO}/db2/UiTextureAtlas/csv", RAW / "db" / "UiTextureAtlas.csv")
    m = fetch(f"{WAGO}/db2/UiTextureAtlasMember/csv", RAW / "db" / "UiTextureAtlasMember.csv")
    atlases = {int(r["ID"]): r for r in csv.DictReader(open(a, encoding="utf-8"))}
    members = {}
    for r in csv.DictReader(open(m, encoding="utf-8")):
        members.setdefault(r["CommittedName"].lower(), []).append(r)
    return atlases, members


# Paths of the atlas files and classic textures, from the wowdev listfile.
PATHS = {
    4613342: "Interface/HUD/UIActionBar.BLP", 4615764: "Interface/HUD/UIActionBar2x.BLP",
    4615784: "Interface/HUD/UIExperienceBar2x.BLP", 4613345: "Interface/HUD/UIExperienceBar.BLP",
    4708813: "Interface/HUD/UIMicroMenu2x.BLP", 4505194: "Interface/CastingBar/UICastingBar2x.BLP",
    4631591: "Interface/HUD/UIUnitFrame.BLP", 4618666: "Interface/HUD/UIMinimap2x.BLP",
    1121272: "Interface/Minimap/ObjectIconsAtlas.BLP", 5320674: "Interface/Questframe/QuestTracker2x.BLP",
    959719: "Interface/QuestFrame/ObjectiveTracker.BLP", 904010: "Interface/QuestFrame/QuestMapLogAtlas.BLP",
    5684767: "Interface/QuestFrame/QuestlogFrame2x.BLP", 5684770: "Interface/QuestFrame/Questlogbackground2x.BLP",
    4624242: "Interface/HUD/UIActionBarFXx2.BLP", 4000331: "Interface/LevelUp/LevelUpUI.BLP",
    1061073: "Interface/Scenarios/ScenarioParts.BLP", 1093802: "Interface/LevelUp/BossBanner.BLP",
    4035524: "Interface/AchievementFrame/AchievementToast.BLP",
    3813080: "Interface/QuestFrame/QuestBackgroundParchment.BLP", 1667824: "Interface/MoneyFrame/MoneyFrame.BLP",
    3046538: "Interface/AuctionFrame/AuctionHouse.BLP", 1005293: "Interface/LootFrame/LootToastAtlas.BLP",
    5423566: "Interface/Questframe/QuestInProgressIcons2x.BLP", 6126723: "Interface/Questframe/QuestLogQuestTypeIcons2x.BLP",
    3509168: "Interface/QuestFrame/QuestFrameQuestIcons.BLP", 5666025: "Interface/Gossipframe/InProgressGossipIcons.BLP",
    5201675: "Interface/gossipframe/ImportantGossipIcons.BLP", 5382316: "Interface/gossipframe/RepeatableGossipIcons.BLP",
    3595324: "Interface/GossipFrame/CampaignGossipIcons.BLP", 5148964: "Interface/GossipFrame/LegendaryGossipIcons.BLP",
    130650: "Interface/ACHIEVEMENTFRAME/UI-Achievement-Alert-Background.blp",
    235399: "Interface/ACHIEVEMENTFRAME/UI-Achievement-Alert-Glow.blp",
    130723: "Interface/BUTTONS/CheckButtonGlow.blp", 130739: "Interface/BUTTONS/UI-ActionButton-Border.blp",
    130841: "Interface/BUTTONS/UI-Quickslot2.blp", 235424: "Interface/BUTTONS/UI-Panel-Button-Glow.blp",
    130874: "Interface/CastingBar/UI-CastingBar-Border.blp", 130877: "Interface/CastingBar/UI-CastingBar-Spark.blp",
    310728: "Interface/CastingBar/UI-CastingBar-SparkRed.blp",
    131006: "Interface/Cooldown/cooldown.blp", 131008: "Interface/Cooldown/edge.blp",
    131009: "Interface/Cooldown/ping4.blp", 131010: "Interface/Cooldown/star4.blp",
    131011: "Interface/Cooldown/starburst.blp", 666943: "Interface/Cooldown/edge-LoC.blp",
    131140: "Interface/FullScreenTextures/LowHealth.blp", 131141: "Interface/FullScreenTextures/OutOfControl.blp",
    132048: "Interface/GossipFrame/ActiveQuestIcon.blp", 132049: "Interface/GossipFrame/AvailableQuestIcon.blp",
    132053: "Interface/GossipFrame/GossipGossipIcon.blp", 365195: "Interface/GossipFrame/IncompleteQuestIcon.blp",
    368364: "Interface/GossipFrame/DailyQuestIcon.blp", 1019848: "Interface/GossipFrame/ChatBubbleGossipIcon.blp",
    136407: "Interface/MAINMENUBAR/UI-MainMenuBar-Dwarf.blp",
    136408: "Interface/MAINMENUBAR/UI-MainMenuBar-EndCap-Dwarf.blp",
    136409: "Interface/MAINMENUBAR/UI-MainMenuBar-EndCap-Human.blp",
    136783: "Interface/QUESTFRAME/UI-HorizontalBreak.blp", 136796: "Interface/QUESTFRAME/UI-QuestItemNameFrame.blp",
    136810: "Interface/QUESTFRAME/UI-QuestTitleHighlight.blp", 450909: "Interface/QUESTFRAME/QuestPortrait.blp",
    894601: "Interface/QUESTFRAME/QuestTypeIcons.blp",
    137009: "Interface/TARGETINGFRAME/UI-RaidTargetingIcons.blp", 137012: "Interface/TARGETINGFRAME/UI-StatusBar.blp",
    137025: "Interface/TARGETINGFRAME/UI-TargetingFrame-Skull.blp",
    237617: "Interface/MONEYFRAME/UI-CopperIcon.blp", 237618: "Interface/MONEYFRAME/UI-GoldIcon.blp",
    237620: "Interface/MONEYFRAME/UI-SilverIcon.blp", 397908: "Interface/LevelUp/LevelUpTex.blp",
    457293: "Interface/SpellActivationOverlay/IconAlert.blp",
    457294: "Interface/SpellActivationOverlay/IconAlertAnts.blp",
    651080: "Interface/COMMON/WhiteIconFrame.blp", 131944: "Interface/GLUES/MODELS/UI_Human/MM_CLOUDS_03.BLP",
    4615764 + 0: "Interface/HUD/UIActionBar2x.BLP",
}

# ---------------------------------------------------------------- what to cut
# A  = atlas member. F = whole game file (optionally a sub-rect).
# Options: name, kind, slice, frames, blend ("add"), notes, atlas_id (to pick
# between duplicate member names), trim (whole files: crop to alpha bbox).

def A(member, **kw):
    return dict(type="atlas", member=member, **kw)


def F(fid, name, **kw):
    return dict(type="file", fid=fid, name=name, **kw)


AB = "ui-hud-actionbar-"
HUD = [
    A(AB + "gryphon-left-2x"), A(AB + "gryphon-right-2x"),
    A(AB + "wyvern-left-2x"), A(AB + "wyvern-right-2x"),
    A(AB + "iconframe-2x", notes="Action button border (normal state)."),
    A(AB + "iconframe-slot-2x", notes="Empty action slot background."),
    A(AB + "iconframe-background", notes="1x only. Dark fill behind a button icon."),
    A(AB + "iconframe-mouseover-2x", notes="Hover state; the game draws it with alphaMode ADD at alpha 0.4 for spell highlight, normal blend for hover."),
    A(AB + "iconframe-down-2x", notes="Pressed state."),
    A(AB + "iconframe-border-2x", notes="Border used when the button is checked/selected (yellow)."),
    A(AB + "iconframe-flash-2x", notes="Red flash (e.g. out of range / auto-attack)."),
    A(AB + "iconframe-addrow-2x"), A(AB + "iconframe-addrow-down-2x"),
    A(AB + "iconframe-mask", notes="Icon mask, 64x64 white rounded square."),
    A(AB + "cast-fill-2x", notes="Fill drawn over a button while casting from it."),
    *[A(f"{AB}page{d}arrow-{s}-2x") for d in ("up", "down") for s in ("up", "mouseover", "down", "disabled")],
    A(AB + "flyout-2x"), A(AB + "flyout-mouseover-2x"), A(AB + "flyout-down-2x"),
    # experience bar
    A("ui-hud-experiencebar-frame-2x", notes="Frame drawn over the bar (the game draws it at a fixed width)."),
    A("ui-hud-experiencebar-background-2x"),
    A("ui-hud-experiencebar-fill-experience-2x"), A("ui-hud-experiencebar-fill-rested-2x"),
    A("ui-hud-experiencebar-fill-prediction-2x"), A("ui-hud-experiencebar-fill-reputation-2x"),
    A("ui-hud-experiencebar-fill-honor-2x"), A("ui-hud-experiencebar-fill-artifactpower-2x"),
    A("ui-hud-experiencebar-frame-pip-2x", notes="Tick between bar segments."),
    A("ui-hud-experiencebar-frame-pip-mouseover-2x"),
    # micro menu
    A("ui-hud-micromenu-buttonbg-up-2x"), A("ui-hud-micromenu-buttonbg-down-2x"),
    *[A(f"ui-hud-micromenu-{b}-{s}-2x") for b in ("spellbookabilities", "questlog", "gamemenu", "achievements")
      for s in ("up", "mouseover", "down", "disabled")],
    A("ui-hud-micromenu-portrait-down-2x", notes="Character button: the game puts the player portrait under this."),
    A("ui-hud-micromenu-portrait-shadow-2x"),
    A("ui-hud-micromenu-collections-up-2x"), A("ui-hud-micromenu-adventureguide-up-2x"),
    A("ui-hud-micromenu-spectalents-up-2x"), A("ui-hud-micromenu-professions-up-2x"),
    A("ui-hud-micromenu-guildcommunities-up-2x"), A("ui-hud-micromenu-groupfinder-up-2x"),
    A("ui-hud-micromenu-highlightalert-2x", notes="Pulsing highlight around a micro button."),
    # cast bar
    A("ui-castingbar-frame-2x"), A("ui-castingbar-background-2x"),
    A("ui-castingbar-filling-standard-2x"), A("ui-castingbar-filling-channel-2x"),
    A("ui-castingbar-filling-applyingcrafting-2x"),
    A("ui-castingbar-full-standard-2x"), A("ui-castingbar-full-channel-2x"),
    A("ui-castingbar-full-glow-standard-2x", notes="Flash when a cast completes."),
    A("ui-castingbar-full-glow-channel-2x"),
    A("ui-castingbar-interrupted-2x"), A("ui-castingbar-uninterruptable-2x"),
    A("ui-castingbar-pip-2x", notes="Spark/edge marker that rides on the fill."),
    A("ui-castingbar-textbox-2x", notes="Plate under the spell name."),
    A("ui-castingbar-shield-2x", notes="Uninterruptible shield."),
    F(130877, "classic-castingbar-spark", blend="add", notes="Classic spark (white on black); use with blend add or the -alpha copy."),
    F(310728, "classic-castingbar-spark-red", blend="add"),
    F(130874, "classic-castingbar-border", notes="Classic cast bar border, full texture."),
    # unit frames (no 2x atlas exists for these)
    A("ui-hud-unitframe-player-portraiton", notes="1x only in the game files."),
    A("ui-hud-unitframe-player-portraiton-bar-health"), A("ui-hud-unitframe-player-portraiton-bar-mana"),
    A("ui-hud-unitframe-player-portraiton-bar-health-status"),
    A("ui-hud-unitframe-player-portraiton-cornerembellishment"),
    A("ui-hud-unitframe-player-portraiton-status", notes="Rest/combat glow ring around the frame."),
    A("ui-hud-unitframe-player-portrait-mask", notes="Circular portrait mask."),
    A("ui-hud-unitframe-target-portraiton"), A("ui-hud-unitframe-target-portraiton-bar-health"),
    A("ui-hud-unitframe-target-portraiton-bar-mana"),
    A("ui-hud-unitframe-target-portraiton-boss-gold-winged-2x", notes="Elite dragon around the target portrait."),
    A("ui-hud-unitframe-target-portraiton-boss-gold", atlas_id=2131),
    # minimap
    A("ui-hud-minimap-frame-2x", notes="Minimap border ring with compass; same pixel size as 1x in the files."),
    A("ui-hud-minimap-frame-mask-2x"),
    *[A(f"ui-hud-minimap-zoom-{d}{s}-2x") for d in ("in", "out") for s in ("", "-mouseover", "-down")],
    A("ui-hud-minimap-mail-up-2x"), A("ui-hud-minimap-tracking-up-2x"),
    A("ui-hud-minimap-button-2x"), A("ui-hud-minimap-arrow-player-2x"),
    # generic status bar
    F(137012, "classic-statusbar", kind="surface", notes="TargetingFrame/UI-StatusBar: the generic white bar fill, tint with colour."),
    # classic action bar fallback
    F(136407, "classic-mainmenubar-dwarf", notes="Whole classic action bar sheet (four 256 px strips)."),
    F(136408, "classic-endcap-dwarf", trim=True, notes="Classic gryphon end cap."),
    F(136409, "classic-endcap-human", trim=True, notes="Classic lion end cap."),
]

QUEST = [
    A("questnormal", notes="Yellow ! (available quest), 64 px in the file."),
    A("questturnin", notes="Yellow ? (ready to turn in)."),
    A("questdaily"), A("questrepeatableturnin"), A("questlegendary"), A("questlegendaryturnin"),
    A("quest-important-available"), A("quest-important-turnin"),
    A("quest-campaign-available"), A("quest-campaign-turnin"),
    A("quest-legendary-available"), A("quest-legendary-turnin"),
    A("quest-wrapper-available"), A("quest-wrapper-turnin"),
    A("quest-in-progress-icon-yellow-2x", notes="Modern in-progress quest icon."),
    A("quest-in-progress-icon-brown-2x", notes="Modern in-progress quest icon (grey/brown ?): the 'working' state."),
    A("sideinprogressquesticon", notes="Gossip list: in-progress side quest (silver ?)."),
    A("importantinprogressquesticon"), A("campaigninprogressquesticon"),
    A("repeatableincompletequesticon"), A("importantincompletequesticon"), A("campaignincompletequesticon"),
    A("campaignavailablequesticon"), A("campaignactivequesticon"),
    A("ui-questicon-turnin-normal"),
    A("ui-questpoi-questbangturnin-2x", notes="Map pin with ?"),
    A("ui-questpoicampaign-questbang-2x"), A("ui-questpoiimportant-questbang-2x"),
    F(365195, "classic-gossip-incomplete-quest", trim=True, notes="Grey ? for an incomplete quest."),
    F(132049, "classic-gossip-available-quest", trim=True),
    F(132048, "classic-gossip-active-quest", trim=True),
    F(368364, "classic-gossip-daily-quest", trim=True),
    F(132053, "classic-gossip-gossip", trim=True, notes="Speech-bubble gossip icon."),
    F(1019848, "classic-gossip-chatbubble", trim=True),
    # quest type icons
    *[A(f"questlog-questtypeicon-{n}-2x") for n in ("quest", "daily", "questfailed", "story", "important",
                                                     "legendary", "dungeon", "raid", "repeatable", "clockyellow")],
    A("questlog-storylineicon-2x"),
    F(894601, "classic-quest-type-icons", notes="Classic QuestTypeIcons sheet, uncut."),
    # objective tracker
    A("ui-questtracker-primary-objective-header-2x"), A("ui-questtracker-secondary-objective-header-2x"),
    A("ui-questtracker-objective-nub-2x"), A("ui-questtracker-tracker-check-2x"),
    A("ui-questtracker-tracker-check-glow-2x"), A("ui-questtracker-objective-fail-2x"),
    A("ui-questtracker-progressbar-frame-2x"), A("ui-questtracker-progressbar-full-channel-2x"),
    A("ui-questtrackerbutton-questitem-frame-2x"),
    A("ui-questtrackerbutton-collapse-all-2x"), A("ui-questtrackerbutton-expand-all-2x"),
    A("objective-header", notes="Older (Legion-era) objective header line."),
    A("objective-nub"),
    # quest log (modern, 11.x) and map quest log
    A("questlog-main-background-2x", kind="surface"),
    A("questlog-frame-2x", notes="Square frame art; likely used as a nine-slice."),
    A("questlog-frame-filigree-2x"), A("questlog-frame-devider-2x"),
    A("questlog-header-glow-yellow-2x"), A("questlog-quest-glow-yellow-2x", notes="Selected-quest highlight."),
    A("questlog-reward-top-frame-2x"), A("questlog-reward-header-top-2x"),
    A("questlog-reward-tile-vertical-2x", kind="surface", notes="Tiles vertically."),
    A("questlog-reward-bottom-2x"), A("questlog-frame-gradient-bottom-2x"),
    A("questlog-tab-2x"), A("questlog-tab-side-2x"), A("questlog-tab-side-glow-select-2x"),
    A("questlog-tab-icon-quest-2x"),
    A("questlog-icon-checkmark-yellow-2x"), A("questlog-icon-expand-2x"), A("questlog-icon-shrink-2x"),
    A("questlog_topdetail"), A("questlog_divider"), A("questlog_bottomdetail"),
    A("campaignheader_selectedglow"),
    A("campaign_headericon_open", atlas_id=103), A("campaign_headericon_closed", atlas_id=103),
    A("questdetails-topoverlay"), A("questdetails-rewardsoverlay"), A("questdetails-rewardsbottomoverlay"),
    A("questdetailsbackgrounds", kind="surface"),
    A("questbg-parchment", kind="surface", notes="Quest detail parchment page."),
    A("questitemborder", notes="Reward item name plate."), A("questitemborder-small"),
    F(450909, "classic-quest-portrait", notes="Classic QuestPortrait frame art, uncut."),
    F(136783, "classic-horizontal-break", trim=True, notes="Gold divider between quest text sections."),
    F(136810, "classic-quest-title-highlight", blend="add"),
    # reward slots
    F(136796, "classic-quest-item-name-frame", trim=True),
    F(130841, "classic-quickslot2", notes="Classic empty item slot (64 px cell inside a 64 texture)."),
    F(651080, "white-icon-frame", trim=True, notes="White item border, tint with item quality colour."),
    A("bags-item-slot64-2x", notes="Modern empty bag slot."),
    A("ui-frame-iconborder"),
    *[A(f"auctionhouse-itemicon-border-{c}", notes="Item quality border.")
      for c in ("white", "gray", "green", "blue", "purple", "orange", "account")],
    # coins
    F(237618, "classic-gold-icon", trim=True), F(237620, "classic-silver-icon", trim=True),
    F(237617, "classic-copper-icon", trim=True),
    A("coin-gold-20x20"), A("coin-silver-20x20"), A("coin-copper-20x20"),
]

FX = [
    F(131140, "low-health", kind="surface", blend="add", notes="Full-screen red vignette, keep full size and stretch to the viewport."),
    F(131141, "out-of-control", kind="surface", blend="add", notes="Full-screen vignette shown while stunned/feared."),
    # level-up / banners / toasts
    F(397908, "classic-levelup-tex", notes="Classic LevelUpTex sheet (gold lines, glow), uncut."),
    A("levelup-bar-gold"), A("levelup-bar-white"), A("levelup-glow-gold"), A("levelup-dot-gold"),
    A("levelup-shadow-upper"), A("levelup-shadow-lower"),
    *[A("bossbanner-" + p) for p in ("bgbanner-top", "bgbanner-mid", "bgbanner-bottom", "topfillagree",
                                      "bottomfillagree", "leftfillagree", "rightfillagree", "skullcircle",
                                      "skullspikes", "redlightning")],
    A("bossbanner-redflash", blend="add"),
    A("lootbanner-itembg"), A("lootbanner-iconglow"),
    A("banner-bgfiligree"), A("banner-filigreeshadow"), A("banner-smallfiligree"),
    A("scenariotrackertoast"), A("scenariotrackertoast-finalfiligree"),
    A("toast-frame"), A("toast-flash"), A("toast-iconbg"),
    A("majorfaction-celebration-toastbg"), A("majorfaction-celebration-bottomglowline"),
    A("loottoast-bg-questrewardupgrade"), A("loottoast-glow"), A("loottoast-sheen", blend="add"),
    A("legendarytoast-background"), A("legendarytoast-orangestarglow"),
    A("legendarytoast-particles1", notes="Ember/spark particle cluster."),
    A("legendarytoast-particles2"), A("legendarytoast-particles3"),
    A("activities-complete-diamond-sparkles", notes="Sparkle burst."),
    A("ui-questtracker-objfx-barglow-2x"), A("ui-questtracker-objfx_lineglow-2x"),
    A("ui-questtracker-objfx-shine-2x"),
    # achievement
    A("ui-achievement-alert-background"), A("ui-achievement-alert-glow-glow", blend="add"),
    A("ui-achievement-alert-glow-shine", blend="add"), A("ui-achievement-iconframe"), A("ui-achievement-bling"),
    F(130650, "classic-achievement-alert-background", trim=True),
    F(235399, "classic-achievement-alert-glow", blend="auto"),
    # action button effects
    A(AB + "proc-loop-flipbook-2x", kind="strip", frames=dict(count=30, columns=5, rows=6, w=101, h=101, duration=1.0),
      notes="Proc glow loop (FlipBook 6 rows x 5 columns, 30 frames, 1 s, per ActionButtonSpellAlerts.xml). Frame box is larger than the button: centre it."),
    A(AB + "proc-start-flipbook-2x", kind="strip", frames=dict(count=30, columns=5, rows=6, w=255, h=255, duration=0.7),
      notes="Proc glow burst before the loop (30 frames, 0.7 s)."),
    A(AB + "casting-complete-glow-2x"), A(AB + "casting-innerglow-2x"),
    A(AB + "channel-complete-glow-2x"),
    F(457293, "classic-icon-alert-spark", rect=(1, 1, 79, 69), blend="auto",
      notes="SpellActivationOverlay/IconAlert, Spark texcoords 0.0078-0.6172 x 0.0039-0.2695."),
    F(457293, "classic-icon-alert-glow", rect=(1, 71, 65, 135), blend="auto",
      notes="SpellActivationOverlay/IconAlert, Inner/OuterGlow texcoords 0.0078-0.5078 x 0.2773-0.5273."),
    F(457294, "classic-icon-alert-ants", kind="strip", blend="auto",
      frames=dict(count=22, columns=5, rows=5, w=48, h=48, sheet="256x256"),
      notes="Marching-ants border: AnimateTexCoords(256,256,48,48,22); frames left-to-right, top-to-bottom, 5 per row."),
    F(131010, "cooldown-star4", blend="auto", notes="Cooldown finish flash."),
    F(131008, "cooldown-edge", blend="auto", notes="Bright edge that sweeps with the cooldown spiral."),
    F(666943, "cooldown-edge-loc", blend="auto"),
    F(131009, "cooldown-ping4", blend="auto"), F(131011, "cooldown-starburst", blend="auto"),
    F(130739, "classic-actionbutton-border", blend="auto", notes="Glow border around an action button (classic)."),
    F(130723, "classic-checkbutton-glow", blend="auto"),
    F(235424, "classic-panel-button-glow", blend="auto"),
    # raid markers
    *[A(f"gm-raidmarker{i}-2x", name=f"raid-marker-{n}") for i, n in
      ((1, "skull"), (2, "cross"), (3, "square"), (4, "moon"), (5, "triangle"), (6, "diamond"), (7, "circle"), (8, "star"))],
    *[F(137009, f"classic-raid-marker-{n}", rect=((i % 4) * 64, (i // 4) * 64, (i % 4) * 64 + 64, (i // 4) * 64 + 64))
      for i, n in enumerate(("star", "circle", "diamond", "triangle", "moon", "square", "cross", "skull"))],
    F(137025, "classic-targeting-skull", trim=True),
    F(131944, "clouds", kind="surface",
      notes="Glues/Models/UI_Human/MM_CLOUDS_03: soft cream login-screen clouds with alpha. Repeats horizontally (repeat-x) without a visible seam; not seamless vertically."),
]

ICONS = [
    ("INV_Scroll_03", "scroll"), ("INV_Letter_15", "letter"), ("INV_Feather_02", "quill"),
    ("INV_Misc_Note_01", "note"), ("INV_Misc_Book_09", "book"), ("INV_Misc_Gear_01", "gear"),
    ("Trade_Engineering", "engineering"), ("INV_Misc_Rune_01", "hearthstone"),
    ("Ability_Warrior_BattleShout", "battle-shout"), ("INV_Misc_Horn_01", "horn"),
    ("Spell_Shadow_EvilEye", "evil-eye"), ("Ability_Hunter_EagleEye", "eagle-eye"),
    ("Spell_Frost_IceShock", "ice-shock"), ("Ability_Kick", "kick"),
    ("Spell_Fire_Fireball02", "fireball"), ("Spell_Arcane_Blast", "arcane-blast"),
    ("Spell_Holy_HolyBolt", "holy-bolt"), ("Spell_Nature_Lightning", "lightning"),
    ("INV_Misc_Bag_08", "bag"), ("INV_Misc_Map_01", "map"), ("INV_Misc_Key_03", "key"),
    ("INV_Misc_Spyglass_03", "spyglass"), ("Trade_BlackSmithing", "blacksmithing"),
    ("INV_Sword_04", "sword"), ("INV_Shield_06", "shield"),
    ("Spell_Arcane_PortalStormWind", "portal"), ("INV_Misc_Orb_01", "orb"),
    ("INV_Misc_QuestionMark", "question-mark"),
]
ICON_IDS = {
    "INV_Scroll_03": 134939, "INV_Letter_15": 133471, "INV_Feather_02": 132915, "INV_Misc_Note_01": 134327,
    "INV_Misc_Book_09": 133741, "INV_Misc_Gear_01": 134063, "Trade_Engineering": 136243,
    "INV_Misc_Rune_01": 134414, "Ability_Warrior_BattleShout": 132333, "INV_Misc_Horn_01": 134227,
    "Spell_Shadow_EvilEye": 136155, "Ability_Hunter_EagleEye": 132172, "Spell_Frost_IceShock": 135856,
    "Ability_Kick": 132219, "Spell_Fire_Fireball02": 135808, "Spell_Arcane_Blast": 135735,
    "Spell_Holy_HolyBolt": 135920, "Spell_Nature_Lightning": 136048, "INV_Misc_Bag_08": 133633,
    "INV_Misc_Map_01": 134269, "INV_Misc_Key_03": 134237, "INV_Misc_Spyglass_03": 134442,
    "Trade_BlackSmithing": 136241, "INV_Sword_04": 135274, "INV_Shield_06": 134952,
    "Spell_Arcane_PortalStormWind": 135748, "INV_Misc_Orb_01": 134333, "INV_Misc_QuestionMark": 134400,
}

# ---------------------------------------------------------------- helpers

def clean_name(member):
    n = member.lower().lstrip("_!")
    for p in ("ui-hud-", "ui-"):
        if n.startswith(p):
            n = n[len(p):]
            break
    if n.endswith("-2x"):
        n = n[:-3]
    return n.replace("_", "-")


def is_additive(im):
    """A texture drawn on opaque black (alpha ~255 everywhere, dark corners)."""
    a = im.getchannel("A")
    lo, _ = a.getextrema()
    if lo < 250:
        return False
    w, h = im.size
    corners = [im.getpixel((x, y)) for x in (0, w - 1) for y in (0, h - 1)]
    return all(max(c[:3]) < 24 for c in corners)


def luminance_alpha(im):
    """Additive art -> normal-blend art: alpha = brightest channel, colour
    un-premultiplied, so 'source-over' looks like 'add' on dark backgrounds."""
    px = im.load()
    out = Image.new("RGBA", im.size)
    po = out.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            m = max(r, g, b)
            if m == 0:
                po[x, y] = (0, 0, 0, 0)
                continue
            po[x, y] = (min(255, r * 255 // m), min(255, g * 255 // m), min(255, b * 255 // m), m * a // 255)
    return out


def trim(im):
    bbox = im.getchannel("A").point(lambda v: 255 if v > 2 else 0).getbbox()
    return (im.crop(bbox), bbox) if bbox else (im, (0, 0) + im.size)


# ---------------------------------------------------------------- build

def build_frame_nineslice(atlases, members, out):
    """Compose the 2x action bar frame nine-slice into one border-image."""
    p = "ui-hud-actionbar-frame-nineslice-"
    parts = {k: crop_member(atlases, members, p + k + "-2x")[0] for k in
             ("cornertopleft", "cornertopright", "cornerbottomleft", "cornerbottomright")}
    for k in ("edgetop", "edgebottom"):
        parts[k] = crop_member(atlases, members, "_" + p + k + "-2x")[0]
    for k in ("edgeleft", "edgeright"):
        parts[k] = crop_member(atlases, members, "!" + p + k + "-2x")[0]
    L, R = parts["cornertopleft"].width, parts["cornertopright"].width
    T, B = parts["cornertopleft"].height, parts["cornerbottomleft"].height
    cw, ch = parts["edgetop"].width, parts["edgeleft"].height
    W, H = L + cw + R, T + ch + B
    img = Image.new("RGBA", (W, H))
    img.paste(parts["cornertopleft"], (0, 0)); img.paste(parts["cornertopright"], (L + cw, 0))
    img.paste(parts["cornerbottomleft"], (0, T + ch)); img.paste(parts["cornerbottomright"], (L + cw, T + ch))
    img.paste(parts["edgetop"], (L, 0)); img.paste(parts["edgebottom"], (L, T + ch))
    img.paste(parts["edgeleft"], (0, T)); img.paste(parts["edgeright"], (L + cw, T))
    out.append(save("hud", "actionbar-frame-nineslice", img, dict(
        site="wago.tools", fileDataID=4615764, path=PATHS[4615764],
        atlas=[p + k + "-2x" for k in ("cornertopleft", "cornertopright", "cornerbottomleft", "cornerbottomright")]
        + ["_" + p + "edgetop-2x", "_" + p + "edgebottom-2x", "!" + p + "edgeleft-2x", "!" + p + "edgeright-2x"]),
        kind="nineslice", slice=dict(top=T, right=R, bottom=B, left=L, repeat="repeat", fill=False),
        notes="Composed from the game's eight 2x pieces: the stone/metal border around the action bar. Edges tile; no centre."))
    # divider three-slice
    d = "ui-hud-actionbar-frame-divider-threeslice-"
    el = crop_member(atlases, members, d + "edgeleft-2x")[0]
    er = crop_member(atlases, members, d + "edgeright-2x")[0]
    c = crop_member(atlases, members, "_" + d + "center-2x")[0]
    img = Image.new("RGBA", (el.width + c.width + er.width, max(el.height, c.height, er.height)))
    img.paste(el, (0, 0)); img.paste(c, (el.width, 0)); img.paste(er, (el.width + c.width, 0))
    out.append(save("hud", "actionbar-divider-threeslice", img, dict(
        site="wago.tools", fileDataID=4615764, path=PATHS[4615764],
        atlas=[d + "edgeleft-2x", "_" + d + "center-2x", d + "edgeright-2x"]),
        kind="threeslice", slice=dict(left=el.width, right=er.width, repeat="repeat"),
        notes="Horizontal divider between action bar rows; centre tiles."))
    for m in ("ui-hud-actionbar-frame-divider-bordertop-2x", "ui-hud-actionbar-frame-divider-borderbottom-2x",
              "!ui-hud-actionbar-frame-divider-bordercenter-2x"):
        img, src = crop_member(atlases, members, m)
        out.append(save("hud", clean_name(m), img, src, kind="sprite", scale=2,
                        notes="Vertical divider piece between action bar button groups."))
    # background nine-slice (1x only)
    b = "ui-hud-actionbar-frame-background-nineslice-"
    bp = {k: crop_member(atlases, members, b + k)[0] for k in
          ("cornertopleft", "cornertopright", "cornerbottomleft", "cornerbottomright", "center")}
    for k in ("edgetop", "edgebottom"):
        bp[k] = crop_member(atlases, members, "_" + b + k)[0]
    for k in ("edgeleft", "edgeright"):
        bp[k] = crop_member(atlases, members, "!" + b + k)[0]
    L, R = bp["cornertopleft"].width, bp["cornertopright"].width
    T, B = bp["cornertopleft"].height, bp["cornerbottomleft"].height
    cw, ch = bp["edgetop"].width, bp["edgeleft"].height
    img = Image.new("RGBA", (L + cw + R, T + ch + B))
    img.paste(bp["center"].resize((cw, ch)), (L, T))
    img.paste(bp["cornertopleft"], (0, 0)); img.paste(bp["cornertopright"], (L + cw, 0))
    img.paste(bp["cornerbottomleft"], (0, T + ch)); img.paste(bp["cornerbottomright"], (L + cw, T + ch))
    img.paste(bp["edgetop"], (L, 0)); img.paste(bp["edgebottom"], (L, T + ch))
    img.paste(bp["edgeleft"], (0, T)); img.paste(bp["edgeright"], (L + cw, T))
    out.append(save("hud", "actionbar-background-nineslice", img, dict(
        site="wago.tools", fileDataID=4613342, path="Interface/HUD/UIActionBar.BLP",
        atlas=[b + "*"]), kind="nineslice", scale=1,
        slice=dict(top=T, right=R, bottom=B, left=L, repeat="stretch", fill=True),
        notes="Dark translucent backing behind action buttons (1x only); centre is a stretched 4x4 fill."))


def crop_member(atlases, members, name, atlas_id=None):
    rows = members.get(name.lower())
    if not rows:
        raise KeyError(name)
    if atlas_id:
        rows = [r for r in rows if int(r["UiTextureAtlasID"]) == atlas_id] or rows
    r = rows[0]
    at = atlases[int(r["UiTextureAtlasID"])]
    fid = int(at["FileDataID"])
    sheet = game_file(fid)
    aw, ah = int(at["AtlasWidth"]), int(at["AtlasHeight"])
    if sheet.size != (aw, ah):  # atlas coordinates are in AtlasWidth x AtlasHeight space
        sheet = sheet.resize((aw, ah), Image.LANCZOS)
    l, rr = int(r["CommittedLeft"]), int(r["CommittedRight"])
    t, b = int(r["CommittedTop"]), int(r["CommittedBottom"])
    img = sheet.crop((l, t, rr, b))
    src = dict(site="wago.tools", fileDataID=fid, path=PATHS.get(fid, f"fileDataID {fid}"),
               atlas=r["CommittedName"], rect=dict(x=l, y=t, w=rr - l, h=b - t))
    return img, src


def save(group, name, img, source, kind="sprite", scale=None, blend=None, slice=None, frames=None, notes=""):
    d = SPRITES / group
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{name}.png"
    img.save(f, optimize=True)
    if scale is None:
        scale = 2 if str(source.get("atlas", "")).lower().endswith("-2x") or "2x" in str(source.get("atlas", "")) else 1
    e = dict(name=name, file=str(f.relative_to(ROOT)), w=img.width, h=img.height, source=source, kind=kind, scale=scale)
    if slice:
        e["slice"] = slice
    if frames:
        e["frames"] = frames
    if blend == "add":
        e["blend"] = "add"
        alpha = luminance_alpha(img)
        fa = d / f"{name}-alpha.png"
        alpha.save(fa, optimize=True)
        e["alphaFile"] = str(fa.relative_to(ROOT))
    if notes:
        e["notes"] = notes
    print(f"  {group}/{name} {img.width}x{img.height}")
    return e


def process(group, specs, atlases, members):
    out = []
    for s in specs:
        notes = s.get("notes", "")
        if s["type"] == "atlas":
            img, src = crop_member(atlases, members, s["member"], s.get("atlas_id"))
            name = s.get("name") or clean_name(s["member"])
        else:
            img = game_file(s["fid"])
            src = dict(site="wago.tools", fileDataID=s["fid"], path=PATHS[s["fid"]])
            name = s["name"]
            if s.get("rect"):
                img = img.crop(s["rect"])
                x0, y0, x1, y1 = s["rect"]
                src["rect"] = dict(x=x0, y=y0, w=x1 - x0, h=y1 - y0)
            elif s.get("trim"):
                img, bb = trim(img)
                src["rect"] = dict(x=bb[0], y=bb[1], w=bb[2] - bb[0], h=bb[3] - bb[1])
        blend = s.get("blend")
        if blend == "auto":
            blend = "add" if is_additive(img) else None
        out.append(save(group, name, img, src, kind=s.get("kind", "sprite"), blend=blend,
                        slice=s.get("slice"), frames=s.get("frames"), notes=notes))
    return out


def process_icons():
    out = []
    for tex, name in ICONS:
        fid = ICON_IDS[tex]
        img = game_file(fid)
        if img.size != (64, 64):
            img = img.resize((64, 64), Image.LANCZOS)
        out.append(save("icons", name, img, dict(site="wago.tools", fileDataID=fid, path=f"Interface/ICONS/{tex}.blp"),
                        scale=1, notes=f"{tex}. Square 64 px with the game's own dark bevel; the game crops ~5 px each side (texcoords 0.08-0.92) inside action slots."))
    return out


# ---------------------------------------------------------------- contact sheets

def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def checker(w, h, a=(28, 28, 32), b=(44, 44, 50), s=8):
    im = Image.new("RGBA", (w, h), a + (255,))
    d = ImageDraw.Draw(im)
    for y in range(0, h, s):
        for x in range((y // s) % 2 * s, w, 2 * s):
            d.rectangle((x, y, x + s - 1, y + s - 1), fill=b + (255,))
    return im


def contact_sheets(entries):
    SHEETS.mkdir(parents=True, exist_ok=True)
    for old in SHEETS.glob("hud-*.png"):
        old.unlink()
    f, ft = font(11), font(20)
    MAXW, MAXH, PAD, LBL = 2360, 2400, 10, 30
    cells = []
    for group, es in entries:
        for e in es:
            im = Image.open(ROOT / e["file"]).convert("RGBA")
            k = 1.0
            if im.width > 520 or im.height > 420:
                k = min(520 / im.width, 420 / im.height)
                im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            label = f"{group}/{e['name']}  {e['w']}x{e['h']}" + (f"  (shown {k:.0%})" if k < 1 else "")
            if e.get("blend") == "add":
                label += "  [add]"
            cells.append((group, label, im))
    pages, page, x, y, rowh = [], [], PAD, 40, 0
    for group, label, im in cells:
        lw = int(f.getlength(label)) + 4
        cw = max(im.width * 2 + PAD * 3, lw)
        ch = im.height + LBL + PAD
        if x + cw > MAXW:
            x, y, rowh = PAD, y + rowh + PAD, 0
        if y + ch > MAXH:
            pages.append(page); page, x, y, rowh = [], PAD, 40, 0
        page.append((x, y, cw, label, im))
        x += cw + PAD
        rowh = max(rowh, ch)
    pages.append(page)
    paths = []
    for i, page in enumerate(pages, 1):
        H = max(y + im.height + LBL + PAD for x, y, cw, label, im in page) + PAD
        W = min(MAXW + PAD, max(x + cw for x, y, cw, label, im in page) + PAD)
        sheet = Image.new("RGBA", (W, H), (20, 20, 22, 255))
        d = ImageDraw.Draw(sheet)
        d.text((PAD, 8), f"Azeroth theme: HUD / quest / fx / icons sprites, sheet {i}/{len(pages)}. Each sprite on mid-grey (left) and dark checker (right), native size unless noted.", font=ft, fill=(230, 200, 90, 255))
        for x, y, cw, label, im in page:
            g = Image.new("RGBA", im.size, (128, 128, 128, 255)); g.alpha_composite(im)
            c = checker(*im.size); c.alpha_composite(im)
            sheet.paste(g, (x, y)); sheet.paste(c, (x + im.width + PAD, y))
            d.text((x, y + im.height + 4), label, font=f, fill=(225, 225, 225, 255))
        p = SHEETS / f"hud-{i}.png"
        sheet.convert("RGB").save(p, optimize=True)
        paths.append(p)
        print(f"sheet {p} {W}x{H}")
    return paths


def main():
    atlases, members = load_db()
    for g in GROUPS:
        shutil.rmtree(SPRITES / g, ignore_errors=True)
    MANIFEST.mkdir(parents=True, exist_ok=True)
    results = []
    print("hud")
    hud = process("hud", HUD, atlases, members)
    build_frame_nineslice(atlases, members, hud)
    results.append(("hud", hud))
    print("quest")
    results.append(("quest", process("quest", QUEST, atlases, members)))
    print("fx")
    results.append(("fx", process("fx", FX, atlases, members)))
    print("icons")
    results.append(("icons", process_icons()))
    for g, es in results:
        (MANIFEST / f"{g}.json").write_text(json.dumps(es, indent=2) + "\n")
    contact_sheets(results)


if __name__ == "__main__":
    main()
