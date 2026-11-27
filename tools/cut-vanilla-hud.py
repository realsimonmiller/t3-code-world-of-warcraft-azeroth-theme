#!/usr/bin/env python3
"""Cut the classic (1.12) HUD, quest, effects and icon sprites from the person's own game files.

    uv run --with pillow python -I tools/cut-vanilla-hud.py

Reads only assets/raw/vanilla/png/Interface/** (PNG copies of the game's BLP textures) and
assets/raw/vanilla/assembled/*.png (for checking). The game's own layout code in
assets/raw/vanilla/raw/Interface/FrameXML/*.xml is the authority for every cut: each manifest entry's
"source" names the texture, the XML file and frame, and the TexCoords or pixel rectangle used.
Nothing in the upload is executed; it is opened as image data only.

Writes (and regenerates from scratch on every run, so it is idempotent):
  assets/sprites/{vhud,vquest,vfx,vicons}/*.png
  assets/manifest/{vhud,vquest,vfx,vicons}.json
  docs/contact-sheets/vanilla-hud-*.png
  assets/raw/wallpapers/vanilla/*.png  (backdrop candidates, not in git)

Rules: pixels are cut and assembled exactly as the game draws them. No resampling, no repainting.
The one colour operation is the game's own vertex colour (SetVertexColor / SetStatusBarColor),
applied as a multiply to the grey bar textures where the game does it, and the additive-to-alpha
conversion for the "-alpha" companions of textures the game draws with alphaMode ADD.
"""
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
VAN = ROOT / "assets" / "raw" / "vanilla"
PNG = VAN / "png" / "Interface"
ASM = VAN / "assembled"
SPRITES = ROOT / "assets" / "sprites"
MANIFEST = ROOT / "assets" / "manifest"
SHEETS = ROOT / "docs" / "contact-sheets"
WALL = ROOT / "assets" / "raw" / "wallpapers" / "vanilla"
GROUPS = ("vhud", "vquest", "vfx", "vicons")
OUT = {g: [] for g in GROUPS}
CHECKS = []  # lines for the end-of-run report


# ------------------------------------------------------------------ helpers

def load(tex):
    """tex like 'MainMenuBar/UI-MainMenuBar-Dwarf' -> RGBA image."""
    p = PNG / f"{tex}.png"
    if not p.exists():
        raise FileNotFoundError(p)
    return Image.open(p).convert("RGBA")


def src(tex, xml=None, rect=None, texcoords=None, flip=None, **more):
    s = {"texture": f"Interface/{tex}.blp", "png": str((PNG / f"{tex}.png").relative_to(ROOT))}
    if xml:
        s["xml"] = xml
    if texcoords:
        s["texCoords"] = texcoords
    if rect:
        x0, y0, x1, y1 = rect
        s["rect"] = {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
    if flip:
        s["flip"] = flip
    s.update(more)
    return s


def tc_rect(im, l, r, t, b):
    """TexCoords -> (box, flip). Coordinates are fractions of the texture size."""
    W, H = im.size
    x0, x1 = sorted((round(l * W), round(r * W)))
    y0, y1 = sorted((round(t * H), round(b * H)))
    flip = ("h" if l > r else "") + ("v" if t > b else "")
    return (x0, y0, x1, y1), flip or None


def cut_tc(tex, l, r, t, b):
    im = load(tex)
    box, flip = tc_rect(im, l, r, t, b)
    out = im.crop(box)
    if flip and "h" in flip:
        out = out.transpose(Image.FLIP_LEFT_RIGHT)
    if flip and "v" in flip:
        out = out.transpose(Image.FLIP_TOP_BOTTOM)
    return out, box, flip, {"left": l, "right": r, "top": t, "bottom": b}


def alpha_bbox(im, thr=2):
    return im.getchannel("A").point(lambda v: 255 if v > thr else 0).getbbox()


def lum_bbox(im, thr=6):
    return im.convert("RGB").point(lambda v: 255 if v > thr else 0).convert("L").point(lambda v: 255 if v else 0).getbbox()


def is_additive(im):
    a = im.getchannel("A")
    lo, _ = a.getextrema()
    if lo < 250:
        return False
    w, h = im.size
    corners = [im.getpixel((x, y)) for x in (0, w - 1) for y in (0, h - 1)]
    return all(max(c[:3]) < 24 for c in corners)


def luminance_alpha(im):
    """Additive art -> normal-blend art: alpha = brightest channel (times the texture's own
    alpha), colour un-premultiplied, so source-over on a dark page looks like the game's ADD."""
    px = im.load()
    out = Image.new("RGBA", im.size)
    po = out.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            m = max(r, g, b)
            if m == 0 or a == 0:
                po[x, y] = (0, 0, 0, 0)
                continue
            po[x, y] = (min(255, r * 255 // m), min(255, g * 255 // m), min(255, b * 255 // m), m * a // 255)
    return out


def vertex_colour(im, r, g, b, a=1.0):
    """The game's SetVertexColor: multiply each channel."""
    px = im.load()
    out = Image.new("RGBA", im.size)
    po = out.load()
    for y in range(im.height):
        for x in range(im.width):
            pr, pg, pb, pa = px[x, y]
            po[x, y] = (round(pr * r), round(pg * g), round(pb * b), round(pa * a))
    return out


def save(group, name, img, source, kind="sprite", blend=None, slice=None, frames=None, notes="", **extra):
    assert name == name.lower() and " " not in name and "_" not in name, name
    d = SPRITES / group
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{name}.png"
    img = img.convert("RGBA")
    img.save(f, optimize=True)
    e = {"name": name, "file": str(f.relative_to(ROOT)), "w": img.width, "h": img.height, "source": source,
         "kind": kind, "scale": 1}
    if slice:
        e["slice"] = slice
    if frames:
        e["frames"] = frames
    if blend == "auto":
        blend = "add" if is_additive(img) else None
    if blend == "add":
        e["blend"] = "add"
        fa = d / f"{name}-alpha.png"
        luminance_alpha(img).save(fa, optimize=True)
        e["alphaFile"] = str(fa.relative_to(ROOT))
    e.update(extra)
    if notes:
        e["notes"] = notes
    if any(x["name"] == name for x in OUT[group]):
        raise SystemExit(f"duplicate {group}/{name}")
    OUT[group].append(e)
    return e


def whole(group, name, tex, xml=None, blend=None, trim=False, notes="", kind="sprite", **extra):
    im = load(tex)
    rect = None
    if trim:
        bb = alpha_bbox(im) if not is_additive(im) else lum_bbox(im)
        if bb and bb != (0, 0) + im.size:
            im = im.crop(bb)
            rect = bb
    return save(group, name, im, src(tex, xml, rect=rect), kind=kind, blend=blend, notes=notes, **extra)


def rect_cut(group, name, tex, box, xml=None, blend=None, notes="", kind="sprite", flip=None, **extra):
    im = load(tex).crop(box)
    if flip == "h":
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return save(group, name, im, src(tex, xml, rect=box, flip=flip), kind=kind, blend=blend, notes=notes, **extra)


def tc_cut(group, name, tex, l, r, t, b, xml=None, blend=None, notes="", kind="sprite", **extra):
    im, box, flip, tcs = cut_tc(tex, l, r, t, b)
    return save(group, name, im, src(tex, xml, rect=box, texcoords=tcs, flip=flip), kind=kind, blend=blend,
                notes=notes, **extra)


# ------------------------------------------------------------------ the main action bar
# MainMenuBar.xml: MainMenuBar is 1024x53. MainMenuBarTexture0..3 are 256x43, anchored BOTTOM at
# x -384/-128/128/384, from UI-MainMenuBar-Dwarf with TexCoords top 0.83203125/0.58203125/
# 0.33203125/0.08203125 to bottom 1.0/0.75/0.5/0.25. MainMenuXPBarTexture0..3 are 256x10 from the
# rows directly above (0.79296875.., 0.54296875.., 0.29296875.., 0.04296875..), anchored BOTTOM
# y+3 inside the 1024x13 MainMenuExpBar at the top of the bar. So each quarter of the bar is one
# contiguous 256x53 band of the texture: rows 203, 139, 75 and 11 to +53.
# End caps: 128x128 UI-MainMenuBar-EndCap-Dwarf anchored BOTTOM at x -544 and +544 (the right
# one with TexCoords 1,0,0,1, i.e. mirrored): they reach 96 px past each end of the bar.

BAR_BANDS = [203, 139, 75, 11]
BAR_TC = [(0.79296875, 1.0), (0.54296875, 0.75), (0.29296875, 0.5), (0.04296875, 0.25)]
XML_BAR = "FrameXML/MainMenuBar.xml MainMenuBarArtFrame: MainMenuBarTexture0-3 (256x43) + MainMenuExpBar: MainMenuXPBarTexture0-3 (256x10)"
# Sections of the 1024-wide bar, in bar pixels (half-open), measured on the art and checked
# against the XML: ActionButton1 at BOTTOMLEFT x8 y4, 36 px, then +6 px (pitch 42);
# ActionBarUp/DownButton centred at x522; CharacterMicroButton at x552, 29 px wide, pitch 26;
# MainMenuBarBackpackButton BOTTOMRIGHT -6, 37 px, bags 37 px with -5 gaps; the performance bar
# at BOTTOMRIGHT -227.
SEC = {
    "left-end": (0, 8),
    "slots12": (0, 512),
    "slot": (386, 428),
    "page": (512, 550),
    "micro": (550, 766),
    "perf": (766, 812),
    "bags": (812, 1024),
    "right-end": (1016, 1024),
}


def bar53(race, keyring=False):
    tex = f"MainMenuBar/UI-MainMenuBar-{race}"
    im = load(tex)
    bar = Image.new("RGBA", (1024, 53))
    for i, top in enumerate(BAR_BANDS):
        bar.paste(im.crop((0, top, 256, top + 53)), (i * 256, 0))
    if keyring:
        # MainMenuBar.lua MainMenuBar_UpdateKeyRing: Texture3 -> UI-MainMenuBar-KeyRing TexCoords
        # 0,1,0.1640625,0.5 and Texture2 -> 0,1,0.6640625,1 (the 43 bar rows only).
        k = load("MainMenuBar/UI-MainMenuBar-KeyRing")
        bar.paste(k.crop((0, 85, 256, 128)), (512, 10))
        bar.paste(k.crop((0, 21, 256, 64)), (768, 10))
    return bar


def endcap(race):
    return load(f"MainMenuBar/UI-MainMenuBar-EndCap-{race}")


def full_bar(race, cap_race, keyring=False):
    bar = bar53(race, keyring)
    cap = endcap(cap_race)
    out = Image.new("RGBA", (1216, 128))
    out.alpha_composite(bar, (96, 75))
    out.alpha_composite(cap, (0, 0))
    out.alpha_composite(cap.transpose(Image.FLIP_LEFT_RIGHT), (1088, 0))
    return out


def compare_with_assembled(mine, asm_name, race):
    """Count differing pixels outside the 12 icon slots and the XP fill row."""
    a = Image.open(ASM / asm_name).convert("RGBA")
    pa, pb = a.load(), mine.load()

    def skip(x, y):
        if 75 <= y < 88:
            return True  # XP bar: the person's picture has an XP fill drawn in
        bx = x - 96
        for k in range(12):  # icon + the game's UI-Quickslot2 normal texture around it
            if 8 + 42 * k - 6 <= bx < 8 + 42 * k + 42 and 84 <= y < 128:
                return True
        return False
    n = tot = 0
    for y in range(128):
        for x in range(1216):
            if skip(x, y):
                continue
            tot += 1
            if pa[x, y] != pb[x, y]:
                n += 1
    CHECKS.append(f"actionbar-{race} vs assembled/{asm_name}: {n} of {tot} pixels differ outside icon slots and XP fill")
    return n


def cut_actionbar():
    G = "vhud"
    for race, cap, asm in (("Dwarf", "Dwarf", "action-bar-dwarf.png"), ("Human", "Human", "action-bar-human.png"),
                           ("NightElf", "Dwarf", None)):
        rn = race.lower()
        img = full_bar(race, cap)
        if asm:
            compare_with_assembled(img, asm, rn)
        save(G, f"actionbar-{rn}", img,
             src(f"MainMenuBar/UI-MainMenuBar-{race}", XML_BAR, bands=[{"y": t, "h": 53} for t in BAR_BANDS],
                 texCoordsBands=[{"top": a, "bottom": b} for a, b in BAR_TC],
                 endCaps=f"Interface/MainMenuBar/UI-MainMenuBar-EndCap-{cap}.blp at BOTTOM x-544 and x+544 (right mirrored, TexCoords 1,0,0,1)"),
             kind="surface",
             notes=(f"The whole main bar, empty, as the game assembles it: bar 1024x53 at x96 y75 (XP frame rows 0-10 of it, "
                    f"bar art rows 10-53), {cap} end caps 128x128 at x0 and x1088. XP cells are transparent: put the XP fill "
                    f"(or the game's black at 50% alpha, 1024x13) behind rows 75-88. "
                    + ("1.12 itself only uses the Dwarf texture; this race variant is in the files but unused by FrameXML. " if race != "Dwarf" else "")
                    + "Fixed art: draw at its own size, do not stretch."))
        if race == "Dwarf":
            save(G, "actionbar-dwarf-keyring", full_bar(race, cap, keyring=True),
                 src("MainMenuBar/UI-MainMenuBar-KeyRing", "FrameXML/MainMenuBar.lua MainMenuBar_UpdateKeyRing",
                     texCoordsBands=[{"texture": 2, "top": 0.6640625, "bottom": 1}, {"texture": 3, "top": 0.1640625, "bottom": 0.5}]),
                 kind="surface", notes="The bar once a key is owned: Texture2/3 swapped to UI-MainMenuBar-KeyRing, which adds the keyring pocket left of the bags. Same layout as actionbar-dwarf.")
            save(G, "actionbar-dwarf-nocaps", bar53(race), src(f"MainMenuBar/UI-MainMenuBar-{race}", XML_BAR), kind="surface",
                 notes="The bar alone, 1024x53 = the MainMenuBar frame (XP frame rows 0-10, bar rows 10-53). End caps sit at x-96 and x992, bottom-aligned.")
        bar = bar53(race)
        art = bar.crop((0, 10, 1024, 53))  # the 43 bar rows
        suf = "" if race == "Dwarf" else f"-{rn}"
        # the 12-slot section and the one repeating slot tile, per race (the carvings differ)
        x0, x1 = SEC["slots12"]
        save(G, f"actionbar-slots12{suf}", art.crop((x0, 0, x1, 43)),
             src(f"MainMenuBar/UI-MainMenuBar-{race}", XML_BAR + "; bar x 0-512 = MainMenuBarTexture0 + Texture1",
                 rects=[{"x": 0, "y": 213, "w": 256, "h": 43}, {"x": 0, "y": 149, "w": 256, "h": 43}]),
             notes="The 12-button section: left end (8 px) + 12 pockets at pitch 42 (ActionButton1 at x8 y4 from the bottom, 36x36, then +6). Fixed: draw at 512x43.")
        x0, x1 = SEC["slot"]
        save(G, f"actionbar-slot{suf}", art.crop((x0, 0, x1, 43)),
             src(f"MainMenuBar/UI-MainMenuBar-{race}", XML_BAR + "; the 10th pocket (bar x 386-428)", rect=(130, 149, 172, 192)),
             tiling={"x": "repeat", "period": 42, "y": "none"},
             notes="ONE slot tile that repeats: the pocket (button at x0-36, y3-39 of the tile; the game's button is 36x36 at 4 px above the bar bottom) + the 6 px separator on its right. Repeat at its own width 42 (background-repeat: repeat-x, never stretch). Start the row after actionbar-left-end; the last tile's separator closes the row. Hand-drawn pockets differ slightly from each other, so a repeated row is very close to, not identical with, the game's own 12.")
        if race != "Dwarf":
            continue
        for key in ("left-end", "page", "perf", "bags", "right-end"):
            x0, x1 = SEC[key]
            notes = {
                "left-end": "Left end of the bar before the first pocket (bar x 0-8). Fixed.",
                "page": "Action page section (bar x 512-550): two pockets for the page arrows (ActionBarUpButton centred at x522 y22 from the top of the 53 px bar, i.e. y12 of this 43 px art, DownButton at y32) and the page number box (MainMenuBarPageNumber centred x+30 y-5 from the bar centre). Fixed.",
                "perf": "The performance (latency) bar pocket and its separators (bar x 766-812). The transparent window at x17-30 shows vhud/performance-bar behind it (MainMenuBarPerformanceBarFrame BOTTOMRIGHT -227 -10, 16x64 texture drawn 20x66, vertex coloured green/yellow/red by latency). Fixed.",
                "bags": "The bag section and the bar's right end (bar x 812-1024): four bag pockets and the backpack pocket (MainMenuBarBackpackButton BOTTOMRIGHT -6 2, 37x37; CharacterBag0-3Slot 37x37 left of it with -5 gaps). Fixed.",
                "right-end": "Right end of the bar after the backpack pocket (bar x 1016-1024). Fixed.",
            }[key]
            save(G, f"actionbar-{key}", art.crop((x0, 0, x1, 43)), src("MainMenuBar/UI-MainMenuBar-Dwarf", XML_BAR + f"; bar x {x0}-{x1}"), notes=notes)
        # the micro-button recess: a three-slice whose middle is a seamless tile cut from the art
        L = art.crop((550, 0, 572, 43))
        M = art.crop((648, 0, 689, 43))
        R = art.crop((744, 0, 766, 43))
        rec = Image.new("RGBA", (L.width + M.width + R.width, 43))
        rec.paste(L, (0, 0)); rec.paste(M, (L.width, 0)); rec.paste(R, (L.width + M.width, 0))
        save(G, "actionbar-recess", rec, src("MainMenuBar/UI-MainMenuBar-Dwarf", XML_BAR + "; bar x 550-572 (left), 648-689 (middle tile), 744-766 (right)"),
             kind="threeslice", slice={"left": L.width, "right": R.width, "repeat": "repeat"},
             tiling={"x": "repeat", "period": M.width},
             notes="The dark recess where the micro buttons sit, for any width: left cap 22, middle 41 px tile (repeat, do not stretch: it is noisy stone, a stretch smears it), right cap 22. The one plain section of the bar: use it as the bar's filler where T3 needs width. 1.12 has no separate stone filler texture.")
        save(G, "actionbar-micro", art.crop((550, 0, 766, 43)),
             src("MainMenuBar/UI-MainMenuBar-Dwarf", XML_BAR + "; bar x 550-766"),
             notes="The micro-button section as the game has it (216x43). CharacterMicroButton at x552 (x2 here), y2 from the bottom; 8 buttons 29x58 at pitch 26 (each overlaps the next by 3), reaching 18 px above the bar.")
        # XP bar
        xp = bar.crop((0, 0, 1024, 10))
        save(G, "xpbar-frame", xp, src("MainMenuBar/UI-MainMenuBar-Dwarf", "FrameXML/MainMenuBar.xml MainMenuXPBarTexture0-3 (256x10, BOTTOM y+3 in MainMenuExpBar)", texCoordsBands=[{"top": a, "bottom": round(a + 10 / 256, 8)} for a, _ in BAR_TC]),
             kind="surface", notes="The XP bar frame, 1024x10: 20 cells, transparent inside. It sits on rows 0-10 of the 53 px bar; the fill (MainMenuExpBar, 1024x13, rows 0-13) shows through the cells. Fixed at 1024, or use xpbar-frame-tile for other widths.")
        t = Image.new("RGBA", (6 + 51 + 6, 10))
        t.paste(xp.crop((0, 0, 6, 10)), (0, 0)); t.paste(xp.crop((56, 0, 107, 10)), (6, 0)); t.paste(xp.crop((1018, 0, 1024, 10)), (57, 0))
        save(G, "xpbar-frame-tile", t, src("MainMenuBar/UI-MainMenuBar-Dwarf", "MainMenuXPBarTexture0 (bar x 0-6 left end, 56-107 one cell + divider), MainMenuXPBarTexture3 (bar x 1018-1024 right end)"),
             kind="threeslice", slice={"left": 6, "right": 6, "repeat": "repeat"}, tiling={"x": "repeat", "period": 51},
             notes="XP frame for any width: left end 6, one 51 px cell (48 transparent + 3 px divider) that repeats, right end 6. The game's cells are 51 apart. Repeat, never stretch.")
        bg = Image.new("RGBA", (1024, 13), (0, 0, 0, 128))
        bg.alpha_composite(xp, (0, 0))
        save(G, "xpbar-empty", bg, src("MainMenuBar/UI-MainMenuBar-Dwarf", "MainMenuExpBar: BACKGROUND Color 0,0,0,0.5 (1024x13) + MainMenuXPBarTexture0-3"),
             kind="surface", notes="The XP bar with no XP, as the game shows it: 50% black under the frame, 1024x13 (the bottom 3 rows go under the bar art).")
    # end caps, cut tight, with their offsets relative to the 1024x53 bar
    for race, nm in (("Dwarf", "gryphon"), ("Human", "lion")):
        cap = endcap(race)
        x0, y0, x1, y1 = alpha_bbox(cap)
        left = cap.crop((x0, y0, x1, y1))
        tex = f"MainMenuBar/UI-MainMenuBar-EndCap-{race}"
        common = "1.12 FrameXML only uses the Dwarf gryphon; the Human lion is in the files and pairs with the Human bar." if race == "Human" else ""
        save("vhud", f"{nm}-left", left, src(tex, "FrameXML/MainMenuBar.xml MainMenuBarLeftEndCap (128x128, BOTTOM x-544)", rect=(x0, y0, x1, y1)),
             offset={"x": -96 + x0, "y": (y0 - 75), "bottom": 128 - y1, "relativeTo": "the 1024x53 bar's top-left; bottom = px above the bar's bottom edge"},
             notes=f"Left end cap, cut tight from the 128x128 texture (rect x{x0} y{y0}). Its left edge is {96 - x0} px left of the bar, its top {75 - y0} px above the bar top, its bottom on the bar's bottom edge. Drawn over the bar (OVERLAY). Fixed. {common}")
        rx0 = 992 + (128 - x1)
        save("vhud", f"{nm}-right", left.transpose(Image.FLIP_LEFT_RIGHT),
             src(tex, "FrameXML/MainMenuBar.xml MainMenuBarRightEndCap (128x128, BOTTOM x+544, TexCoords 1,0,0,1)", rect=(x0, y0, x1, y1), flip="h"),
             offset={"x": rx0, "fromRight": 1024 - rx0, "y": (y0 - 75), "bottom": 128 - y1,
                     "relativeTo": "x: the 1024x53 bar's top-left; fromRight: the cap's left edge this many px left of the bar's right end (use this for bars of other widths)"},
             notes=f"Right end cap, the mirrored left one. Its left edge at bar x {rx0} (overlapping the bar's last {1024 - rx0} px), right edge {rx0 + (x1 - x0) - 1024} px past the bar. Fixed. {common}")


# ------------------------------------------------------------------ slots, buttons, bars, unit frames

def cut_hud_misc():
    G = "vhud"
    AB = "FrameXML/ActionButtonTemplate.xml ActionButtonTemplate"
    whole(G, "quickslot2", "Buttons/UI-Quickslot2", AB + " NormalTexture (66x66, CENTER 0,-1 on a 36x36 button)",
          notes="The action button's normal frame. The game draws this 64x64 texture at 66x66 centred 1 px low on the 36x36 button; its visible ring is 39x39 at x12-51.")
    whole(G, "quickslot", "Buttons/UI-Quickslot", "used as the empty slot face (bags, rewards)", notes="Empty slot with a dark face; ring at x12-51.")
    whole(G, "quickslot-depress", "Buttons/UI-Quickslot-Depress", AB + " PushedTexture (36x36)", notes="Pressed state: drawn over the 36x36 button (the texture is the whole 64 squeezed to 36 in game).")
    whole(G, "quickslot-red", "Buttons/UI-QuickslotRed", AB + " $parentFlash (auto-attack flash)", notes="The red flash over a button (attack / not usable cue).")
    whole(G, "button-highlight-square", "Buttons/ButtonHilight-Square", AB + " HighlightTexture alphaMode ADD", blend="add", notes="Hover highlight, drawn additively over the 36x36 button.")
    whole(G, "button-highlight-square-quickslot", "Buttons/ButtonHilight-SquareQuickslot", "Buttons (bag/item hover)", blend="add")
    whole(G, "checkbutton-highlight", "Buttons/CheckButtonHilight", AB + " CheckedTexture alphaMode ADD", blend="add", notes="Checked (active spell) state: gold glow, additive, over the 36x36 button.")
    whole(G, "actionbutton-border", "Buttons/UI-ActionButton-Border", AB + " $parentBorder (62x62 CENTER, alphaMode ADD)", blend="add",
          notes="The border shown around an action button (62x62 centred on the 36x36 button), additive. White: the game tints it.")
    im = vertex_colour(load("Buttons/UI-ActionButton-Border"), 0, 1.0, 0, 1.0)
    save(G, "actionbutton-border-equipped", im, src("Buttons/UI-ActionButton-Border", "FrameXML/ActionButton.lua ActionButton_Update: border:SetVertexColor(0, 1.0, 0, 0.35) when IsEquippedAction", vertexColour=[0, 1.0, 0, 0.35]),
         blend="add", notes="Equipped-item border: the action border with the game's vertex colour (0,1,0) applied; the game also sets alpha 0.35, so draw it at opacity .35.")
    whole(G, "autocast-overlay", "Buttons/UI-AutoCastableOverlay", "FrameXML/PetActionBarFrame.xml $parentAutoCastable", notes="Auto-castable corner marks (pet bar). The 1.12 auto-cast swirl itself is a model (UI-AutoCastButton.mdx), not a texture.")
    whole(G, "empty-slot", "Buttons/UI-EmptySlot", "Buttons", notes="Empty item slot (bags).")
    # page arrows
    for d in ("Up", "Down"):
        for st in ("Up", "Down", "Highlight", "Disabled"):
            whole(G, f"page-{d.lower()}-{st.lower()}", f"MainMenuBar/UI-MainMenu-Scroll{d}Button-{st}",
                  f"FrameXML/ActionBarFrame.xml ActionBar{d}Button (32x32, CENTER at x522 y{-22 if d == 'Up' else -42})" + (" HighlightTexture alphaMode ADD" if st == "Highlight" else "") + (" (the XML uses Buttons/UI-ScrollBar-Scroll" + d + "Button-Disabled; this is the bar's own)" if st == "Disabled" else ""),
                  blend="add" if st == "Highlight" else None)
    # micro buttons
    micro = [("character", "UI-MicroButtonCharacter", ("Up", "Down")), ("character-nightelf", "UI-MicroButton-CharacterNightElf", ("Up", "Down", "Disabled")),
             ("spellbook", "UI-MicroButton-Spellbook", ("Up", "Down", "Disabled")), ("talents", "UI-MicroButton-Talents", ("Up", "Down", "Disabled")),
             ("quest", "UI-MicroButton-Quest", ("Up", "Down", "Disabled")), ("socials", "UI-MicroButton-Socials", ("Up", "Down", "Disabled")),
             ("world", "UI-MicroButton-World", ("Up", "Down", "Disabled")), ("mainmenu", "UI-MicroButton-MainMenu", ("Up", "Down", "Disabled")),
             ("help", "UI-MicroButton-Help", ("Up", "Down", "Disabled")), ("abilities", "UI-MicroButton-Abilities", ("Up", "Down", "Disabled")),
             ("bug", "UI-MicroButton-Bug", ("Up", "Down"))]
    for nm, tex, states in micro:
        for st in states:
            whole(G, f"micro-{nm}-{st.lower()}", f"Buttons/{tex}-{st}", "FrameXML/MainMenuBarMicroButtons.xml MainMenuBarMicroButton (29x58; HitRectInsets top 18)",
                  notes="32x64 texture; the game draws it on a 29x58 button (slightly squeezed), the top 18 px overhang above the bar. Character's portrait is drawn in at 18x25, y-28." if (nm == "character" and st == "Up") else "")
    whole(G, "micro-highlight", "Buttons/UI-MicroButton-Hilight", "FrameXML/MainMenuBarMicroButtons.xml HighlightTexture alphaMode ADD", blend="add")
    # bags
    whole(G, "backpack", "Buttons/Button-Backpack-Up", "FrameXML/MainMenuBarBagButtons.xml MainMenuBarBackpackButton icon (37x37)", notes="The backpack icon (shown at 37x37 inside the bag pocket).")
    whole(G, "bag-slot-empty", "PaperDoll/UI-PaperDoll-Slot-Bag", "FrameXML/MainMenuBarBagButtons.xml BagSlotButtonTemplate empty icon", notes="Empty bag slot icon.")
    tc_cut(G, "keyring", "Buttons/UI-Button-KeyRing", 0, 0.5625, 0, 0.609375, "FrameXML/MainMenuBarBagButtons.xml KeyRingButton NormalTexture (18x39)")
    tc_cut(G, "keyring-down", "Buttons/UI-Button-KeyRing-Down", 0, 0.5625, 0, 0.609375, "KeyRingButton PushedTexture")
    tc_cut(G, "keyring-highlight", "Buttons/UI-Button-KeyRing-Highlight", 0, 0.5625, 0, 0.609375, "KeyRingButton HighlightTexture", blend="auto")
    whole(G, "performance-bar", "MainMenuBar/UI-MainMenuBar-PerformanceBar", "FrameXML/MainMenuBar.xml MainMenuBarPerformanceBar (drawn 20x66, vertex colour 0,1,0 / 1,1,0 / 1,0,0)",
          notes="Latency bar, white: the game tints it green, yellow or red. Shows through the window in actionbar-perf.")
    whole(G, "xpbar-tick", "MainMenuBar/UI-ExhaustionTickNormal", "FrameXML/MainMenuBar.xml ExhaustionTick NormalTexture (32x32, CENTER on the XP bar at the rested point)",
          notes="The rested-XP marker that sits on the XP bar.")
    whole(G, "xpbar-tick-highlight", "MainMenuBar/UI-ExhaustionTickHighlight", "ExhaustionTick HighlightTexture alphaMode ADD (vertex coloured like the XP fill)", blend="add")
    # max level bar: 4 x 256x7 from UI-MainMenuBar-MaxLevel rows 0,8,16,24
    ml = load("MainMenuBar/UI-MainMenuBar-MaxLevel")
    out = Image.new("RGBA", (1024, 7))
    for i in range(4):
        out.paste(ml.crop((0, 8 * i, 256, 8 * i + 7)), (256 * i, 0))
    save(G, "maxlevel-bar", out, src("MainMenuBar/UI-MainMenuBar-MaxLevel", "FrameXML/MainMenuBar.xml MainMenuMaxLevelBar0-3 (256x7, TexCoords top 0/0.25/0.5/0.75, bottom 0.21875/0.46875/0.71875/0.96875)"),
         kind="surface", offset={"x": 0, "y": 4, "relativeTo": "the 1024x53 bar's top-left"},
         notes="Replaces the XP bar at max level: 1024x7 at y4-11 of the bar.")
    # status bar fills: the grey texture and the game's vertex colours
    sb = load("TargetingFrame/UI-StatusBar")
    save(G, "statusbar", sb, src("TargetingFrame/UI-StatusBar", "BarTexture of MainMenuExpBar, CastingBarFrame, PlayerFrameHealthBar/ManaBar, TargetFrame bars, party bars"),
         tiling={"x": "stretch-or-repeat", "y": "stretch"},
         notes="The one status bar fill of 1.12, grey; the game colours it with SetStatusBarColor. Every column is the same, so it may stretch or repeat horizontally; vertically it is an 8 px gradient (stretch to the bar height as the game does, or keep 8).")
    for nm, rgb, why in (("xpbar-fill", (0.58, 0.0, 0.55), "MainMenuExpBar BarColor 0.58,0,0.55 (normal XP)"),
                         ("xpbar-fill-rested", (0.0, 0.39, 0.88), "MainMenuBar.lua: SetStatusBarColor(0.0, 0.39, 0.88) when rested"),
                         ("statusbar-health", (0.0, 1.0, 0.0), "HealthBar at full health: 0,1,0 (it shifts to yellow/red as health drops)"),
                         ("statusbar-mana", (0.0, 0.0, 1.0), "UnitFrame.lua ManaBarColor[0] mana 0,0,1"),
                         ("statusbar-rage", (1.0, 0.0, 0.0), "ManaBarColor[1] rage 1,0,0"),
                         ("statusbar-energy", (1.0, 1.0, 0.0), "ManaBarColor[3] energy 1,1,0"),
                         ("castbar-fill", (1.0, 0.7, 0.0), "CastingBarFrame BarColor 1,0.7,0 (casting)"),
                         ("castbar-fill-success", (0.0, 1.0, 0.0), "CastingBarFrame.lua SetStatusBarColor(0,1,0) on SPELLCAST_STOP"),
                         ("castbar-fill-failed", (1.0, 0.0, 0.0), "CastingBarFrame.lua SetStatusBarColor(1,0,0) on failure/interrupt")):
        save(G, nm, vertex_colour(sb, *rgb), src("TargetingFrame/UI-StatusBar", why, vertexColour=list(rgb)),
             tiling={"x": "stretch-or-repeat", "y": "stretch"}, notes="UI-StatusBar with the game's vertex colour applied. Columns identical: stretch or repeat horizontally.")
    save(G, "xpbar-rested-colour", Image.new("RGBA", (1, 1), (0, 99, 224, 38)), src("MainMenuBar/UI-MainMenuBar-Dwarf", "MainMenuBar.xml ExhaustionLevelFillBar: a flat Color, vertex coloured 0,0.39,0.88,0.15 (rested) or 0.58,0,0.55,0.15"),
         tiling={"x": "stretch", "y": "stretch"}, notes="The rested-XP band is not a texture in 1.12: a flat colour rgba(0,99,224,.15) from the fill's end to the rested tick. 1x1 for completeness; use the colour in CSS.")
    whole(G, "barfill2", "TargetingFrame/BarFill2", "TargetingFrame (alternate bar fill)", tiling={"x": "stretch-or-repeat"})
    whole(G, "targetingframe-barfill", "TargetingFrame/UI-TargetingFrame-BarFill", "TargetingFrame", tiling={"x": "stretch"})
    # cast bar
    CB = "FrameXML/CastingBarFrame.xml CastingBarFrame (StatusBar 195x13)"
    whole(G, "castbar-border", "CastingBar/UI-CastingBar-Border", CB + " CastingBarBorder 256x64 anchored TOP 0,28",
          notes="The cast bar frame at its native 256x64. The game anchors it TOP 0,28 to the 195x13 bar (CastingBarFrame), so the fill's top-left sits at x30.5 y28 of this texture (opaque part x22-234, y16-48). Fixed: do not stretch.")
    whole(G, "castbar-spark", "CastingBar/UI-CastingBar-Spark", CB + " CastingBarSpark 32x32 alphaMode ADD, centred on the fill's leading edge", blend="add",
          notes="The spark at the head of the fill; additive (white on black). Visible part x8-23 y5-26.")
    # unit frames
    tc_cut(G, "player-frame", "TargetingFrame/UI-TargetingFrame", 1.0, 0.09375, 0, 0.78125, "FrameXML/PlayerFrame.xml PlayerFrameTexture (PlayerFrame 232x100)",
           notes="Player frame, the target frame mirrored as the game does. Portrait 64x64 at x42 y12; bars 119x12 at x106 y41 and y52; name box at x106 y22.")
    tc_cut(G, "target-frame", "TargetingFrame/UI-TargetingFrame", 0.09375, 1.0, 0, 0.78125, "FrameXML/TargetFrame.xml TargetFrameTexture (TargetFrame 232x100)",
           notes="Target frame. Portrait 64x64 at x126 y12 (TOPRIGHT -42,-12); bars 119x12 at x7 y41 and y52; level circle at the bottom right of the ring.")
    for nm, tex, why in (("target-frame-elite", "UI-TargetingFrame-Elite", "TargetFrame.lua: classification elite / worldboss (gold dragon)"),
                         ("target-frame-rare", "UI-TargetingFrame-Rare", "classification rare (silver dragon)")):
        tc_cut(G, nm, f"TargetingFrame/{tex}", 0.09375, 1.0, 0, 0.78125, f"FrameXML/TargetFrame.xml TargetFrameTexture swapped by {why}",
               notes="The target frame with its dragon, same 232x100 layout as target-frame.")
    for nm, tex in (("target-frame-raremob", "UI-TargetingFrame-RareMob"), ("target-frame-plusmob", "UI-TargetingFrame-PlusMob"), ("target-frame-nomana", "UI-TargetingFrame-NoMana")):
        tc_cut(G, nm, f"TargetingFrame/{tex}", 0.09375, 1.0, 0, 0.78125, "TargetFrame texture variant (same TexCoords as TargetFrameTexture)")
    # portrait ring: the ring part of UI-TargetingFrame, by rectangle
    t = load("TargetingFrame/UI-TargetingFrame")
    ring_box = (147, 8, 220, 92)
    sub = t.crop(ring_box)
    bb = alpha_bbox(sub)
    box = (ring_box[0] + bb[0], ring_box[1] + bb[1], ring_box[0] + bb[2], ring_box[1] + bb[3])
    rect_cut(G, "portrait-ring", "TargetingFrame/UI-TargetingFrame", box, "FrameXML/TargetFrame.xml TargetFrameTexture: the ring around TargetPortrait (64x64 at TOPRIGHT -42,-12)",
             notes=f"The round portrait ring with its small level circle, cut from the target frame at x{box[0]}-{box[2]} y{box[1]}-{box[3]}. The portrait (64x64) sits at x{150 - box[0]} y{12 - box[1]} of this sprite. Its left edge still carries the stubs of the bars. Mirror it for the player side.")
    whole(G, "skull", "TargetingFrame/UI-TargetingFrame-Skull", "FrameXML/TargetFrame.xml TargetHighLevelTexture (16x16)", notes="Level ?? skull (shown 16x16 in game).")
    whole(G, "party-frame", "TargetingFrame/UI-PartyFrame", "FrameXML/PartyFrameTemplates.xml PartyMemberFrameTemplate $parentTexture (128x64, TOPLEFT 0,-2)",
          notes="Party member frame: portrait 37x37 at x7 y6 of the 128x53 frame; bars 70x8 at x47 y12 and y21.")
    whole(G, "targetoftarget-frame", "TargetingFrame/UI-TargetofTargetFrame", "TargetingFrame (small frame)")
    whole(G, "small-target-frame", "TargetingFrame/UI-SmallTargetingFrame", "TargetingFrame (pet frame)")
    whole(G, "level-background", "TargetingFrame/UI-TargetingFrame-LevelBackground", "FrameXML/TargetFrame.xml TargetFrameNameBackground (119x19, vertex coloured by reaction)", tiling={"x": "stretch"})
    for nm, tex in (("pvp-alliance", "UI-PVP-Alliance"), ("pvp-horde", "UI-PVP-Horde"), ("pvp-ffa", "UI-PVP-FFA")):
        whole(G, nm, f"TargetingFrame/{tex}", "PlayerPVPIcon/TargetPVPIcon (64x64)")
    names = ["star", "circle", "diamond", "triangle", "moon", "square", "cross", "skull"]
    for i, n in enumerate(names):
        c, r = i % 4, i // 4
        tc_cut(G, f"raid-{n}", "TargetingFrame/UI-RaidTargetingIcons", c * 0.25, (c + 1) * 0.25, r * 0.25, (r + 1) * 0.25,
               "FrameXML/TargetFrame.xml TargetRaidTargetIcon (26x26); SetRaidTargetIconTexture: index-1 in a 4x4 grid of 0.25",
               notes=f"Raid target icon {i + 1} ({n}); the game shows it at 26x26.")
    # state icons (rest / combat)
    tc_cut(G, "state-rest", "CharacterFrame/UI-StateIcon", 0, 0.5, 0, 0.421875, "FrameXML/PlayerFrame.xml PlayerRestIcon (31x33)")
    tc_cut(G, "state-attack", "CharacterFrame/UI-StateIcon", 0.5, 1.0, 0, 0.5, "FrameXML/PlayerFrame.xml PlayerAttackIcon (32x32)")
    # minimap
    MM = "FrameXML/Minimap.xml"
    tc_cut(G, "minimap-border", "Minimap/UI-Minimap-Border", 0.25, 1.0, 0.125, 0.875, MM + " MinimapBorder (192x192, MinimapBackdrop TOPRIGHT 0,-20)",
           notes="The minimap ring with its N; the 140x140 round map sits inside the ring. Fixed.")
    tc_cut(G, "minimap-border-top", "Minimap/UI-Minimap-Border", 0.25, 1.0, 0.0, 0.125, MM + " MinimapBorderTop (192x32): the zone name plate")
    for io in ("In", "Out"):
        for st in ("Up", "Down", "Disabled"):
            whole(G, f"minimap-zoom{io.lower()}-{st.lower()}", f"Minimap/UI-Minimap-Zoom{io}Button-{st}", MM + f" MinimapZoom{io} (32x32)")
    whole(G, "minimap-zoom-highlight", "Minimap/UI-Minimap-ZoomButton-Highlight", MM + " MinimapZoomIn/Out HighlightTexture alphaMode ADD", blend="add")
    whole(G, "minimap-tracking-border", "Minimap/MiniMap-TrackingBorder", MM + " MiniMapTrackingBorder (64x64; mail/meeting stone/battlefield use it at 52x52)")
    whole(G, "minimap-arrow", "Minimap/MinimapArrow", MM + " player arrow")
    whole(G, "tod-indicator", "Minimap/UI-TOD-Indicator", "FrameXML/GameTime.xml GameTimeTexture (day/night button by the minimap)",
          notes="Day-night indicator: sun (left half) and moon (right half); GameTime.lua sets TexCoords for the hour.")
    tc_cut(G, "tod-day", "Minimap/UI-TOD-Indicator", 0, 0.5, 0, 1, "GameTime.lua: day half of UI-TOD-Indicator")
    tc_cut(G, "tod-night", "Minimap/UI-TOD-Indicator", 0.5, 1, 0, 1, "GameTime.lua: night half of UI-TOD-Indicator")
    whole(G, "time-indicator-sky", "Minimap/HumanUITile-TimeIndicator", "Minimap: the day/night sky band", kind="surface")
    # buffs
    tc_cut(G, "debuff-border", "Buttons/UI-Debuff-Overlays", 0.296875, 0.5703125, 0, 0.515625, "FrameXML/BuffFrame.xml BuffButtonHarmful $parentBorder (33x32 on a 30x30 buff); TargetDebuffButtonTemplate 19x19",
           notes="Debuff border, white: the game tints it by debuff type (DebuffTypeColor: magic blue, curse purple, disease brown, poison green, none red).")
    tc_cut(G, "debuff-status-ring", "Buttons/UI-Debuff-Overlays", 0, 0.2734375, 0, 0.5625, "FrameXML/PartyFrameTemplates.xml $parentStatus (36x36)")
    whole(G, "debuff-border-square", "Buttons/UI-Debuff-Border", "Buttons", notes="Square debuff border variant.")
    whole(G, "tempenchant-border", "Buttons/UI-TempEnchant-Border", "FrameXML/BuffFrame.xml BuffButtonTempEnchant $parentBorder (32x32)")
    # loading bar
    for nm, tex, k in (("loading-bar-border", "Loading-BarBorder", "surface"), ("loading-bar-fill", "Loading-BarFill", "sprite"),
                       ("loading-bar-background", "Loading-BarBackground", "sprite"), ("loading-bar-glass", "Loading-BarGlass", "surface")):
        whole(G, nm, f"Glues/LoadingBar/{tex}", "Glues/LoadingBar (drawn by the client's loading screen, no XML)", kind=k,
              tiling={"x": "stretch-or-repeat"} if nm in ("loading-bar-fill", "loading-bar-background") else None)
    whole(G, "loading-bar-glow", "Glues/LoadingBar/Loading-BarGlow", "Glues/LoadingBar", blend="auto", kind="surface")
    # coins
    for i, nm in enumerate(("gold", "silver", "copper")):
        tc_cut(G, f"coin-{nm}", "MoneyFrame/UI-MoneyIcons", i * 0.25, (i + 1) * 0.25, 0, 1, "FrameXML/MoneyFrame.xml SmallMoneyFrameTemplate $parentGoldButton/SilverButton/CopperButton TexCoords",
               notes="13x13 in game.")


# ------------------------------------------------------------------ quest

def cut_quest():
    G = "vquest"
    GI = [("quest-active", "ActiveQuestIcon", "a quest in progress / ready to turn in: the gold ? (1.12 has no separate grey ?)"),
          ("quest-available", "AvailableQuestIcon", "an available quest: the gold !"),
          ("gossip-banker", "BankerGossipIcon", ""), ("gossip-battlemaster", "BattleMasterGossipIcon", ""), ("gossip-binder", "BinderGossipIcon", "innkeeper / hearth"),
          ("gossip-chat", "GossipGossipIcon", "plain chat bubble"), ("gossip-healer", "HealerGossipIcon", ""), ("gossip-petition", "PetitionGossipIcon", ""),
          ("gossip-tabard", "TabardGossipIcon", ""), ("gossip-taxi", "TaxiGossipIcon", ""), ("gossip-trainer", "TrainerGossipIcon", ""),
          ("gossip-unlearn", "UnlearnGossipIcon", ""), ("gossip-vendor", "VendorGossipIcon", "")]
    for nm, tex, why in GI:
        whole(G, nm, f"GossipFrame/{tex}", "FrameXML/GossipFrame.xml GossipTitleButtonTemplate $parentGossipIcon (16x16)", notes=f"16x16. {why}".strip())
    whole(G, "dialog-alert", "DialogFrame/DialogAlertIcon", "FrameXML/StaticPopup.xml $parentAlertIcon (64x64)", notes="The yellow warning triangle with ! of the static popups.")
    tc_cut(G, "tutorial-alert", "TUTORIALFRAME/TutorialFrameAlert", 0, 0.53125, 0, 0.6875, "FrameXML/TutorialFrame.xml TutorialFrameAlertButtonTemplate NormalTexture (34x42)",
           notes="The big gold ! plaque of the tutorial alert button, 34x42.")
    tc_cut(G, "tutorial-alert-highlight", "TUTORIALFRAME/TutorialFrameAlert", 0.578125, 0.9375, 0, 0.6875, "TutorialFrameAlertButtonTemplate HighlightTexture alphaMode ADD (23x42, x-1)", blend="add",
           notes="Blue ! glow drawn over the plaque on hover.")
    whole(G, "tutorial-question", "TutorialFrame/TutorialFrame-QuestionMark", "TutorialFrame (64x64)", notes="Speech bubble with ? on a soft halo, 64x64: the largest ? in 1.12's interface.")
    whole(G, "help-ticket", "HelpFrame/OpenTicketIcon", "FrameXML/HelpFrame.xml (32x32)")
    whole(G, "ping-exclamation", "Minimap/Ping/ping6", "Minimap/Ping (minimap ping model texture)", blend="add", notes="A soft glowing yellow ! on black, 64x64, additive: the largest ! in the files.")
    whole(G, "question-icon", "Icons/INV_Misc_QuestionMark", "Icons (the unknown-icon placeholder)", notes="The red ? icon (64x64), also in vicons.")
    # object icons 4x4 grid of 32
    oi = load("Minimap/ObjectIcons")
    names = {0: "yellow", 1: "red", 2: "green", 3: "yellow-2", 4: "blue"}
    for i in range(16):
        c, r = i % 4, i // 4
        box = (c * 32, r * 32, c * 32 + 32, r * 32 + 32)
        if alpha_bbox(oi.crop(box)) is None:
            continue
        rect_cut(G, f"object-{names.get(i, str(i))}", "Minimap/ObjectIcons", box, "Minimap ObjectIcons (4x4 grid of 32x32 blips)", notes="Minimap/map blip.")
    # POI icons: 16 px cells, 8 columns (WorldMapFrame.lua WorldMap_GetPOITextureCoords)
    poi = load("Minimap/POIIcons")
    for i in range(64):
        c, r = i % 8, i // 8
        box = (c * 16, r * 16, c * 16 + 16, r * 16 + 16)
        if alpha_bbox(poi.crop(box)) is None:
            continue
        rect_cut(G, f"poi-{i:02d}", "Minimap/POIIcons", box, f"FrameXML/WorldMapFrame.lua WorldMap_GetPOITextureCoords({i}): 16x16 cell, 8 columns",
                 notes="World map point of interest (towns, graveyards, battleground nodes).")
    whole(G, "quest-bullet", "QuestFrame/UI-Quest-BulletPoint", "FrameXML/GossipFrame.xml + HelpFrame.xml bullet (16x16)")
    whole(G, "quest-item-name-frame", "QuestFrame/UI-QuestItemNameFrame", "FrameXML/QuestFrameTemplates.xml QuestItemTemplate $parentNameFrame (128x64, LEFT of icon -10)",
          notes="The name plate to the right of a reward icon.")
    whole(G, "quest-item-highlight", "QuestFrame/UI-QuestItemHighlight", "FrameXML/QuestFrame.xml (256x64, alphaMode ADD)", blend="add",
          notes="Selected-reward highlight: icon square and name box together, additive.")
    qh = load("QuestFrame/UI-QuestItemHighlight")
    lum = qh.convert("L").load() if is_additive(qh) else qh.getchannel("A").load()
    cols = [x for x in range(qh.width) if any(lum[x, y] > 8 for y in range(qh.height))]
    runs, start = [], None
    for x in range(qh.width + 1):
        on = x in cols
        if on and start is None:
            start = x
        if not on and start is not None:
            runs.append((start, x)); start = None
    for (a, b), nm in zip(runs[:2], ("quest-item-highlight-icon", "quest-item-highlight-name")):
        sub = qh.crop((a, 0, b, qh.height))
        bb = alpha_bbox(sub) if not is_additive(qh) else lum_bbox(sub, 8)
        box = (a + bb[0], bb[1], a + bb[2], bb[3])
        rect_cut(G, nm, "QuestFrame/UI-QuestItemHighlight", box, "FrameXML/QuestFrame.xml (alphaMode ADD), one part", blend="add")
    whole(G, "questlog-book-icon", "QuestFrame/UI-QuestLog-BookIcon", "FrameXML/QuestLogFrame.xml portrait (64x64 at TOPLEFT 4,-4)", notes="The quest log's round portrait: the quest book.")
    whole(G, "horizontal-break", "QuestFrame/UI-HorizontalBreak", "FrameXML/QuestFrame.xml QuestGreetingFrameHorizontalBreak (256x32)", notes="Ornamental divider for parchment.")
    whole(G, "quest-title-highlight", "QuestFrame/UI-QuestTitleHighlight", "FrameXML/GossipFrame.xml + QuestFrame title buttons HighlightTexture alphaMode ADD", blend="add",
          tiling={"x": "stretch"}, notes="Hover band on a quest/gossip line, gold. The game stretches it to the row.")
    whole(G, "questlog-title-highlight", "QuestFrame/UI-QuestLogTitleHighlight", "FrameXML/QuestLogFrame.xml QuestLogSkillHighlight alphaMode ADD (vertex coloured by difficulty)", blend="add",
          tiling={"x": "stretch"}, notes="Selected quest band, white: the game tints it with the quest's difficulty colour. Stretches to the row.")
    QL = "FrameXML/QuestLogFrame.xml QuestLogExpandTab (Left 8x32, Middle 38x32, Right 8x32)"
    whole(G, "questlog-sorttab-left", "QuestFrame/UI-QuestLogSortTab-Left", QL)
    whole(G, "questlog-sorttab-middle", "QuestFrame/UI-QuestLogSortTab-Middle", QL, tiling={"x": "stretch"}, notes="64x32 texture drawn at 38x32: stretches.")
    whole(G, "questlog-sorttab-right", "QuestFrame/UI-QuestLogSortTab-Right", QL)
    l, m, r = load("QuestFrame/UI-QuestLogSortTab-Left"), load("QuestFrame/UI-QuestLogSortTab-Middle"), load("QuestFrame/UI-QuestLogSortTab-Right")
    tab = Image.new("RGBA", (8 + 64 + 8, 32)); tab.paste(l, (0, 0)); tab.paste(m, (8, 0)); tab.paste(r, (72, 0))
    save(G, "questlog-sorttab", tab, src("QuestFrame/UI-QuestLogSortTab-Middle", QL + "; left+middle+right composed"), kind="threeslice",
         slice={"left": 8, "right": 8, "repeat": "stretch"}, notes="The expand/collapse-all tab as one three-slice; the middle stretches (the game draws it 38 wide from 64).")
    # slots
    whole(G, "reward-slot", "Buttons/UI-Quickslot", "QuestFrameTemplates.xml QuestItemTemplate icon slot (the game uses the item button art)", notes="Item/reward slot frame.")
    whole(G, "item-slot-empty", "Buttons/UI-EmptySlot", "Buttons", notes="Empty item slot (with the carved gryphon).")
    whole(G, "item-slot-empty-white", "Buttons/UI-EmptySlot-White", "Buttons")
    whole(G, "item-slot-empty-disabled", "Buttons/UI-EmptySlot-Disabled", "Buttons")
    whole(G, "item-slot-background", "Buttons/UI-Slot-Background", "Buttons")
    whole(G, "item-slot-backpack-empty", "PaperDoll/UI-Backpack-EmptySlot", "PaperDoll")
    whole(G, "item-unusable-overlay", "Buttons/UI-QuickslotRed", "used red: the game tints unusable items red with SetVertexColor(1,0.1,0.1); this is the red quickslot", notes="1.12 has no item quality borders: quality shows only as name colour. This red slot is the 'cannot use' cue.")
    whole(G, "passive-overlay", "Buttons/UI-PassiveOverlay", "FrameXML/SpellBookFrame.xml passive spell overlay")
    whole(G, "passive-highlight", "Buttons/UI-PassiveHighlight", "SpellBookFrame passive highlight", blend="auto")
    whole(G, "spell-background", "Spellbook/UI-Spellbook-SpellBackground", "FrameXML/SpellBookFrame.xml SpellButtonTemplate $parentBackground (64x64, TOPLEFT -3,3)",
          notes="The spellbook's leather square behind each spell icon.")
    # DynamicElements: red X, target ring, red dot (64x64 grid)
    de = load("Glues/LoadingScreens/DynamicElements")
    for (c, r), nm in (((0, 0), "marker-red-x"), ((1, 0), "marker-target"), ((0, 1), "marker-red-dot")):
        rect_cut(G, nm, "Glues/LoadingScreens/DynamicElements", (c * 64, r * 64, c * 64 + 64, r * 64 + 64), "Glues/LoadingScreens/DynamicElements (64x64 cells)",
                 notes="Battleground map marker.")


# ------------------------------------------------------------------ effects

def cut_fx():
    G = "vfx"
    whole(G, "low-health", "FullScreenTextures/LowHealth", "FrameXML/LowHealthFrame (full-screen, alphaMode ADD, pulsed)", blend="add", kind="surface",
          tiling={"x": "stretch", "y": "stretch"}, notes="Red vignette for low health, 256x256: the game stretches it over the whole screen and pulses its alpha. Additive.")
    whole(G, "out-of-control", "FullScreenTextures/OutOfControl", "FrameXML/OutOfControlFrame (full-screen, ADD)", blend="add", kind="surface",
          tiling={"x": "stretch", "y": "stretch"}, notes="Full-screen vignette when stunned/feared. Additive; stretch over the window.")
    CD = "FrameXML/Cooldown.xml CooldownFrameTemplate: the 1.12 cooldown is a model (UI-Cooldown-Indicator.mdx) using these textures"
    for nm, tex in (("star4", "star4"), ("starburst", "starburst"), ("cooldown-ping", "ping4")):
        whole(G, nm, f"Cooldown/{tex}", CD, blend="add", notes="Additive white burst on black, 128x128.")
    for nm, tex in (("cooldown", "cooldown"), ("cooldown2", "cooldown2")):
        whole(G, nm, f"Cooldown/{tex}", CD, kind="strip", frames={"count": 1, "columns": 1, "rows": 1, "w": 32, "h": 32},
              notes="Dark translucent cooldown mask, 32x32, ONE frame (1.12 animates the sweep in the model, there is no frame strip).")
    whole(G, "checkbutton-glow", "Buttons/CheckButtonGlow", "Buttons (checked/active glow, gold ring with alpha)", notes="Soft gold square glow with real alpha: a good 'needs attention' glow around a 36 px slot.")
    whole(G, "iconborder-glowring", "Buttons/IconBorder-GlowRing", "Buttons", blend="add", notes="Thin white ring, additive.")
    whole(G, "glowstar", "Buttons/GlowStar", "Buttons", notes="A tiny sparkle, 16x16.")
    whole(G, "panel-button-highlight", "Buttons/UI-Panel-Button-Highlight", "FrameXML/UIPanelTemplates.xml UIPanelButtonTemplate HighlightTexture alphaMode ADD (TexCoords 0,0.625,0,0.6875)", blend="add",
          notes="Red panel button hover glow. 1.12 has no UI-Panel-Button-Glow; this and the glue glows below are its glows.")
    whole(G, "panel-button-highlight2", "Buttons/UI-Panel-Button-Highlight2", "Buttons", blend="auto")
    whole(G, "castbar-flash", "CastingBar/UI-CastingBar-Flash", "FrameXML/CastingBarFrame.xml CastingBarFlash (256x64, TOP 0,28, alphaMode ADD)", blend="add", kind="surface",
          notes="The flash that fills the cast bar frame when a cast completes; same placement as vhud/castbar-border. Has real alpha and is drawn additively.")
    tc_cut(G, "player-status-glow", "CharacterFrame/UI-Player-Status", 0, 0.74609375, 0, 0.53125, "FrameXML/PlayerFrame.xml PlayerStatusTexture (190x66 at TOPLEFT 35,-8, alphaMode ADD; yellow when resting, red in combat)", blend="add",
           notes="The glow around the player frame; white, the game tints it (1,0.88,0.25 resting; 1,0,0 combat).")
    whole(G, "attack-status", "TargetingFrame/UI-Player-AttackStatus", "FrameXML/PetFrame.xml PetAttackModeTexture (ADD; TexCoords 0.703125-1 for the pet)", blend="add", notes="Red combat glow pieces: ring, bar, small ring.")
    tc_cut(G, "rest-glow", "CharacterFrame/UI-StateIcon", 0, 0.5, 0.5, 1.0, "FrameXML/PlayerFrame.xml PlayerRestGlow (32x32, alphaMode ADD)", blend="add")
    tc_cut(G, "attack-glow", "CharacterFrame/UI-StateIcon", 0.5, 1.0, 0.5, 1.0, "FrameXML/PlayerFrame.xml PlayerAttackGlow (32x32, alphaMode ADD)", blend="add")
    whole(G, "spell-shadow-acceptable", "SpellShadow/Spell-Shadow-Acceptable", "ground-target circle (SpellShadow)", kind="surface", notes="Green ground-targeting rune circle, 256x256, real alpha.")
    whole(G, "spell-shadow-unacceptable", "SpellShadow/Spell-Shadow-Unacceptable", "SpellShadow", notes="The red 'not here' sign.")
    for nm, tex in (("minimap-ping", "ping4"), ("minimap-ping-dot", "ping2"), ("minimap-ping-arrows", "ping5")):
        whole(G, nm, f"Minimap/Ping/{tex}", "FrameXML/Minimap.xml MiniMapPing (MinimapPing.mdx textures)", blend="add")
    whole(G, "minimap-arrow-glow", "Minimap/Rotating-MinimapArrow-Glow", "Minimap", blend="auto")
    whole(G, "selection-circle", "SelectionCircle/Selection_SelectionA", "SelectionCircle (target circle under units)", kind="surface", notes="Green selection arc and bar pieces, real alpha.")
    whole(G, "exhaustion-tick-glow", "MainMenuBar/UI-ExhaustionTickHighlight", "MainMenuBar.xml ExhaustionTick HighlightTexture ADD", blend="add")
    for nm, tex in (("glue-panel-button-glow", "Glue-Panel-Button-Glow"), ("glue-panel-button-highlight", "Glue-Panel-Button-Highlight"),
                    ("glues-bigbutton-glow", "Glues-BigButton-Glow"), ("glues-bigbutton-highlight", "Glues-BigButton-Highlight"), ("glues-bigbutton-rays", "Glues-BigButton-Rays")):
        whole(G, nm, f"Glues/Common/{tex}", "GlueXML/GlueTemplates.xml (login screen buttons)", blend="auto")
    whole(G, "glues-checkbox-highlight", "Glues/Login/Glues-CheckBox-Highlight", "GlueXML/AccountLogin.xml", blend="auto")
    for nm, tex, k in (("clouds-human", "UI_Human/MM_clouds_03", "surface"), ("clouds-mainmenu", "UI_MainMenu/MM_clouds_01", "surface"),
                       ("clouds-scourge", "UI_Scourge/MM_clouds_02", "surface"), ("clouds-orc", "UI_Orc/mm_orc_clouds_01", "surface"),
                       ("clouds-tauren", "UI_Tauren/clouds", "surface"), ("clouds-nightelf", "UI_NightElf/aa_NE_clouds", "surface"),
                       ("glow-generic", "UI_NightElf/GenericGlow2_32", "sprite"), ("glow-moonwell", "UI_NightElf/aa_moonwell_glow", "surface"),
                       ("energy", "UI_MainMenu/Energy1", "sprite"), ("flame-lick", "UI_MainMenu/FlameLick", "surface"),
                       ("gradient-circle", "UI_Human/gradient5Circle", "sprite"), ("snow", "UI_Dwarf/snow", "surface")):
        whole(G, nm, f"Glues/Models/{tex}", "Glues/Models (login screen scene textures)", blend="auto", kind=k,
              notes="Login-screen scene texture: " + ("soft clouds with alpha; repeats horizontally." if nm.startswith("clouds") else "light/smoke element."))


# ------------------------------------------------------------------ icons

ICONS = [
    ("attach-note", "INV_Misc_Note_01", "attach"), ("scroll", "INV_Scroll_03", "attach / document"), ("scroll-open", "INV_Scroll_08", "new thread / plan"),
    ("note-blank", "INV_Misc_Note_04", "new thread"), ("send-letter", "INV_Letter_15", "send"), ("mail", "INV_Letter_04", "send / inbox"),
    ("quill", "INV_Feather_07", "write / send"), ("quill-brown", "INV_Feather_05", "edit"), ("horn", "INV_Misc_Horn_01", "voice"),
    ("battle-shout", "Ability_Warrior_BattleShout", "voice / warrior"), ("kick", "Ability_Kick", "stop / interrupt"),
    ("counterspell", "Spell_Frost_IceShock", "interrupt (Counterspell's 1.12 icon)"), ("stop-x", "Spell_Shadow_SacrificialShield", "stop (red crossed sigil)"),
    ("silence", "Spell_Holy_Silence", "mute / stop"), ("tome", "INV_Misc_Book_07", "model picker"), ("tome-blue", "INV_Misc_Book_11", "model picker"),
    ("book", "INV_Misc_Book_09", "docs"), ("spellbook", "INV_Misc_Book_04", "skills"), ("gear", "INV_Misc_Gear_01", "settings"),
    ("gears", "Trade_Engineering", "settings / build"), ("anvil", "Trade_BlackSmithing", "build / tools"), ("branch", "INV_Misc_Branch_01", "source control"),
    ("chain", "Spell_Frost_ChainsOfIce", "link"), ("rune-tablet", "INV_Misc_Rune_06", "terminal"), ("lantern", "INV_Misc_Lantern_01", "terminal / light"),
    ("bag", "INV_Misc_Bag_08", "folder"), ("chest", "INV_Box_01", "folder / project"), ("lockbox", "INV_Box_02", "lock (1.12 has no padlock icon)"),
    ("crate", "INV_Crate_01", "package"), ("spyglass", "INV_Misc_Spyglass_02", "search"), ("hearthstone", "INV_Misc_Rune_01", "home"),
    ("key-gold", "INV_Misc_Key_04", "key / auth"), ("key-silver", "INV_Misc_Key_03", "key"), ("map", "INV_Misc_Map_01", "map / plan"),
    ("pocketwatch", "INV_Misc_PocketWatch_01", "clock / compass (1.12 has neither hourglass nor compass)"), ("pocketwatch-silver", "INV_Misc_PocketWatch_02", "time"),
    ("portal", "Spell_Arcane_PortalStormWind", "open / switch"), ("teleport", "Spell_Arcane_TeleportMoonglade", "jump"), ("blink", "Spell_Arcane_Blink", "jump / mage"),
    ("eye", "INV_Misc_Eye_01", "preview / view"), ("eye-arcane", "Spell_Holy_MagicalSentry", "watch"), ("plus", "Spell_ChargePositive", "add / approve"),
    ("minus", "Spell_ChargeNegative", "remove / reject"), ("skull", "INV_Misc_Bone_HumanSkull_01", "error / failed"), ("question", "INV_Misc_QuestionMark", "unknown / help"),
    ("orb", "INV_Misc_Orb_01", "model / AI"), ("gem-poor", "INV_Stone_15", "quality poor (grey)"), ("gem-common", "INV_Misc_Gem_Diamond_02", "quality common (white)"),
    ("gem-uncommon", "INV_Misc_Gem_Emerald_02", "quality uncommon (green)"), ("gem-rare", "INV_Misc_Gem_Sapphire_02", "quality rare (blue)"),
    ("gem-epic", "INV_Misc_Gem_Amethyst_02", "quality epic (purple)"), ("gem-legendary", "INV_Misc_Gem_Opal_02", "quality legendary (orange)"),
    ("firebolt", "Spell_Fire_FireBolt02", "on the person's bar, slot 1"), ("fireball", "Spell_Fire_Fireball02", "on the bar, slot 2"),
    ("frostbolt", "Spell_Frost_FrostBolt02", "on the bar, slot 3"), ("frost-nova", "Spell_Frost_FrostNova", "on the bar, slot 4"),
    ("lightning-bolt", "Spell_Nature_LightningBolt", "on the bar, slot 5"), ("lightning-shield", "Spell_Nature_LightningShield", "on the bar, slot 6"),
    ("holy-bolt", "Spell_Holy_HolyBolt", "on the bar, slot 7"), ("flash-heal", "Spell_Holy_FlashHeal", "on the bar, slot 8"),
    ("power-word-shield", "Spell_Holy_PowerWordShield", "on the bar, slot 9"), ("shadow-bolt", "Spell_Shadow_ShadowBolt", "on the bar, slot 10"),
    ("death-coil", "Spell_Shadow_DeathCoil", "on the bar, slot 11"), ("arcane-missiles", "Spell_Nature_StarFall", "mage: Arcane Missiles' 1.12 icon"),
    ("polymorph", "Spell_Nature_Polymorph", "mage"), ("arcane-intellect", "Spell_Holy_ArcaneIntellect", "mage"), ("frost-armor", "Spell_Frost_FrostArmor02", "mage"),
    ("fortitude", "Spell_Holy_WordFortitude", "priest"), ("renew", "Spell_Holy_Renew", "priest"), ("charge", "Ability_Warrior_Charge", "warrior"),
    ("sunder-armor", "Ability_Warrior_Sunder", "warrior"), ("defensive-stance", "Ability_Warrior_DefensiveStance", "warrior"),
]


def cut_icons():
    for nm, tex, role in ICONS:
        im = load(f"Icons/{tex}")
        assert im.size == (64, 64), (tex, im.size)
        save("vicons", nm, im, src(f"Icons/{tex}", "FrameXML/ActionButtonTemplate.xml $parentIcon (36x36 inside the slot)"),
             notes=f"{tex}: {role}. 64x64 with the game's own bevel; the game draws it at 36x36 in an action slot (a 1.78x reduction), so at 1:1 it shows at 64.")


# ------------------------------------------------------------------ backdrop candidates

BACKDROPS = [("LoadScreenEnviroment", "forest"), ("LoadScreenMoltenCore", "lava"), ("LoadScreenDeadmines", "cave harbour"), ("LoadScreenWailingCaverns", "jungle cave")]


def backdrops():
    WALL.mkdir(parents=True, exist_ok=True)
    for old in WALL.glob("*.png"):
        old.unlink()
    rows = []
    for tex, what in BACKDROPS:
        im = load(f"Glues/LoadingScreens/{tex}")
        box = (0, 124, 512, 408)  # the scene band below the logo and above the bottom border
        im.crop(box).save(WALL / f"{tex.lower().replace('loadscreen', 'loadscreen-')}-scene.png", optimize=True)
        rows.append((tex, what, box))
    return rows


# ------------------------------------------------------------------ contact sheets

def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


GREY, DARK = (128, 128, 128, 255), (18, 18, 22, 255)


def on(bg, im, add=False):
    c = Image.new("RGBA", im.size, bg)
    if add:  # the game's ADD: background + source x source alpha
        from PIL import ImageChops
        r = ImageChops.multiply(im.convert("RGB"), Image.merge("RGB", [im.getchannel("A")] * 3))
        return ImageChops.add(Image.new("RGB", im.size, bg[:3]), r).convert("RGBA")
    c.alpha_composite(im)
    return c


def x2(im):
    return im.resize((im.width * 2, im.height * 2), Image.BILINEAR)


def render_cell(e, f):
    im = Image.open(ROOT / e["file"]).convert("RGBA")
    add = e.get("blend") == "add"
    tiles = [on(GREY, im, add), on(DARK, im, add)]
    big = x2(im)
    MAXW = 2360
    crop_note = ""
    if big.width > MAXW - 20:
        big = big.crop((0, 0, MAXW - 20, big.height))
        crop_note = " (2x: left part)"
    t2 = [on(GREY, big, add), on(DARK, big, add)]
    label = f"{e['group']}/{e['name']}  {e['w']}x{e['h']}" + ("  [add: shown added]" if add else "") + (f"  {e['kind']}" if e["kind"] not in ("sprite",) else "") + crop_note
    P = 6
    horiz = 2 * im.width + 2 * big.width + 3 * P
    if horiz <= MAXW and im.height <= 300:
        w = horiz; h = max(im.height, big.height)
        cell = Image.new("RGBA", (max(w, int(f.getlength(label)) + 4), h + 18), (32, 32, 36, 255))
        x = 0
        for t in tiles + t2:
            cell.paste(t, (x, 0)); x += t.width + P
    else:
        w = max(2 * im.width + P, 2 * big.width + P if 2 * big.width + P <= MAXW else big.width)
        stack2 = 2 * big.width + P <= MAXW
        h = im.height + P + (big.height if stack2 else 2 * big.height + P)
        cell = Image.new("RGBA", (max(w, int(f.getlength(label)) + 4), h + 18), (32, 32, 36, 255))
        if 2 * im.width + P <= MAXW:
            cell.paste(tiles[0], (0, 0)); cell.paste(tiles[1], (im.width + P, 0))
        else:
            cell.paste(tiles[0], (0, 0))
        y = im.height + P
        if stack2:
            cell.paste(t2[0], (0, y)); cell.paste(t2[1], (big.width + P, y))
        else:
            cell.paste(t2[0], (0, y)); cell.paste(t2[1], (0, y + big.height + P))
    d = ImageDraw.Draw(cell)
    d.text((0, cell.height - 16), label, font=f, fill=(235, 235, 235, 255))
    return cell


def contact_sheets(extra_pages):
    SHEETS.mkdir(parents=True, exist_ok=True)
    for old in SHEETS.glob("vanilla-hud-*.png"):
        old.unlink()
    f, ft = font(12), font(20)
    MAXW, MAXH, PAD = 2380, 2300, 12
    cells = []
    for g in GROUPS:
        for e in OUT[g]:
            cells.append(render_cell(dict(e, group=g), f))
    pages, page, x, y, rowh = [], [], PAD, 44, 0
    for c in cells:
        if x + c.width > MAXW:
            x, y, rowh = PAD, y + rowh + PAD, 0
        if y + c.height > MAXH and page:
            pages.append(page); page, x, y, rowh = [], PAD, 44, 0
        page.append((x, y, c))
        x += c.width + PAD
        rowh = max(rowh, c.height)
    pages.append(page)
    total = len(pages) + len(extra_pages)
    paths = []
    n = 0
    for img in extra_pages:
        n += 1
        p = SHEETS / f"vanilla-hud-{n}.png"
        img.convert("RGB").save(p, optimize=True)
        paths.append(p)
    for page in pages:
        n += 1
        H = max(y + c.height for x, y, c in page) + PAD
        W = min(2400, max(x + c.width for x, y, c in page) + PAD)
        sheet = Image.new("RGBA", (W, H), (24, 24, 28, 255))
        d = ImageDraw.Draw(sheet)
        d.text((PAD, 10), f"Classic 1.12 HUD / quest / fx / icons, sheet {n}/{total}. Each sprite: 1x on grey, 1x on dark, 2x (bilinear) on grey, 2x on dark. Additive sprites are drawn added.",
               font=ft, fill=(230, 200, 90, 255))
        for x, y, c in page:
            sheet.paste(c, (x, y))
        p = SHEETS / f"vanilla-hud-{n}.png"
        sheet.convert("RGB").save(p, optimize=True)
        paths.append(p)
    return paths


def sprite(group, name):
    e = next(e for e in OUT[group] if e["name"] == name)
    return Image.open(ROOT / e["file"]).convert("RGBA"), e


def compose_bar(nslots, recess_w, race_suffix="", with_xp=True):
    """Build a bar from the parts the way a CSS author would: left end, N slot tiles, page,
    recess (left cap + repeated middle + right cap), perf, bags; XP frame tile above; gryphons."""
    le, _ = sprite("vhud", "actionbar-left-end")
    sl, _ = sprite("vhud", f"actionbar-slot{race_suffix}")
    pg, _ = sprite("vhud", "actionbar-page")
    rc, re_ = sprite("vhud", "actionbar-recess")
    pf, _ = sprite("vhud", "actionbar-perf")
    bg, _ = sprite("vhud", "actionbar-bags")
    xt, xe = sprite("vhud", "xpbar-frame-tile")
    gl, ge = sprite("vhud", "gryphon-left")
    gr, gre = sprite("vhud", "gryphon-right")
    fill, _ = sprite("vhud", "xpbar-fill")
    L, R = re_["slice"]["left"], re_["slice"]["right"]
    W = le.width + nslots * sl.width + pg.width + recess_w + pf.width + bg.width
    bar = Image.new("RGBA", (W, 53))
    # XP: game black 50% + 60% purple fill + frame tile (left 6, cells repeat, right 6)
    if with_xp:
        bar.alpha_composite(Image.new("RGBA", (W, 13), (0, 0, 0, 128)), (0, 0))
        fw = int(W * 0.6)
        bar.alpha_composite(fill.resize((fw, 13), Image.NEAREST), (0, 0))
        xl, xm, xr = xt.crop((0, 0, 6, 10)), xt.crop((6, 0, 57, 10)), xt.crop((57, 0, 63, 10))
        bar.alpha_composite(xl, (0, 0))
        x = 6
        while x < W - 6:
            seg = xm.crop((0, 0, min(51, W - 6 - x), 10)); bar.alpha_composite(seg, (x, 0)); x += 51
        bar.alpha_composite(xr, (W - 6, 0))
    x = 0
    for part in [le] + [sl] * nslots + [pg]:
        bar.alpha_composite(part, (x, 10)); x += part.width
    rl, rm, rr = rc.crop((0, 0, L, 43)), rc.crop((L, 0, rc.width - R, 43)), rc.crop((rc.width - R, 0, rc.width, 43))
    bar.alpha_composite(rl, (x, 10))
    mx = x + L
    while mx < x + recess_w - R:
        seg = rm.crop((0, 0, min(rm.width, x + recess_w - R - mx), 43)); bar.alpha_composite(seg, (mx, 10)); mx += rm.width
    bar.alpha_composite(rr, (x + recess_w - R, 10))
    x += recess_w
    bar.alpha_composite(pf, (x, 10)); x += pf.width
    bar.alpha_composite(bg, (x, 10))
    ox = -ge["offset"]["x"]
    top = max(-ge["offset"]["y"], 0)
    rx = W - gre["offset"]["fromRight"]  # right cap's left edge, measured from the bar's right end
    out = Image.new("RGBA", (ox + rx + gr.width, 53 + top))
    out.alpha_composite(bar, (ox, top))
    out.alpha_composite(gl, (0, top + ge["offset"]["y"]))
    out.alpha_composite(gr, (ox + rx, top + gre["offset"]["y"]))
    return out


def composition_page():
    f, ft = font(13), font(20)
    full = compose_bar(12, 216)
    narrow = compose_bar(6, 420)
    orig, _ = sprite("vhud", "actionbar-dwarf")
    # pixel check of the composed bar against the game's own assembly (bar rows only)
    pa, pb = full.load(), orig.load()
    ge = next(e for e in OUT["vhud"] if e["name"] == "gryphon-left")
    ox, top = -ge["offset"]["x"], max(-ge["offset"]["y"], 0)
    diff = sum(1 for by in range(10, 53) for bx in range(-ox, 1024 + ox)
               if pa[ox + bx, top + by] != pb[96 + bx, 75 + by])
    slots = sum(1 for by in range(10, 53) for bx in range(8, 512)
                if pa[ox + bx, top + by] != pb[96 + bx, 75 + by])
    CHECKS.append(f"composed bar vs actionbar-dwarf: {diff} of {(1024 + 2 * ox) * 43} bar-row pixels differ, {slots} of them in the slot row "
                  f"(the slot tile repeats one hand-drawn pocket); composed size {full.width}x{full.height}")
    blocks = [("Composed from parts at 1x: left end + 12 x actionbar-slot + page + recess (216) + perf + bags, gryphon-left/right at their offsets, xpbar-frame-tile over a 60% xpbar-fill", full),
              ("The game's own assembly at 1x (vhud/actionbar-dwarf, XP cells empty)", orig),
              ("A narrower composer bar from the same parts at 1x: 6 slots, recess stretched by repeating its tile to 420", narrow)]
    W = 2400
    H = 50
    for t, im in blocks:
        H += 22 + im.height + 14
    big = x2(full)
    halves = [big.crop((0, 0, big.width // 2, big.height)), big.crop((big.width // 2, 0, big.width, big.height))]
    bign = x2(narrow)
    H += 22 + 2 * (big.height + 8) + 14 + 22 + bign.height + 14
    page = Image.new("RGBA", (W, H), (24, 24, 28, 255))
    d = ImageDraw.Draw(page)
    d.text((12, 10), "Classic 1.12 action bar composed from vhud parts (proof that the pieces fit), on mid-grey; 2x is bilinear as a browser scales it.", font=ft, fill=(230, 200, 90, 255))
    y = 50
    for t, im in blocks:
        d.text((12, y), t + f"  [{im.width}x{im.height}]", font=f, fill=(235, 235, 235, 255)); y += 22
        page.paste(on(GREY, im), (12, y)); y += im.height + 14
    d.text((12, y), f"The composed full bar at 2x (bilinear), in two halves  [{big.width}x{big.height}]", font=f, fill=(235, 235, 235, 255)); y += 22
    for hh in halves:
        page.paste(on(GREY, hh), (12, y)); y += hh.height + 8
    y += 6
    d.text((12, y), f"The narrow composer bar at 2x (bilinear)  [{bign.width}x{bign.height}]", font=f, fill=(235, 235, 235, 255)); y += 22
    page.paste(on(DARK, bign), (12, y))
    return page


def backdrop_page(rows):
    f, ft = font(13), font(20)
    W = 2400
    items = []
    for tex, what, box in rows:
        items.append((f"{tex} ({what}): native 512x512 (shown 4:3 full-screen in game); scene band y{box[1]}-{box[3]} cut below the logo = {box[2] - box[0]}x{box[3] - box[1]}; at 2560 wide that is {2560 / (box[2] - box[0]):.1f}x", Image.open(PNG / f"Glues/LoadingScreens/{tex}.png").convert("RGBA").crop(box)))
    wm = Image.open(ASM / "world-map-azeroth.png").convert("RGBA")
    page = Image.new("RGBA", (W, 2300), (24, 24, 28, 255))
    d = ImageDraw.Draw(page)
    d.text((12, 10), "Backdrop candidates (copied to assets/raw/wallpapers/vanilla/). Left: native 1x. Right: a 1000 px wide window of the picture scaled to 2560 wide (bilinear) to show the real softness.", font=ft, fill=(230, 200, 90, 255))
    y = 50
    for t, im in items:
        d.text((12, y), t, font=f, fill=(235, 235, 235, 255)); y += 20
        page.paste(im, (12, y))
        k = 2560 / im.width
        big = im.resize((2560, round(im.height * k)), Image.BILINEAR)
        win = big.crop((780, 0, 1780, min(big.height, im.height + 120)))
        page.paste(win, (12 + im.width + 20, y))
        y += max(im.height, win.height) + 16
    d.text((12, y), "assembled/world-map-azeroth.png 1024x768 with its metal map frame: as a backdrop it is a bright parchment map, busy with labels; at 2560 wide it is 2.5x.", font=f, fill=(235, 235, 235, 255)); y += 20
    small = wm.resize((512, 384), Image.BILINEAR)
    page.paste(small, (12, y))
    big = wm.resize((2560, 1920), Image.BILINEAR).crop((900, 700, 1900, 1100))
    page.paste(big, (12 + 532, y))
    y += 400
    return page.crop((0, 0, W, y + 10))


# ------------------------------------------------------------------ main

def main():
    if not PNG.exists():
        raise SystemExit(f"missing {PNG}: the person's 1.12 files")
    for g in GROUPS:
        shutil.rmtree(SPRITES / g, ignore_errors=True)
    cut_actionbar()
    cut_hud_misc()
    cut_quest()
    cut_fx()
    cut_icons()
    rows = backdrops()
    MANIFEST.mkdir(parents=True, exist_ok=True)
    for g in GROUPS:
        for e in OUT[g]:
            if e.get("tiling") is None:
                e.pop("tiling", None)
        (MANIFEST / f"{g}.json").write_text(json.dumps(OUT[g], indent=2) + "\n")
        print(f"{g}: {len(OUT[g])} sprites")
    paths = contact_sheets([composition_page(), backdrop_page(rows)])
    for p in paths:
        im = Image.open(p)
        print(f"sheet {p.relative_to(ROOT)} {im.width}x{im.height}")
    for c in CHECKS:
        print("check:", c)


if __name__ == "__main__":
    main()
