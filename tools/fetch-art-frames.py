"""Fetch and cut World of Warcraft frame and control art.

Run:  uv run --with pillow python -I tools/fetch-art-frames.py

Idempotent. Downloads are cached in assets/raw/frames/ (not in git) and never refetched.
Everything in assets/sprites/frames/, assets/sprites/controls/, both manifests and the
docs/contact-sheets/frames-*.png sheets is regenerated from scratch on every run.

Sources
- wago.tools DB2 CSV exports: UiTextureAtlas (atlas -> FileDataID, size) and
  UiTextureAtlasMember (member name -> rectangle). Current retail build.
- wago.tools CASC file API (/api/casc/<FileDataID>) for the BLP textures (current retail).
- github.com/Gethe/wow-ui-textures as a fallback for classic files (PNG exports).
- github.com/Gethe/wow-ui-source (live) NineSliceLayouts.lua for frame offsets (outsets).

Downloads are untrusted data: they are only decoded as images, never executed.
"""

import csv
import io
import json
import math
import pathlib
import shutil
import struct
import sys
import time
import urllib.error
import urllib.request

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "assets" / "raw" / "frames"
OUT_FRAMES = ROOT / "assets" / "sprites" / "frames"
OUT_CONTROLS = ROOT / "assets" / "sprites" / "controls"
MANIFEST_DIR = ROOT / "assets" / "manifest"
SHEETS = ROOT / "docs" / "contact-sheets"

UA = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
WAGO_DB = "https://wago.tools/db2/{table}/csv"
WAGO_CASC = "https://wago.tools/api/casc/{fid}"
GETHE_TEX = "https://raw.githubusercontent.com/Gethe/wow-ui-textures/{branch}/{path}"
SOURCE_URL = "https://raw.githubusercontent.com/Gethe/wow-ui-source/live/Interface/AddOns/Blizzard_SharedXML/Mainline/NineSliceLayouts.lua"

# FileDataID -> game path (from wowdev/wow-listfile community-listfile.csv).
FILE_PATHS = {
    130750: "Interface/Buttons/UI-CheckBox-Check-Disabled.blp",
    130751: "Interface/Buttons/UI-CheckBox-Check.blp",
    130752: "Interface/Buttons/UI-CheckBox-Down.blp",
    130753: "Interface/Buttons/UI-CheckBox-Highlight.blp",
    130755: "Interface/Buttons/UI-CheckBox-Up.blp",
    130820: "Interface/Buttons/UI-MinusButton-Down.blp",
    130821: "Interface/Buttons/UI-MinusButton-Up.blp",
    130836: "Interface/Buttons/UI-PlusButton-Down.blp",
    130837: "Interface/Buttons/UI-PlusButton-Hilight.blp",
    130838: "Interface/Buttons/UI-PlusButton-Up.blp",
    130843: "Interface/Buttons/UI-RadioButton.blp",
    130860: "Interface/Buttons/UI-SliderBar-Button-Horizontal.blp",
    130937: "Interface/ChatFrame/ChatFrameBackground.blp",
    131071: "Interface/DialogFrame/UI-DialogBox-Background.blp",
    131072: "Interface/DialogFrame/UI-DialogBox-Border.blp",
    131074: "Interface/DialogFrame/UI-DialogBox-Divider.blp",
    131075: "Interface/DialogFrame/UI-DialogBox-Gold-Background.blp",
    131076: "Interface/DialogFrame/UI-DialogBox-Gold-Border.blp",
    131079: "Interface/DialogFrame/UI-DialogBox-Gold-Header.blp",
    131080: "Interface/DialogFrame/UI-DialogBox-Header.blp",
    136783: "Interface/QuestFrame/UI-HorizontalBreak.blp",
    136809: "Interface/QuestFrame/UI-QuestLogTitleHighlight.blp",
    136810: "Interface/QuestFrame/UI-QuestTitleHighlight.blp",
    136849: "Interface/Stationery/Stationery_ill1.blp",
    136859: "Interface/Stationery/StationeryTest1.blp",
    137056: "Interface/Tooltips/UI-Tooltip-Background.blp",
    137057: "Interface/Tooltips/UI-Tooltip-Border.blp",
    312922: "Interface/DialogFrame/UI-DialogBox-Background-Dark.blp",
    374154: "Interface/FrameGeneral/UI-Background-Marble.blp",
    374155: "Interface/FrameGeneral/UI-Background-Rock.blp",
    374162: "Interface/ChatFrame/ChatFrameTab-BGLeft.blp",
    374164: "Interface/ChatFrame/ChatFrameTab-BGMid.blp",
    374166: "Interface/ChatFrame/ChatFrameTab-BGRight.blp",
    374168: "Interface/ChatFrame/ChatFrameTab-HighlightLeft.blp",
    374170: "Interface/ChatFrame/ChatFrameTab-HighlightMid.blp",
    374172: "Interface/ChatFrame/ChatFrameTab-HighlightRight.blp",
    374174: "Interface/ChatFrame/ChatFrameTab-SelectedLeft.blp",
    374176: "Interface/ChatFrame/ChatFrameTab-SelectedMid.blp",
    374178: "Interface/ChatFrame/ChatFrameTab-SelectedRight.blp",
    375507: "Interface/ChatFrame/UI-ChatInputBorder-Left2.blp",
    375508: "Interface/ChatFrame/UI-ChatInputBorder-Right2.blp",
    389190: "Interface/ChatFrame/UI-ChatInputBorder-Mid2.blp",
    530420: "Interface/QuestFrame/QuestBG.blp",
    904010: "Interface/QuestFrame/QuestMapLogAtlas.blp",
    1318750: "Interface/OptionsFrame/Options.blp",
    1368285: "Interface/ItemTextFrame/Book.blp",
    1536801: "Interface/Buttons/128RedButton.blp",
    1538570: "Interface/MacroFrame/MacroPopup.blp",
    1723831: "Interface/FrameGeneral/UIFrame.blp",
    1723832: "Interface/FrameGeneral/UIFrameVertical.blp",
    1723833: "Interface/FrameGeneral/UIFrameHorizontal.blp",
    2142239: "Interface/FrameGeneral/UIFrameNeutral.blp",
    2142322: "Interface/FrameGeneral/UIFrameNeutralBackground.blp",
    2142370: "Interface/FrameGeneral/UIFrameNeutralVertical.blp",
    2406979: "Interface/FrameGeneral/UIFrameMetal2x.blp",
    2406984: "Interface/FrameGeneral/UIFrameMetalVertical2x.blp",
    2406987: "Interface/FrameGeneral/UIFrameMetalHorizontal2x.blp",
    2460936: "Interface/Common/ParchmentPopup.blp",
    2966265: "Interface/FrameGeneral/UIFrameGenericMetal.blp",
    2966269: "Interface/FrameGeneral/UIFrameGenericMetalVertical.blp",
    3054898: "Interface/AuctionFrame/AuctionHouseBackgrounds.blp",
    3056750: "Interface/FrameGeneral/UIFrameDiamondMetal2x.blp",
    3056755: "Interface/FrameGeneral/UIFrameDiamondMetalVertical2x.blp",
    3058483: "Interface/FrameGeneral/UIFrameDiamondMetalHeader2x.blp",
    3281887: "Interface/Common/CommonSearch.blp",
    3488277: "Interface/Common/CommonForms.blp",
    3813080: "Interface/QuestFrame/QuestBackgroundParchment.blp",
    3856481: "Interface/Buttons/128GoldRedButton.blp",
    3891059: "Interface/Tooltips/ChatBubble.blp",
    3891062: "Interface/Tooltips/ChatBubbleVertical.blp",
    4185447: "Interface/Tooltips/UIFrameTooltip.blp",
    4185455: "Interface/Tooltips/UIFrameTooltipBackground.blp",
    4185474: "Interface/Tooltips/UIFrameTooltipVertical.blp",
    4190634: "Interface/DialogFrame/UIFrameDialogBox.blp",
    4190636: "Interface/DialogFrame/UIFrameDialogBoxVertical.blp",
    4190639: "Interface/DialogFrame/UIFrameDialogBoxBackground.blp",
    4331838: "Interface/Buttons/MinimalScrollbarProportional.blp",
    4332072: "Interface/Buttons/MinimalScrollbarVertical.blp",
    4417031: "Interface/Professions/Professions.blp",
    4567914: "Interface/Buttons/MinimalSliderBar.blp",
    4571485: "Interface/Options/OptionsExpandListButton.blp",
    4614134: "Interface/Common/MinimalCheckbox.blp",
    4659666: "Interface/Professions/ProfessionBackgroundArt.blp",
    4698972: "Interface/Buttons/RedButton2x.blp",
    4699152: "Interface/FrameGeneral/UIFrameDragonflight.blp",
    4699279: "Interface/FrameGeneral/UIFrameDragonflightBackground.blp",
    4699292: "Interface/FrameGeneral/UIFrameDragonflightVertical.blp",
    4707839: "Interface/FrameGeneral/UIFrameTabs.blp",
    5390329: "Interface/Common/CommonDropdown.blp",
    5412379: "Interface/Common/CommonDropdown2x.blp",
    5684744: "Interface/QuestFrame/QuestlogFrame.blp",
    5684755: "Interface/QuestFrame/Questlogbackground.blp",
    5684767: "Interface/QuestFrame/QuestlogFrame2x.blp",
    5874260: "Interface/FrameGeneral/UIFrameTheWarWithinBackground.blp",
    7318373: "Interface/FrameGeneral/UIFrameMidnightBackground.blp",
}

_last_request = [0.0]


def log(*a):
    print(*a, file=sys.stderr)


def fetch(url, dest):
    """Download url to dest unless dest already exists. Returns True on success."""
    dest = pathlib.Path(dest)
    if dest.exists() and dest.stat().st_size > 0:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = None
    for attempt in range(5):
        wait = 0.8 - (time.time() - _last_request[0])
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503, 504) and attempt < 4:
                pause = 10 * (attempt + 1)
                log(f"  {e.code} from {url}, waiting {pause}s")
                time.sleep(pause)
                continue
            log("  fetch failed", url, e)
            return False
        except Exception as e:  # noqa: BLE001
            log("  fetch failed", url, e)
            return False
    if data is None:
        return False
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(data)
    tmp.rename(dest)
    log("  fetched", url, len(data))
    return True


# ---------------------------------------------------------------- BLP decoding

def decode_blp(data):
    if data[:4] == b"BLP2":
        enc = data[8]
        w, h = struct.unpack_from("<II", data, 12)
        off = struct.unpack_from("<16I", data, 20)[0]
        if enc == 3:  # uncompressed BGRA, not supported by Pillow
            raw = data[off:off + w * h * 4]
            return Image.frombuffer("RGBA", (w, h), raw, "raw", "BGRA", 0, 1).copy()
    return Image.open(io.BytesIO(data)).convert("RGBA")


_sheet_cache = {}


def sheet(fid):
    if fid in _sheet_cache:
        return _sheet_cache[fid]
    dest = RAW / "casc" / f"{fid}.blp"
    img = None
    if fetch(WAGO_CASC.format(fid=fid), dest):
        data = dest.read_bytes()
        if data[:4] == b"BLP2":
            img = decode_blp(data)
        else:
            dest.unlink()
    if img is None and fid in FILE_PATHS:  # fallback: Gethe PNG export
        path = FILE_PATHS[fid].rsplit(".", 1)[0]
        for branch in ("live", "classic"):
            for ext in (".png", ".PNG"):
                d = RAW / "gethe" / branch / (path + ext)
                if fetch(GETHE_TEX.format(branch=branch, path=path + ext), d):
                    img = Image.open(d).convert("RGBA")
                    break
            if img is not None:
                break
    if img is None:
        raise SystemExit(f"cannot get file {fid}")
    _sheet_cache[fid] = img
    return img


# ---------------------------------------------------------------- atlas tables

ATLAS = {}
MEMBERS = {}


def load_tables():
    for t in ("UiTextureAtlas", "UiTextureAtlasMember"):
        if not fetch(WAGO_DB.format(table=t), RAW / "db" / f"{t}.csv"):
            raise SystemExit(f"cannot fetch {t}")
    with open(RAW / "db" / "UiTextureAtlas.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ATLAS[int(r["ID"])] = {"fid": int(r["FileDataID"]), "w": int(r["AtlasWidth"]), "h": int(r["AtlasHeight"])}
    with open(RAW / "db" / "UiTextureAtlasMember.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            MEMBERS.setdefault(r["CommittedName"].lower(), []).append(r)


class Piece:
    """A cropped image plus where it came from."""

    def __init__(self, img, src, scale=1):
        self.img = img
        self.src = src
        self.scale = scale


def A(name, atlas=None):
    """Crop an atlas member. Picks the lowest atlas id unless one is given."""
    rows = MEMBERS.get(name.lower())
    if not rows:
        raise SystemExit(f"atlas member not found: {name}")
    if atlas is not None:
        rows = [r for r in rows if int(r["UiTextureAtlasID"]) == atlas]
    r = sorted(rows, key=lambda r: int(r["UiTextureAtlasID"]))[0]
    aid = int(r["UiTextureAtlasID"])
    fid = ATLAS[aid]["fid"]
    L, R, T, B = (int(r[k]) for k in ("CommittedLeft", "CommittedRight", "CommittedTop", "CommittedBottom"))
    img = sheet(fid).crop((L, T, R, B))
    ow, oh = int(r["OverrideWidth"] or 0), int(r["OverrideHeight"] or 0)
    scale = 1
    if name.lower().endswith("-2x") or (ow and ow * 2 == (R - L)):
        scale = 2
    src = {"site": "wago.tools", "branch": "retail (current)", "fileDataID": fid,
           "path": FILE_PATHS.get(fid), "atlas": [r["CommittedName"]], "rect": [L, T, R - L, B - T]}
    return Piece(img, src, scale)


def F(fid, rect=None):
    """A whole texture file, or a rect (x, y, w, h) of it."""
    img = sheet(fid)
    if rect:
        x, y, w, h = rect
        img = img.crop((x, y, x + w, y + h))
    else:
        rect = [0, 0, img.width, img.height]
    src = {"site": "wago.tools", "branch": "retail (current)", "fileDataID": fid,
           "path": FILE_PATHS.get(fid), "rect": list(rect)}
    return Piece(img, src, 1)


def merge_src(pieces):
    first = pieces[0].src
    src = {"site": first["site"], "branch": first["branch"]}
    fids = sorted({p.src["fileDataID"] for p in pieces})
    src["fileDataID"] = fids[0] if len(fids) == 1 else fids
    paths = [FILE_PATHS.get(f) for f in fids]
    src["path"] = paths[0] if len(paths) == 1 else paths
    atl = [a for p in pieces for a in p.src.get("atlas", [])]
    if atl:
        src["atlas"] = atl
    src["rect"] = [p.src["rect"] for p in pieces]
    return src


# ---------------------------------------------------------------- image helpers

def flip_h(p):
    return Piece(p.img.transpose(Image.FLIP_LEFT_RIGHT), p.src, p.scale)


def flip_v(p):
    return Piece(p.img.transpose(Image.FLIP_TOP_BOTTOM), p.src, p.scale)


def tile_into(canvas, tile, box, phase=(0, 0)):
    """Repeat tile over box (x0, y0, x1, y1); a tile corner sits at phase."""
    x0, y0, x1, y1 = box
    if x1 <= x0 or y1 <= y0:
        return
    tw, th = tile.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sx = phase[0] - math.ceil((phase[0] - x0) / tw) * tw
    sy = phase[1] - math.ceil((phase[1] - y0) / th) * th
    y = sy
    while y < y1:
        x = sx
        while x < x1:
            layer.paste(tile, (x, y))
            x += tw
        y += th
    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).rectangle((x0, y0, x1 - 1, y1 - 1), fill=255)
    clipped = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    clipped.paste(layer, (0, 0), mask)
    canvas.alpha_composite(clipped)


def uniform_along(img, axis, tol=6):
    """True if every row (axis=1) or column (axis=0) of img is (nearly) identical."""
    px = img.load()
    w, h = img.size
    if axis == 1:  # vertical edge: compare rows to the first row
        for y in range(h):
            for x in range(w):
                if max(abs(a - b) for a, b in zip(px[x, y], px[x, 0])) > tol:
                    return False
    else:
        for x in range(w):
            for y in range(h):
                if max(abs(a - b) for a, b in zip(px[x, y], px[0, y])) > tol:
                    return False
    return True


def shorten(p, axis, n, tol=6):
    """Cut a long uniform edge tile down to n px along its length (only if uniform within tol).
    The cut is taken from the middle of the piece."""
    if not uniform_along(p.img, axis, tol):
        return p, False
    w, h = p.img.size
    if axis == 1:
        y = (h - n) // 2
        box = (0, y, w, y + n)
    else:
        x = (w - n) // 2
        box = (x, 0, x + n, h)
    src = dict(p.src)
    r = src["rect"]
    src["rect"] = [r[0] + box[0], r[1] + box[1], box[2] - box[0], box[3] - box[1]]
    return Piece(p.img.crop(box), src, p.scale), True


def ADD(p):
    """Texture meant for additive blending (opaque black = nothing): turn brightness into alpha so
    it can be drawn with normal blending. Over a dark surface the result is the same."""
    img = p.img.convert("RGBA")
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            m = max(r, g, b)
            if m == 0:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r * 255 // m, g * 255 // m, b * 255 // m, m * a // 255)
    src = dict(p.src)
    src["blend"] = "ADD in the game; black keyed to alpha here"
    return Piece(img, src, p.scale)


def seam_ratio(img):
    """How much bigger the wrap-around seam is than a typical neighbour step (x, y)."""
    im = img.convert("RGBA")
    w, h = im.size
    px = im.load()
    step = max(1, min(w, h) // 128)

    def coldiff(a, b):
        s = 0
        n = 0
        for y in range(0, h, step):
            s += sum(abs(c - d) for c, d in zip(px[a, y], px[b, y]))
            n += 1
        return s / n

    def rowdiff(a, b):
        s = 0
        n = 0
        for x in range(0, w, step):
            s += sum(abs(c - d) for c, d in zip(px[x, a], px[x, b]))
            n += 1
        return s / n

    cols = [coldiff(i, i + 1) for i in range(0, w - 1, max(1, w // 32))]
    rows = [rowdiff(i, i + 1) for i in range(0, h - 1, max(1, h // 32))]
    cx = coldiff(w - 1, 0) / (sum(cols) / len(cols) + 1.0)
    cy = rowdiff(h - 1, 0) / (sum(rows) / len(rows) + 1.0)
    return round(cx, 2), round(cy, 2)


def alpha_bbox(imgs):
    box = None
    for im in imgs:
        b = im.getchannel("A").point(lambda a: 255 if a > 2 else 0).getbbox()
        if b is None:
            continue
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return box


def defringe(img):
    """Give fully transparent pixels the colour of their nearest opaque neighbour.

    Several classic BLPs store white or black RGB under alpha 0, which shows as a halo once the
    texture is scaled with bilinear filtering. Only colour under alpha=0 changes."""
    img = img.convert("RGBA")
    a = img.getchannel("A")
    if a.getextrema()[0] > 0:
        return img
    from PIL import ImageFilter
    rgb = Image.new("RGBA", img.size, (0, 0, 0, 0))
    rgb.paste(img, (0, 0), a.point(lambda v: 255 if v > 0 else 0))
    acc = rgb
    for _ in range(4):  # grow colour outwards a few pixels
        grown = acc.filter(ImageFilter.MaxFilter(3))
        acc_a = acc.getchannel("A")
        acc = Image.composite(acc, grown, acc_a.point(lambda v: 255 if v > 0 else 0))
    out = Image.merge("RGBA", (*acc.split()[:3], a))
    return out


# ---------------------------------------------------------------- composers

def underfill(border, under_layer):
    """Lay under_layer beneath border, but only inside the border's opaque rim (the transparent
    outside is found by flood-filling from the image edge), so nothing shows past torn edges."""
    W, H = border.size
    m = Image.new("L", (W + 2, H + 2), 0)
    m.paste(border.getchannel("A").point(lambda v: 255 if v > 200 else 0), (1, 1))
    ImageDraw.floodfill(m, (0, 0), 128)
    inside = m.crop((1, 1, W + 1, H + 1)).point(lambda v: 0 if v == 128 else 255)
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    base.paste(under_layer, (0, 0), inside)
    base.alpha_composite(border)
    return base


def compose_nineslice(tl, tr, bl, br, top, bottom, left, right, center=None, center_tile=None):
    """Assemble one nine-slice image: four corners and one tile of each edge, exact fit.

    Corners may differ in size. Columns and rows take the largest piece; where a corner is
    smaller than its cell, the neighbouring edge continues into the cell exactly as the
    game draws it (edges are anchored corner to corner)."""
    Lw = max(tl.img.width, bl.img.width, left.img.width)
    Rw = max(tr.img.width, br.img.width, right.img.width)
    Th = max(tl.img.height, tr.img.height, top.img.height)
    Bh = max(bl.img.height, br.img.height, bottom.img.height)
    Mw = top.img.width * bottom.img.width // math.gcd(top.img.width, bottom.img.width)
    Mh = left.img.height * right.img.height // math.gcd(left.img.height, right.img.height)
    if Mw > 512:
        Mw = max(top.img.width, bottom.img.width)
    if Mh > 512:
        Mh = max(left.img.height, right.img.height)
    W, H = Lw + Mw + Rw, Th + Mh + Bh
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if center_tile is not None:
        # The border pieces fade out towards the inside, so the game lays the background under the
        # whole frame. Lay it from where each edge first turns opaque, so it never shows past the rim.
        def first_opaque(img, axis, from_end):
            a = img.getchannel("A").load()
            w, h = img.size
            n = h if axis == "y" else w
            for i in range(n):
                k = n - 1 - i if from_end else i
                v = a[w // 2, k] if axis == "y" else a[k, h // 2]
                if v >= 250:
                    return i
            return 0
        it = first_opaque(top.img, "y", False)
        ib = first_opaque(bottom.img, "y", True)
        il = first_opaque(left.img, "x", False)
        ir = first_opaque(right.img, "x", True)
        tile_into(c, center_tile.img, (il, it, W - ir, H - ib), (Lw, Th))
        under_layer = c
        c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if center is not None:
        tile_into(c, center.img, (Lw, Th, Lw + Mw, Th + Mh), (Lw, Th))
    # edges (top-aligned, bottom-aligned, left-aligned, right-aligned)
    tile_into(c, top.img, (tl.img.width, 0, W - tr.img.width, top.img.height), (Lw, 0))
    tile_into(c, bottom.img, (bl.img.width, H - bottom.img.height, W - br.img.width, H), (Lw, H - bottom.img.height))
    tile_into(c, left.img, (0, tl.img.height, left.img.width, H - bl.img.height), (0, Th))
    tile_into(c, right.img, (W - right.img.width, tr.img.height, W, H - br.img.height), (W - right.img.width, Th))
    # corners
    c.alpha_composite(tl.img, (0, 0))
    c.alpha_composite(tr.img, (W - tr.img.width, 0))
    c.alpha_composite(bl.img, (0, H - bl.img.height))
    c.alpha_composite(br.img, (W - br.img.width, H - br.img.height))
    if center_tile is not None:
        c = underfill(c, under_layer)
    return c, {"top": Th, "right": Rw, "bottom": Bh, "left": Lw}


def compose_threeslice(left, mid, right, vertical=False, under=False):
    if not vertical:
        H = max(left.img.height, mid.img.height, right.img.height)
        W = left.img.width + mid.img.width + right.img.width
        c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if under:  # ends fade into the middle: the middle runs underneath them
            tile_into(c, mid.img, (0, 0, W, mid.img.height), (left.img.width, 0))
        else:
            c.alpha_composite(mid.img, (left.img.width, 0))
        c.alpha_composite(left.img, (0, 0))
        c.alpha_composite(right.img, (W - right.img.width, 0))
        return c, {"top": 0, "right": right.img.width, "bottom": 0, "left": left.img.width}
    W = max(left.img.width, mid.img.width, right.img.width)
    H = left.img.height + mid.img.height + right.img.height
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    c.alpha_composite(left.img, (0, 0))
    c.alpha_composite(mid.img, (0, left.img.height))
    c.alpha_composite(right.img, (0, H - right.img.height))
    if under:
        # Top and bottom fade out over their whole width: the middle overlaps them up to where
        # each end piece is fully opaque again.
        ta = left.img.getchannel("A").load()
        ba = right.img.getchannel("A").load()
        y0 = left.img.height
        while y0 > 0 and ta[left.img.width // 2, y0 - 1] < 250:
            y0 -= 1
        y1 = 0
        while y1 < right.img.height and ba[right.img.width // 2, y1] < 250:
            y1 += 1
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tile_into(lay, mid.img, (0, y0, mid.img.width, H - right.img.height + y1), (0, left.img.height))
        lay.alpha_composite(c)
        c = lay
    return c, {"top": left.img.height, "right": 0, "bottom": right.img.height, "left": 0}


def backdrop_edge(fid, seg):
    """Classic backdrop edge file: 8 square segments L, R, T, B, TL, TR, BL, BR in a row.
    T and B are stored as vertical strips and rotated by the game."""
    img = sheet(fid)
    n = img.width // 8
    parts = [img.crop((i * n, 0, (i + 1) * n, n)) for i in range(8)]
    # only use the strip height that is really there (files are n x n segments)
    src = lambda i: {"site": "wago.tools", "branch": "retail (current)", "fileDataID": fid,
                     "path": FILE_PATHS.get(fid), "rect": [i * n, 0, n, n]}
    L = Piece(parts[0], src(0))
    R = Piece(parts[1], src(1))
    T = Piece(parts[2].transpose(Image.ROTATE_270), src(2))
    B = Piece(parts[3].transpose(Image.ROTATE_270), src(3))
    TL, TR, BL, BR = (Piece(parts[i], src(i)) for i in (4, 5, 6, 7))
    return TL, TR, BL, BR, T, B, L, R


# ---------------------------------------------------------------- registry

ENTRIES = []  # dicts with an "img" key until written


def add(cat, name, kind, img, src, scale=1, slice_=None, seamless=None, notes="", outset=None, sheet_no=None):
    e = {"cat": cat, "name": name, "kind": kind, "img": img, "source": src, "scale": scale,
         "notes": notes, "sheet": sheet_no}
    if slice_ is not None:
        e["slice"] = slice_
    if outset is not None:
        e["outset"] = outset
    if seamless is not None:
        e["seamless"] = seamless
    ENTRIES.append(e)
    return e


def add_piece(cat, name, piece, kind="sprite", notes="", **kw):
    return add(cat, name, kind, piece.img, piece.src, scale=piece.scale, notes=notes, **kw)


def add_group(cat, items, kind="sprite", notes="", trim=True):
    """items: [(name, piece)]. Crops all to the union of their alpha boxes so states align."""
    box = alpha_bbox([p.img for _, p in items]) if trim else None
    for name, p in items:
        img = p.img
        src = dict(p.src)
        if box and box != (0, 0, img.width, img.height):
            img = img.crop(box)
            r = src["rect"]
            src["rect"] = [r[0] + box[0], r[1] + box[1], box[2] - box[0], box[3] - box[1]]
        add(cat, name, kind, img, src, scale=p.scale, notes=notes)


def add_nine(name, pieces, notes="", outset_logical=None, center=None, center_tile=None, cat="frames"):
    tl, tr, bl, br, t, b, l, r = pieces
    img, sl = compose_nineslice(tl, tr, bl, br, t, b, l, r, center=center, center_tile=center_tile)
    used = [tl, tr, bl, br, t, b, l, r] + [p for p in (center, center_tile) if p is not None]
    src = merge_src(used)
    scale = tl.scale
    outset = None
    if outset_logical:
        outset = {k: v * scale for k, v in outset_logical.items()}
    fill = center is not None or center_tile is not None
    notes = (notes + " " if notes else "") + (
        "Centre filled: use border-image with 'fill'." if fill else "Centre transparent: put a fill behind it.")
    return add(cat, name, "nineslice", img, src, scale=scale, slice_=sl, notes=notes, outset=outset)


def add_three(cat, name, left, mid, right, vertical=False, notes="", under=False):
    img, sl = compose_threeslice(left, mid, right, vertical, under)
    return add(cat, name, "threeslice", img, merge_src([left, mid, right]), scale=left.scale, slice_=sl, notes=notes)


def add_tile(cat, name, piece, notes="", seamless=None):
    """seamless=None trusts the measured seam; pass False where a look at the 2x2 repeat on the
    contact sheet says otherwise (the measure cannot see a dark band that meets a dark band)."""
    rx, ry = seam_ratio(piece.img)
    ok = rx < 2.0 and ry < 2.0
    n = f"Seam check (wrap step / typical step) x={rx}, y={ry}: {'tiles seamlessly' if ok else 'visible seam'}."
    if seamless is not None:
        ok = seamless
        n += " Judged by eye on the contact sheet: " + ("seamless." if ok else "not seamless.")
    if notes:
        n = notes + " " + n
    return add(cat, name, "tile", piece.img, piece.src, scale=piece.scale, seamless=ok, notes=n)


# ---------------------------------------------------------------- the art list

def build_frames():
    # Standard metal window (ButtonFrameTemplateNoPortrait / PortraitFrameTemplate).
    m = lambda n: A(n)
    metal = [m("ui-frame-metal-cornertopleft-2x"), m("ui-frame-metal-cornertopright-2x"),
             m("ui-frame-metal-cornerbottomleft-2x"), m("ui-frame-metal-cornerbottomright-2x"),
             m("_ui-frame-metal-edgetop-2x"), m("_ui-frame-metal-edgebottom-2x"),
             m("!ui-frame-metal-edgeleft-2x"), m("!ui-frame-metal-edgeright-2x")]
    for p in metal:
        p.scale = 2
    add_nine("metal-frame", metal, outset_logical={"top": 16, "right": 4, "bottom": 3, "left": 8},
             notes="Standard window (ButtonFrameTemplateNoPortrait). The top slice includes the dark title bar "
                   "strip. outset = how far the art reaches outside the frame's box in the game layout "
                   "(sprite px). Corners differ in size; the bottom edge continues under the cells of the "
                   "smaller bottom corners.")
    portrait = list(metal)
    portrait[0] = m("ui-frame-portraitmetal-cornertopleft-2x")
    portrait[0].scale = 2
    add_nine("metal-frame-portrait", portrait, outset_logical={"top": 16, "right": 4, "bottom": 3, "left": 13},
             notes="PortraitFrameTemplate: gold portrait ring in the top-left corner (ring centre is empty for a "
                   "portrait/icon).")
    small = list(metal)
    small[0] = m("ui-frame-portraitmetal-cornertopleftsmall-2x")
    small[0].scale = 2
    add_nine("metal-frame-portrait-small", small, outset_logical={"top": 16, "right": 4, "bottom": 3, "left": 13},
             notes="HeldBagLayout: smaller portrait ring.")

    # Inner inset (InsetFrameTemplate), 1x art.
    inset = [A("UI-Frame-InnerTopLeft"), A("UI-Frame-InnerTopRight"), A("UI-Frame-InnerBotLeftCorner"),
             A("UI-Frame-InnerBotRight"), A("_UI-Frame-InnerTopTile"), A("_UI-Frame-InnerBotTile"),
             A("!UI-Frame-InnerLeftTile"), A("!UI-Frame-InnerRightTile")]
    short = []
    cut = True
    for i, p in enumerate(inset):
        if i in (4, 5):
            p, ok = shorten(p, 0, 32, tol=24)
            cut = cut and ok
        elif i in (6, 7):
            p, ok = shorten(p, 1, 32, tol=24)
            cut = cut and ok
        short.append(p)
    add_nine("inset-frame", short if cut else inset, notes="InsetFrameTemplate inner bevel, 1x (6 px corners, "
             "3 px edges). " + ("Edge tiles are near-uniform along their length, so 32 px were cut from the "
                                "middle of each 256 px tile." if cut else "Edges are the full 256 px tiles."))

    # Gold dialog: Dialog layout (DiamondMetal), 2x.
    dm = [A("ui-frame-diamondmetal-cornertopleft-2x"), A("ui-frame-diamondmetal-cornertopright-2x"),
          A("ui-frame-diamondmetal-cornerbottomleft-2x"), A("ui-frame-diamondmetal-cornerbottomright-2x"),
          A("_ui-frame-diamondmetal-edgetop-2x"), A("_ui-frame-diamondmetal-edgebottom-2x"),
          A("!ui-frame-diamondmetal-edgeleft-2x"), A("!ui-frame-diamondmetal-edgeright-2x")]
    add_nine("dialog-gold", dm, notes="NineSliceLayouts.Dialog (UI-Frame-DiamondMetal): gold dialog border, "
             "2x (64 px logical corners). No offsets in the layout.")
    add_three("frames", "dialog-gold-header", A("ui-frame-diamondmetal-header-cornerleft-2x"),
              A("_ui-frame-diamondmetal-header-tile-2x"), A("ui-frame-diamondmetal-header-cornerright-2x"),
              notes="Header plate for the gold dialog (title sits on the middle). 2x.")

    # Tooltip (TooltipDefaultLayout), plus centre fill.
    tt = [A("Tooltip-NineSlice-CornerTopLeft"), A("Tooltip-NineSlice-CornerTopRight"),
          A("Tooltip-NineSlice-CornerBottomLeft"), A("Tooltip-NineSlice-CornerBottomRight"),
          A("_Tooltip-NineSlice-EdgeTop"), A("_Tooltip-NineSlice-EdgeBottom"),
          A("!Tooltip-NineSlice-EdgeLeft"), A("!Tooltip-NineSlice-EdgeRight")]
    add_nine("tooltip", tt, notes="TooltipDefaultLayout border, 1x. The game draws tooltip-fill under it, "
             "inset 4 px less than the border (Center x=-4,y=4,x1=4,y1=-4) and tints it with "
             "TOOLTIP_DEFAULT_BACKGROUND_COLOR (about rgba(0,0,0,0.9) over the dark-blue fill).")
    add_piece("frames", "tooltip-arrow-bottom", A("tooltip-nineslice-bottomarrow"),
              notes="Tooltip pointer, sits on the bottom edge.")
    add_nine("tooltip-classic", list(backdrop_edge(137057, None)),
             notes="Classic backdrop border Tooltips/UI-Tooltip-Border (edgeSize 16). Top/bottom strips "
                   "rotated from the file's vertical strips as the backdrop code does.")

    # Chat bubble.
    cb = [A("ChatBubble-NineSlice-CornerTopLeft"), A("ChatBubble-NineSlice-CornerTopRight"),
          A("ChatBubble-NineSlice-CornerBottomLeft"), A("ChatBubble-NineSlice-CornerBottomRight"),
          A("_ChatBubble-NineSlice-EdgeTop"), A("_ChatBubble-NineSlice-EdgeBottom"),
          A("!ChatBubble-NineSlice-EdgeLeft"), A("!ChatBubble-NineSlice-EdgeRight")]
    add_nine("chat-bubble", cb, center=A("ChatBubble-NineSlice-Center"),
             notes="NineSliceLayouts.ChatBubble; atlas pieces are 32 px drawn at 16 px (scale 2). "
                   "The game tints the bubble by chat type (say = white text on near-black).")
    add_piece("frames", "chat-bubble-tail", A("ChatBubble-Tail"),
              notes="Bubble tail; anchor its top edge under the bubble's bottom edge, near the left.")

    # Parchment popup nine-slice (the big parchment panel).
    pp = [A("parchmentpopup-topleft"), A("parchmentpopup-topright"), A("parchmentpopup-bottomleft"),
          A("parchmentpopup-bottomright"), A("parchmentpopup-top"), A("parchmentpopup-bottom"),
          A("parchmentpopup-left"), A("parchmentpopup-right")]
    add_nine("parchment-panel", pp, center_tile=A("parchmentpopup-background"),
             notes="Common/ParchmentPopup: a full parchment nine-slice with burnt edges; best large stretchable "
                   "parchment. Edge pieces are whole spans (498 / 221 px) that the game stretches. The edge pieces "
                   "fade inwards, so the parchment-popup-fill tile is baked in under the whole rim. For big boxes, "
                   "use border-image without 'fill' and parchment-popup-fill as a tiled background behind it, "
                   "so the texture is not stretched.")
    add_piece("frames", "parchment-filigree", A("parchmentpopup-filigree"),
              notes="Gold filigree corner ornament for the parchment panel (top-left; mirror for others).")

    # Dragonflight frame (DragonflightMissionFrame), stone and silver with dragon corners.
    df = [A("Dragonflight-NineSlice-CornerTopLeft"), A("Dragonflight-NineSlice-CornerTopRight"),
          A("Dragonflight-NineSlice-CornerBottomLeft"), A("Dragonflight-NineSlice-CornerBottomRight"),
          A("_dragonflight-nineslice-edgetop"), A("_dragonflight-nineslice-edgebottom"),
          A("!ui-frame-dragonflight-tileleft"), A("!ui-frame-dragonflight-tileright")]
    add_nine("dragonflight-frame", df, outset_logical={"top": 6, "right": 6, "bottom": 6, "left": 6},
             notes="DragonflightMissionFrame. The layout names !Dragonflight-NineSlice-EdgeLeft/Right, which no "
                   "longer exist in the atlas table; the matching !ui-frame-dragonflight-tileleft/right are used.")
    add_three("frames", "dragonflight-title", A("ui-frame-dragonflight-titleleft"),
              A("_ui-frame-dragonflight-titlemiddle"), A("ui-frame-dragonflight-titleright"),
              notes="Title plate that sits across the top of the Dragonflight frame.")
    add_piece("frames", "dragonflight-gold-detail-top", A("dragonflight-golddetailtop"),
              notes="Gold ornament centred on the top edge.")
    add_piece("frames", "dragonflight-gold-detail-bottom", A("dragonflight-golddetailbottom"))

    # Wooden neutral frame (WoodenNeutralFrameTemplate style, ui-frame-neutral pieces).
    nc = A("ui-frame-neutral-corner")
    nt = [nc, flip_h(nc), flip_v(nc), flip_v(flip_h(nc)), A("_ui-frame-neutral-tiletop"),
          A("_ui-frame-neutral-tilebottom"), A("!UI-Frame-Neutral-TileLeft"), A("!UI-Frame-Neutral-TileRight")]
    add_nine("wood-frame", nt, outset_logical={"top": 6, "right": 6, "bottom": 6, "left": 6},
             notes="Wooden neutral frame; one corner mirrored to the other three as the layout does.")
    add_three("frames", "wood-title", A("ui-frame-neutral-titleleft"), A("_ui-frame-neutral-titlemiddle"),
              A("ui-frame-neutral-titleright"), under=True,
              notes="Title plate for the wooden frame. The end pieces fade out inwards, so the middle runs "
                    "under them (already baked in).")

    # Generic metal (GenericMetal layout: mirrored corner).
    gc = A("UI-Frame-GenericMetal-Corner")
    gm = [gc, flip_h(gc), flip_v(gc), flip_v(flip_h(gc)), A("_UI-Frame-GenericMetal-TileTop"),
          A("_UI-Frame-GenericMetal-TileBottom"), A("!UI-Frame-GenericMetal-TileLeft"),
          A("!UI-Frame-GenericMetal-TileRight")]
    add_nine("generic-metal-frame", gm, outset_logical={"top": 6, "right": 6, "bottom": 6, "left": 6},
             notes="NineSliceLayouts.GenericMetal (mirrored corner).")

    # Modern dark dialog box (StaticPopup / dialogbox-nineslice).
    db = [A("dialogbox-nineslice-cornertopleft"), A("dialogbox-nineslice-cornertopright"),
          A("dialogbox-nineslice-cornerbottomleft"), A("dialogbox-nineslice-cornerbottomright"),
          A("_dialogbox-nineslice-edgetop"), A("_dialogbox-nineslice-edgebottom"),
          A("!dialogbox-nineslice-edgeleft"), A("!dialogbox-nineslice-edgeright")]
    add_nine("dialog-dark", db, notes="Modern dark dialog box border (StaticPopup). Pair with dialog-dark-fill.")

    # Settings / options frame.
    of = [A("optionsframe-nineslice-cornertopleft"), A("optionsframe-nineslice-cornertopright"),
          A("optionsframe-nineslice-cornerbottomleft"), A("optionsframe-nineslice-cornerbottomright"),
          A("_optionsframe-nineslice-edgetop"), A("_optionsframe-nineslice-edgebottom"),
          A("!optionsframe-nineslice-edgeleft"), A("!optionsframe-nineslice-edgeright")]
    add_nine("options-frame", of, notes="Settings panel inner frame border.")

    # Classic dialog borders (backdrop files), fallbacks.
    add_nine("dialog-classic", list(backdrop_edge(131072, None)),
             notes="Classic DialogFrame/UI-DialogBox-Border backdrop edge (edgeSize 32). Pair with "
                   "dialog-classic-fill.")
    add_nine("dialog-classic-gold", list(backdrop_edge(131076, None)),
             notes="Classic DialogFrame/UI-DialogBox-Gold-Border backdrop edge (edgeSize 32).")
    add_group("frames", [("dialog-classic-header", F(131080))], notes="Classic dialog header plate, trimmed.")
    add_group("frames", [("dialog-classic-gold-header", F(131079))], notes="Classic gold dialog header plate, trimmed.")

    # Title bar tiles from the classic-era UIFrame atlas.
    add_tile("frames", "title-bar-tile", A("_UI-Frame-TitleTile"), notes="Old ButtonFrame title bar tile, 1x.")
    add_tile("frames", "title-bar-bg-tile", A("_UI-Frame-TitleTileBg"),
             notes="Old ButtonFrame title background tile, 1x. The modern metal frame has its title strip "
                   "inside metal-frame's top slice instead.")


def build_fills():
    S = 2
    # Seamless tiles.
    add_tile("frames", "rock-tile", F(374155), notes="FrameGeneral/UI-Background-Rock, 1x.")
    add_tile("frames", "marble-tile", F(374154), notes="FrameGeneral/UI-Background-Marble, 1x.")
    add_tile("frames", "dialog-classic-fill", F(131071), notes="DialogFrame/UI-DialogBox-Background (the game "
             "draws it with alpha; it is near-black and semi-transparent).")
    add_tile("frames", "dialog-classic-dark-fill", F(312922), notes="DialogFrame/UI-DialogBox-Background-Dark.")
    add_tile("frames", "dialog-classic-gold-fill", F(131075), notes="DialogFrame/UI-DialogBox-Gold-Background: "
             "a flat translucent brown; the last pixel row is one shade off, which the seam check flags. "
             "A plain colour does the same job.")
    add_tile("frames", "dialog-dark-fill", A("ui-frame-dialogbox-backgroundtile"),
             notes="Modern dialog box background tile (pairs with dialog-dark).")
    add_tile("frames", "tooltip-fill", A("Tooltip-NineSlice-Center"),
             notes="Modern tooltip centre (flags say it tiles both ways); the game tints it by vertex colour.")
    add_tile("frames", "tooltip-classic-fill", F(137056), notes="Classic Tooltips/UI-Tooltip-Background "
             "(a flat white square the game tints).")
    add_tile("frames", "dragonflight-fill", A("ui-frame-dragonflight-backgroundtile"),
             notes="Dragonflight frame background tile (dark slate).")
    add_tile("frames", "warwithin-fill", A("ui-frame-thewarwithin-backgroundtile"),
             notes="The War Within frame background tile.")
    add_tile("frames", "midnight-fill", A("ui-frame-midnight-backgroundtile"), notes="Midnight frame background.")
    add_tile("frames", "wood-fill", A("UI-Frame-Neutral-BackgroundTile"), notes="Neutral frame background.")
    add_tile("frames", "stone-fill", A("ClassHall_StoneFrame-BackgroundTile"), notes="Class hall stone background.")
    add_tile("frames", "collections-fill", A("collections-background-tile"), notes="Collections journal background.")
    add_tile("frames", "parchment-tile", A("AdventureMap_TileBg_Parchment"),
             notes="Adventure map parchment tile, 512 px.")
    add_tile("frames", "parchment-band", A("FontStyle_Parchment"), seamless=False,
             notes="Orange parchment, 256 px. Repeats cleanly left to right only: it has dark burnt bands "
                   "along the top and bottom, so use repeat-x.")
    add_tile("frames", "parchment-tile-mission", A("GarrMission_MissionParchment"),
             notes="Garrison mission parchment tile, 256 px.")
    add_tile("frames", "parchment-popup-fill", A("parchmentpopup-background"),
             notes="Centre of the parchment panel, 275 px.")

    # Surfaces (stretch, do not tile).
    add_piece("frames", "parchment-quest", A("questbg-parchment"), kind="surface",
              notes="Modern quest frame parchment (QuestBackgroundParchment), torn edges, 1x.")
    add_group("frames", [("parchment-quest-classic", F(530420))], kind="surface",
              notes="Classic QuestFrame/QuestBG (the old quest text page), trimmed from its 512 px file.")
    add_piece("frames", "parchment-card-wide", A("ui-frame-dragonflight-cardparchmentwider"), kind="surface",
              notes="Dragonflight wide card parchment, clean with burnt edges; good over a wide message panel.")
    add_piece("frames", "parchment-card", A("ui-frame-dragonflight-cardparchment"), kind="surface")
    add_piece("frames", "parchment-card-wide-neutral", A("ui-frame-neutral-cardparchmentwider"), kind="surface")
    add_three("frames", "parchment-scroll", A("Glues-AnnouncementPopup-Parchment-Top"),
              A("Glues-AnnouncementPopup-Parchment-Middle"), A("Glues-AnnouncementPopup-Parchment-Bottom"),
              vertical=True, under=True, notes="Wide parchment as a vertical three-slice (top, middle tile, "
                                   "bottom): grows to any height at 540 px width. Top and bottom fade into the "
                                   "middle, so the middle tile is baked in under them.")
    add_piece("frames", "questlog-background", A("questlog-main-background-2x"), kind="surface",
              notes="Modern quest log list background (very dark, a closed book), 2x.")
    add_piece("frames", "questlog-empty-background", A("questlog-empty-quest-background-2x"), kind="surface",
              notes="Modern quest log 'no quests' page: warm dark-brown leather with cobwebbed, vignetted "
                    "edges, 2x. A good sidebar surface.")
    add_piece("frames", "questlog-background-classic", A("questlogbackground"), kind="surface",
              notes="Quest map log background (QuestMapLogAtlas).")
    add_piece("frames", "quest-details-background", A("questdetailsbackgrounds"), kind="surface",
              notes="Quest map details page background.")
    add_piece("frames", "professions-background", A("professions-recipe-background"), kind="surface",
              notes="Professions recipe pane background: dark, vignetted; good for a dark log/console panel.")
    add_piece("frames", "auction-background", A("auctionhouse-background-index"), kind="surface",
              notes="Auction house list background.")
    add_piece("frames", "book-page", A("book-bg"), kind="surface", notes="ItemTextFrame/Book page.")
    add_piece("frames", "stationery", F(136859), kind="surface", notes="Stationery/StationeryTest1 (mail letter).")
    add_piece("frames", "stationery-illidari", F(136849), kind="surface", notes="Stationery/Stationery_ill1.")
    add_piece("frames", "chromie-parchment", A("chromietime-parchment"), kind="surface")


def build_controls():
    C = "controls"
    # Red panel buttons (BigRedThreeSliceButtonTemplate: Left 114, Center tile 64, Right 292; height 128).
    for kit, label in (("128-redbutton", "red-button"), ("128-goldredbutton", "gold-button")):
        for state, suf in (("", ""), ("-pressed", "-pressed"), ("-disabled", "-disabled")):
            add_three(C, f"{label}{suf}", A(f"{kit}-left{state}"), A(f"_{kit}-center{state}"),
                      A(f"{kit}-right{state}"),
                      notes="ThreeSliceButtonTemplate art: 128 px tall, the game draws it at about 22-30 px "
                            "(SharedButtonTemplate is 200x30), so it is roughly 4x art.")
        add_piece(C, f"{label}-highlight", A(f"{kit}-highlight"),
                  notes="Additive hover glow for the whole button; stretch over it.")

    # Close / maximise / minimise (RedButton2x).
    add_group(C, [("close-button", A("redbutton-exit-2x")), ("close-button-pressed", A("redbutton-exit-pressed-2x")),
                  ("close-button-disabled", A("redbutton-exit-disabled-2x")),
                  ("close-button-highlight", A("redbutton-highlight-2x"))],
              notes="UIPanelCloseButton art, 2x (18x19 logical).", trim=False)
    add_group(C, [("maximize-button", A("redbutton-expand-2x")), ("maximize-button-pressed", A("redbutton-expand-pressed-2x")),
                  ("minimize-button", A("redbutton-condense-2x")),
                  ("minimize-button-pressed", A("redbutton-condense-pressed-2x"))], trim=False,
              notes="Maximise/minimise buttons from the same sheet, 2x.")
    add_group(C, [("close-button-big", A("128-redbutton-exit")), ("close-button-big-pressed", A("128-redbutton-exit-pressed")),
                  ("close-button-big-highlight", A("128-redbutton-exit-highlight"))],
              notes="Big round red exit button (BigRedExitButtonTemplate), 128 px art.")

    # Expand / collapse.
    add_group(C, [("expand", A("questlog-icon-expand-2x")), ("collapse", A("questlog-icon-shrink-2x"))],
              notes="Modern quest log header +/- (2x).", trim=False)
    add_group(C, [("plus-classic", F(130838)), ("plus-classic-pressed", F(130836)),
                  ("plus-classic-highlight", ADD(F(130837))), ("minus-classic", F(130821)),
                  ("minus-classic-pressed", F(130820))], notes="Classic UI-PlusButton / UI-MinusButton.")
    add_group(C, [("questlog-toggle-show", A("questcollapse-show-up")), ("questlog-toggle-show-pressed", A("questcollapse-show-down")),
                  ("questlog-toggle-hide", A("questcollapse-hide-up")), ("questlog-toggle-hide-pressed", A("questcollapse-hide-down"))],
              notes="World map buttons that show/hide the quest log side pane (arrow plus '?').", trim=False)
    add_group(C, [("list-expand-right", A("options_listexpand_right")),
                  ("list-expand-right-expanded", A("options_listexpand_right_expanded"))], trim=False,
              notes="Settings list expand chevrons.")

    # Arrows.
    add_group(C, [("arrow-up", A("minimal-scrollbar-arrow-top")), ("arrow-up-hover", A("minimal-scrollbar-arrow-top-over")),
                  ("arrow-up-pressed", A("minimal-scrollbar-arrow-top-down")),
                  ("arrow-down", A("minimal-scrollbar-arrow-bottom")), ("arrow-down-hover", A("minimal-scrollbar-arrow-bottom-over")),
                  ("arrow-down-pressed", A("minimal-scrollbar-arrow-bottom-down"))], trim=False,
              notes="Minimal scrollbar arrows (gold), 1x.")
    add_group(C, [("arrow-left", A("common-dropdown-icon-back-2x")), ("arrow-right", A("common-dropdown-icon-next-2x")),
                  ("arrow-left-disabled", A("common-dropdown-icon-back-disabled-2x")),
                  ("arrow-right-disabled", A("common-dropdown-icon-next-disabled-2x"))], trim=False,
              notes="Dropdown back/next arrows, 2x.")

    # Checkbox.
    add_group(C, [("checkbox", A("checkbox-minimal")), ("checkmark", A("checkmark-minimal")),
                  ("checkmark-disabled", A("checkmark-minimal-disabled"))], trim=False,
              notes="Modern minimal checkbox and check mark (same box, overlay the mark).")
    add_group(C, [("checkbox-classic", F(130755)), ("checkbox-classic-pressed", F(130752)),
                  ("checkbox-classic-highlight", ADD(F(130753))), ("checkmark-classic", F(130751)),
                  ("checkmark-classic-disabled", F(130750))], notes="Classic UI-CheckBox set (gold check).")
    add_group(C, [("checkmark-yellow", A("common-dropdown-icon-checkmark-yellow-2x"))], trim=False,
              notes="Menu check mark, 2x.")

    # Radio.
    add_group(C, [("radio", A("common-radiobutton-circle")), ("radio-dot", A("common-radiobutton-dot"))], trim=False,
                  notes="Modern radio ring and dot (high-res; drawn at about 16-20 px).")
    rb = F(130843)
    w = rb.img.width // 4
    add_group(C, [(n, ADD(F(130843, (i * w, 0, w, rb.img.height))) if "highlight" in n
                   else F(130843, (i * w, 0, w, rb.img.height))) for i, n in
                  enumerate(("radio-classic", "radio-classic-checked", "radio-classic-highlight", "radio-classic-pressed"))],
              notes="Classic UI-RadioButton (one file, four 16 px states).")

    # Slider.
    add_piece(C, "slider-thumb", A("common-slider-thumb"), notes="Modern slider thumb (high-res).")
    add_piece(C, "slider-track", A("common-slider-track"), kind="surface",
              notes="Modern slider track, whole piece (high-res); stretch the middle.")
    add_three(C, "slider-minimal-track", A("minimal_sliderbar_left"), A("_minimal_sliderbar_middle"),
              A("minimal_sliderbar_right"), notes="Minimal slider track (settings).")
    add_piece(C, "slider-minimal-thumb", A("minimal_sliderbar_button"), notes="Minimal slider thumb.")
    add_group(C, [("slider-thumb-classic", F(130860))], notes="Classic UI-SliderBar-Button-Horizontal.")

    # Dropdown.
    add_group(C, [("dropdown", A("common-dropdown-b-button-2x")), ("dropdown-hover", A("common-dropdown-b-button-hover-2x")),
                  ("dropdown-pressed", A("common-dropdown-b-button-pressed-2x")),
                  ("dropdown-open", A("common-dropdown-b-button-open-2x")),
                  ("dropdown-disabled", A("common-dropdown-b-button-disabled-2x"))], trim=False,
              notes="Dropdown field (common-dropdown-b), 2x; stretch horizontally, keep the right end with the arrow.")
    add_group(C, [("dropdown-arrow-button", A("common-dropdown-a-button-2x")),
                  ("dropdown-arrow-button-hover", A("common-dropdown-a-button-hover-2x")),
                  ("dropdown-arrow-button-pressed", A("common-dropdown-a-button-pressed-2x")),
                  ("dropdown-arrow-button-open", A("common-dropdown-a-button-open-2x")),
                  ("dropdown-arrow-button-disabled", A("common-dropdown-a-button-disabled-2x"))], trim=False,
              notes="Square dropdown arrow button, 2x.")
    add_piece(C, "dropdown-menu-bg", A("common-dropdown-bg-2x"), kind="surface",
              notes="Dropdown menu background, 2x. Dark with soft edges; stretch it or slice about 24 px.")
    add_piece(C, "dropdown-textholder", A("common-dropdown-textholder-2x"), kind="surface",
              notes="Dropdown text holder, 2x.")

    # Search / edit boxes.
    add_three(C, "search-box", A("common-search-border-left"), A("common-search-border-middle"),
              A("common-search-border-right"), notes="Common search box border (left 16, middle tile, right 16), 1x.")
    add_piece(C, "search-icon", A("common-search-magnifyingglass"))
    add_piece(C, "search-clear", A("common-search-clearbutton"))
    cil = A("common-input-left")
    add_three(C, "input-box", cil, A("common-input-middle"), flip_h(cil),
              notes="Modern form input (CommonForms common-input-left/middle; right is the mirrored left). High-res.")
    add_three(C, "chat-edit-box", F(375507), F(389190), F(375508),
              notes="Classic chat edit box border (UI-ChatInputBorder-Left2/Mid2/Right2).")

    # Scrollbar (minimal, vertical).
    for st, suf in (("", ""), ("-over", "-hover"), ("-down", "-pressed")):
        mid, ok = shorten(A(f"minimal-scrollbar-thumb-middle{st}"), 1, 32, tol=40)
        add_three(C, f"scrollbar-thumb{suf}", A(f"minimal-scrollbar-thumb-top{st}"), mid,
                  A(f"minimal-scrollbar-thumb-bottom{st}"), vertical=True,
                  notes="Minimal scrollbar thumb (top cap, middle, bottom cap), 8 px wide. "
                        + ("The 715 px middle is a near-flat gradient (under 10% change end to end); "
                           "32 px were cut from its centre." if ok else "Middle is the full 715 px piece."))
    add_three(C, "scrollbar-track", A("minimal-scrollbar-track-top"), A("!minimal-scrollbar-track-middle"),
              A("minimal-scrollbar-track-bottom"), vertical=True, notes="Minimal scrollbar track.")

    # Tabs.
    add_three(C, "tab", A("uiframe-tab-left"), A("_uiframe-tab-center"), A("uiframe-tab-right"),
              notes="Bottom frame tab, inactive (UIFrameTabs), 1x.")
    add_three(C, "tab-active", A("uiframe-activetab-left"), A("_uiframe-activetab-center"),
              A("uiframe-activetab-right"), notes="Bottom frame tab, active (6 px taller), 1x.")
    add_three(C, "options-tab", A("options_tab_left"), A("options_tab_middle"), A("options_tab_right"),
              notes="Settings top tab, inactive.")
    add_three(C, "options-tab-active", A("options_tab_active_left"), A("options_tab_active_middle"),
              A("options_tab_active_right"), notes="Settings top tab, active.")
    for lab, (l, m_, r) in (("chat-tab", (374162, 374164, 374166)), ("chat-tab-selected", (374174, 374176, 374178)),
                            ("chat-tab-highlight", (374168, 374170, 374172))):
        k = (lambda q: q) if lab == "chat-tab" else ADD
        add_three(C, lab, k(F(l)), k(F(m_)), k(F(r)),
                  notes="Classic ChatFrameTab pieces (still used by the modern chat frame)."
                        + ("" if lab == "chat-tab" else " Additive glow in the game; black keyed to alpha here."))

    # Highlights and list bars.
    add_piece(C, "list-active", A("options_list_active"), notes="Settings list selected bar.")
    add_piece(C, "list-hover", A("options_list_hover"), notes="Settings list hover bar.")
    add_piece(C, "recipe-active", A("professions_recipe_active"), notes="Professions list selected bar.")
    add_piece(C, "recipe-hover", A("professions_recipe_hover"), notes="Professions list hover bar.")
    add_piece(C, "quest-glow", A("questlog-quest-glow-yellow-2x"), notes="Modern quest log selected quest glow, 2x.")
    add_piece(C, "quest-header-glow", A("questlog-header-glow-yellow-2x"), notes="Quest log header hover glow, 2x.")
    add_piece(C, "campaign-header-glow", A("campaignheader_selectedglow"))
    add_group(C, [("quest-highlight-classic", ADD(F(136809)))], notes="Classic UI-QuestLogTitleHighlight: a white "
              "additive bar the game tints; black keyed to alpha here.")
    add_group(C, [("quest-title-highlight-classic", ADD(F(136810)))], notes="Classic UI-QuestTitleHighlight "
              "(gold, additive in the game; black keyed to alpha here).")
    add_three(C, "recipe-header", A("professions-recipe-header-left"), A("professions-recipe-header-middle"),
              A("professions-recipe-header-right"), notes="Professions list category header bar.")

    # Dividers and ornaments.
    add_piece(C, "divider-options", A("options_horizontaldivider"), notes="Settings 1 px gold divider.")
    add_piece(C, "divider-questlog", A("questlog-frame-devider-2x"), notes="Modern quest log divider, 2x.")
    add_piece(C, "divider-quest-map", A("questlog_divider"), notes="Quest map log zone divider.")
    add_group(C, [("divider-dialog-classic", F(131074))], notes="Classic UI-DialogBox-Divider.")
    add_group(C, [("divider-quest-classic", F(136783))], notes="Classic QuestFrame UI-HorizontalBreak.")
    add_piece(C, "divider-line", A("Glues-AnnouncementPopup-Line"))
    add_piece(C, "filigree-questlog", A("questlog-frame-filigree-2x"), notes="Small gold filigree, 2x.")
    add_piece(C, "book-line", A("book-line"), notes="Book page rule line.")


# ---------------------------------------------------------------- contact sheets

def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def checker(w, h, a=(28, 28, 32, 255), b=(44, 44, 50, 255), s=8):
    im = Image.new("RGBA", (w, h), a)
    d = ImageDraw.Draw(im)
    for y in range(0, h, s):
        for x in range((y // s) % 2 * s, w, 2 * s):
            d.rectangle((x, y, x + s - 1, y + s - 1), fill=b)
    return im


def render_nine(img, sl, W, H, scale, fill_center):
    """Draw a nine-slice into W x H like CSS border-image (round), at logical size."""
    f = 1.0 / scale
    t, r, b, l = (sl[k] * f for k in ("top", "right", "bottom", "left"))
    k = min(1.0, H / (t + b) if t + b else 1, W / (l + r) if l + r else 1)
    f *= k
    t, r, b, l = (round(sl[k2] * f) for k2 in ("top", "right", "bottom", "left"))
    iw, ih = img.size
    T, R, B, L = sl["top"], sl["right"], sl["bottom"], sl["left"]
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    def part(box, size):
        p = img.crop(box)
        return p.resize((max(1, size[0]), max(1, size[1])), Image.LANCZOS) if p.width and p.height else None

    def tile_strip(box, dest, horizontal):
        x0, y0, x1, y1 = dest
        if x1 <= x0 or y1 <= y0:
            return
        src = img.crop(box)
        if src.width == 0 or src.height == 0:
            return
        # CSS 'round': a whole number of tiles, the strip scaled once to fit exactly (no gaps).
        if horizontal:
            th = y1 - y0
            tw = src.width * th / src.height if src.height else 0
            n = max(1, round((x1 - x0) / tw)) if tw else 1
            strip = Image.new("RGBA", (src.width * n, src.height))
            for i in range(n):
                strip.paste(src, (i * src.width, 0))
            out.alpha_composite(strip.resize((x1 - x0, th), Image.BILINEAR), (x0, y0))
        else:
            tw = x1 - x0
            th = src.height * tw / src.width if src.width else 0
            n = max(1, round((y1 - y0) / th)) if th else 1
            strip = Image.new("RGBA", (src.width, src.height * n))
            for i in range(n):
                strip.paste(src, (0, i * src.height))
            out.alpha_composite(strip.resize((tw, y1 - y0), Image.BILINEAR), (x0, y0))

    if fill_center:
        cb = (L, T, iw - R, ih - T if False else ih - B)
        src = img.crop(cb)
        if src.width and src.height:
            out.alpha_composite(src.resize((max(1, W - l - r), max(1, H - t - b)), Image.LANCZOS), (l, t))
    tile_strip((L, 0, iw - R, T), (l, 0, W - r, t), True)
    tile_strip((L, ih - B, iw - R, ih), (l, H - b, W - r, H), True)
    tile_strip((0, T, L, ih - B), (0, t, l, H - b), False)
    tile_strip((iw - R, T, iw, ih - B), (W - r, t, W, H - b), False)
    for box, size, pos in (((0, 0, L, T), (l, t), (0, 0)), ((iw - R, 0, iw, T), (r, t), (W - r, 0)),
                           ((0, ih - B, L, ih), (l, b), (0, H - b)), ((iw - R, ih - B, iw, ih), (r, b), (W - r, H - b))):
        if size[0] > 0 and size[1] > 0 and box[2] > box[0] and box[3] > box[1]:
            out.alpha_composite(part(box, size), pos)
    return out


def build_sheets(entries, prefix, maxw=2400):
    """Shelf-pack each entry (grey cell + checker cell + previews) into sheets."""
    F14, F12 = font(14), font(12)
    GREY = (128, 128, 128, 255)
    pad = 10
    blocks = []
    for e in entries:
        img = e["img"]
        views = [img]
        if e["kind"] == "nineslice":
            views.append(render_nine(img, e["slice"], 400, 240, e["scale"], "fill" in e["notes"] and "'fill'" in e["notes"]))
        elif e["kind"] == "threeslice":
            sl = e["slice"]
            if sl["left"] or sl["right"]:
                hgt = img.height / e["scale"]
                views.append(render_nine(img, {"top": 0, "bottom": 0, "left": sl["left"], "right": sl["right"]},
                                         400, max(1, round(hgt)), e["scale"], True))
            else:
                wid = img.width / e["scale"]
                views.append(render_nine(img, {"top": sl["top"], "bottom": sl["bottom"], "left": 0, "right": 0},
                                         max(1, round(wid)), 300, e["scale"], True))
        elif e["kind"] == "tile":
            tw, th = img.size
            nx = 2 if tw * 2 <= 640 else 1
            ny = 2 if th * 2 <= 640 else 1
            if nx * ny > 1:
                rep = Image.new("RGBA", (tw * nx, th * ny))
                for yy in range(ny):
                    for xx in range(nx):
                        rep.paste(img, (xx * tw, yy * th))
                views.append(rep)
        cells = []
        for v in views:
            g = Image.new("RGBA", v.size, GREY)
            g.alpha_composite(v)
            k = checker(*v.size)
            k.alpha_composite(v)
            cells += [g, k]
        cw = sum(c.width for c in cells) + pad * (len(cells) - 1)
        if cw > maxw - 2 * pad:  # stack grey/checker vertically when too wide
            rows = [cells[i:i + 2] for i in range(0, len(cells), 2)]
            bw = max(sum(c.width for c in r) + pad for r in rows)
            bh = sum(max(c.height for c in r) + pad for r in rows)
            layout = []
            y = 0
            for r in rows:
                x = 0
                for c in r:
                    layout.append((c, x, y))
                    x += c.width + pad
                y += max(c.height for c in r) + pad
        else:
            bw = cw
            bh = max(c.height for c in cells)
            layout = []
            x = 0
            for c in cells:
                layout.append((c, x, 0))
                x += c.width + pad
        label = f"{e['name']}  {img.width}x{img.height}  {e['kind']}" + (f"  x{e['scale']}" if e["scale"] != 1 else "")
        if "slice" in e:
            s = e["slice"]
            label += f"  slice {s['top']},{s['right']},{s['bottom']},{s['left']}"
        if e.get("seamless") is not None:
            label += "  seamless" if e["seamless"] else "  SEAM"
        lw = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(label, font=F14)) + 4
        bw = max(bw, lw)
        blocks.append((label, layout, min(bw, maxw - 2 * pad), bh + 20))

    sheets = []
    cur = []
    x = y = pad
    rowh = 0
    maxh = 3000
    placed = []
    for label, layout, bw, bh in blocks:
        if x + bw > maxw - pad:
            x = pad
            y += rowh + pad * 2
            rowh = 0
        if y + bh > maxh and placed:
            sheets.append((placed, y + rowh + pad))
            placed = []
            x = y = pad
            rowh = 0
        placed.append((label, layout, x, y))
        x += bw + pad * 3
        rowh = max(rowh, bh)
    if placed:
        sheets.append((placed, y + rowh + pad))
    files = []
    for i, (placed, h) in enumerate(sheets, 1):
        im = Image.new("RGBA", (maxw, h + pad), (60, 60, 64, 255))
        d = ImageDraw.Draw(im)
        for label, layout, bx, by in placed:
            d.text((bx, by), label, fill=(255, 220, 120, 255), font=F14)
            for c, cx, cy in layout:
                im.alpha_composite(c, (bx + cx, by + 20 + cy))
        p = SHEETS / f"{prefix}-{i}.png"
        files.append(p)
        im.convert("RGB").save(p, optimize=True)
    return files


# ---------------------------------------------------------------- main

def main():
    load_tables()
    fetch(SOURCE_URL, RAW / "src" / "NineSliceLayouts.lua")  # kept for reference (offsets used above)
    build_frames()
    build_fills()
    build_controls()

    for d in (OUT_FRAMES, OUT_CONTROLS):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    SHEETS.mkdir(parents=True, exist_ok=True)
    for old in SHEETS.glob("frames-*.png"):
        old.unlink()

    names = set()
    manifests = {"frames": [], "controls": []}
    for e in ENTRIES:
        if e["name"] in names:
            raise SystemExit("duplicate name " + e["name"])
        names.add(e["name"])
        img = defringe(e["img"])
        e["img"] = img
        out = (OUT_FRAMES if e["cat"] == "frames" else OUT_CONTROLS) / f"{e['name']}.png"
        img.save(out, optimize=True)
        rec = {"name": e["name"], "file": str(out.relative_to(ROOT)), "w": img.width, "h": img.height,
               "source": e["source"], "kind": e["kind"]}
        if "slice" in e:
            rec["slice"] = e["slice"]
        if "outset" in e:
            rec["outset"] = e["outset"]
        rec["scale"] = e["scale"]
        if "seamless" in e:
            rec["seamless"] = e["seamless"]
        rec["notes"] = e["notes"]
        manifests[e["cat"]].append(rec)
    for cat, recs in manifests.items():
        (MANIFEST_DIR / f"{cat}.json").write_text(json.dumps(recs, indent=2) + "\n")

    nine = [e for e in ENTRIES if e["cat"] == "frames" and e["kind"] in ("nineslice", "threeslice")
            or (e["cat"] == "frames" and e["kind"] == "sprite")]
    fills = [e for e in ENTRIES if e["cat"] == "frames" and e not in nine]
    ctrls = [e for e in ENTRIES if e["cat"] == "controls"]
    files = []
    n = 0
    for group in (nine, fills, ctrls):
        tmp = build_sheets(group, "frames-tmp")
        for p in tmp:
            n += 1
            dest = SHEETS / f"frames-{n}.png"
            p.rename(dest)
            files.append(dest)
    log(f"{len(manifests['frames'])} frame sprites, {len(manifests['controls'])} control sprites")
    for f in files:
        log("sheet", f)


if __name__ == "__main__":
    main()
