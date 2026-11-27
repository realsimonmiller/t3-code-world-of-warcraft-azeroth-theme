#!/usr/bin/env python3
"""Cut the classic (1.12, "vanilla") window frames, fills and controls from the person's upload.

    uv run --with pillow python -I tools/cut-vanilla-frames.py

Reads   assets/raw/vanilla/png/Interface/**.png   (the textures, already converted)
        assets/raw/vanilla/raw/Interface/**.blp   (only for the cursors, whose PNGs lost their alpha)
Writes  assets/sprites/vframes/*.png, assets/sprites/vcontrols/*.png,
        assets/manifest/vframes.json, assets/manifest/vcontrols.json,
        docs/contact-sheets/vanilla-frames-*.png

Idempotent: both sprite folders and the sheets are rebuilt from scratch on every run.

Rules this script keeps (see the brief in the manifest notes):
- Pixels are copied, never resampled: every sprite is native 1.12 size, `scale` 1.
- Cuts follow FrameXML: backdrop edge files are eight equal segments (left, right, top, bottom,
  TL, TR, BL, BR; top and bottom are stored as columns and drawn rotated 90 degrees clockwise),
  textures are cut with the TexCoords of the template that uses them.
- Nine-slices are meant for `border-image-repeat: repeat` at pixel-exact 2x. Each repeatable
  edge segment is chosen (within the art's safe range) so it wraps onto itself with the
  smallest seam; the manifest says per edge whether it is flat enough to `stretch`.
- Additive textures (alphaMode="ADD") are saved as they are ("blend": "add") and again as
  <name>-alpha.png for normal blending: colour premultiplied by the texture's alpha, alpha =
  the brightest channel, colour un-premultiplied. On black that is pixel-identical to ADD.
- The upload is data. Nothing in it is executed; the BLP reader below only parses bytes.
"""
import json
import os
import shutil
import struct
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VAN = os.path.join(ROOT, "assets", "raw", "vanilla")
PNG_ROOT = os.path.join(VAN, "png")
RAW_ROOT = os.path.join(VAN, "raw")
OUT = {g: os.path.join(ROOT, "assets", "sprites", g) for g in ("vframes", "vcontrols")}
MAN = {g: os.path.join(ROOT, "assets", "manifest", g + ".json") for g in OUT}
SHEETS = os.path.join(ROOT, "docs", "contact-sheets")

entries = {g: [] for g in OUT}
images = {}  # "group/name" -> Image (for the sheets)
proofs = []  # (key, img, slice, [(w, h, mode)])

# --------------------------------------------------------------------------------------------
# Finding and reading textures (paths in the XML are case-insensitive, the disk is not)

def _index(root):
    idx = {}
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            p = os.path.join(dp, f)
            idx[os.path.relpath(p, root).replace(os.sep, "/").lower()] = p
    return idx

PNG_IDX = _index(PNG_ROOT)
RAW_IDX = _index(RAW_ROOT)


def norm(path):
    """'Interface\\Buttons\\UI-Panel-Button-Up' -> 'Interface/Buttons/UI-Panel-Button-Up'."""
    p = path.replace("\\", "/")
    if not p.lower().startswith("interface/"):
        p = "Interface/" + p
    for ext in (".png", ".blp", ".PNG", ".BLP"):
        if p.endswith(ext):
            p = p[: -len(ext)]
    return p


def decode_blp_palette(data):
    """BLP2 with a 256-colour palette and 1, 4 or 8 bit alpha (the 1.12 cursors). Mip 0 only."""
    if data[:4] != b"BLP2":
        raise ValueError("not BLP2")
    enc, adepth, _atype, _mips = data[8], data[9], data[10], data[11]
    w, h = struct.unpack_from("<II", data, 12)
    off0 = struct.unpack_from("<I", data, 20)[0]
    size0 = struct.unpack_from("<I", data, 84)[0]
    if enc != 1:
        raise ValueError("not a palette BLP")
    pal = [struct.unpack_from("<BBBB", data, 148 + 4 * i) for i in range(256)]  # B G R A
    n = w * h
    bits = (size0 - n) * 8 // n  # trust the stored size over the header byte
    idx = data[off0:off0 + n]
    al = data[off0 + n:off0 + size0]
    px = []
    for i in range(n):
        b, g, r, _ = pal[idx[i]]
        if bits == 0:
            a = 255
        elif bits == 1:
            a = 255 if (al[i >> 3] >> (i & 7)) & 1 else 0
        elif bits == 4:
            v = (al[i >> 1] >> (4 * (i & 1))) & 15
            a = v * 17
        else:
            a = al[i]
        px.append((r, g, b, a))
    im = Image.new("RGBA", (w, h))
    im.putdata(px)
    return im, {"blp_alpha_bits": bits, "blp_header_alpha_depth": adepth}


def tex(path):
    """RGBA image of a texture path from the XML."""
    p = norm(path)
    q = PNG_IDX.get((p + ".png").lower())
    if q is None:
        sys.exit(f"missing texture {p}")
    im = Image.open(q).convert("RGBA")
    if im.getchannel("A").getextrema() == (0, 0):
        # The PNG conversion dropped this texture's alpha: read the BLP ourselves.
        raw = RAW_IDX.get((p + ".blp").lower())
        if raw:
            with open(raw, "rb") as fh:
                im2, _info = decode_blp_palette(fh.read())
            if im2.size == im.size:
                return im2
    return im


def tc(img, l, r, t, b):
    """Crop by TexCoords (fractions of the file)."""
    w, h = img.size
    return img.crop((round(l * w), round(t * h), round(r * w), round(b * h)))


def blp_path(path):
    return norm(path) + ".blp"


# --------------------------------------------------------------------------------------------
# Measuring

def premul(img):
    """Premultiplied RGB (alpha folded in) so transparent pixels count as nothing."""
    rgb = img.convert("RGB")
    a = img.getchannel("A")
    black = Image.new("RGB", img.size, (0, 0, 0))
    return Image.composite(rgb, black, a)


def _cols(img):
    """Columns of a premultiplied image as flat lists, for the seam search."""
    p = premul(img)
    w, h = p.size
    data = p.tobytes()
    cols = []
    for x in range(w):
        col = []
        for y in range(h):
            i = 3 * (y * w + x)
            col.extend(data[i:i + 3])
        cols.append(col)
    return cols


def _cdiff(a, b):
    return sum(abs(i - j) for i, j in zip(a, b)) / max(1, len(a))


def seam_ratio(img):
    """Wrap-around step divided by the typical neighbour step, along x and along y."""
    p = premul(img)
    w, h = p.size

    def ratio(a1, a2, b1, b2):
        wrap = sum(ImageStat.Stat(ImageChops.difference(a1, a2)).mean) / 3
        typ = sum(ImageStat.Stat(ImageChops.difference(b1, b2)).mean) / 3
        if typ < 0.02:
            return 1.0 if wrap < 0.02 else 99.0
        return round(wrap / typ, 2)

    rx = ratio(p.crop((w - 1, 0, w, h)), p.crop((0, 0, 1, h)), p.crop((0, 0, w - 1, h)), p.crop((1, 0, w, h))) if w > 1 else 1.0
    ry = ratio(p.crop((0, h - 1, w, h)), p.crop((0, 0, w, 1)), p.crop((0, 0, w, h - 1)), p.crop((0, 1, w, h))) if h > 1 else 1.0
    return rx, ry


def flatness(img, axis):
    """How flat a strip is along `axis` ('x' = along its width): mean step along that axis
    divided by the mean step across. Measured as the mean step along that axis over the opaque pixels."""
    p = premul(img)
    w, h = p.size
    if w < 2 or h < 2:
        return 0.0
    sx = sum(ImageStat.Stat(ImageChops.difference(p.crop((0, 0, w - 1, h)), p.crop((1, 0, w, h)))).mean) / 3
    sy = sum(ImageStat.Stat(ImageChops.difference(p.crop((0, 0, w, h - 1)), p.crop((0, 1, w, h)))).mean) / 3
    # Mean step along the stretch direction, over the opaque part only (0-255). Under about 2.5 a
    # stretch at 2x shows no streaks; stone noise runs 6 and more.
    along = sx if axis == "x" else sy
    cover = ImageStat.Stat(img.getchannel("A")).mean[0] / 255
    return round(along / max(cover, 0.05), 2)


def best_period(img, axis, lo_range, hi_range, band=None):
    """Pick [a, b) along `axis` with a in lo_range, b in hi_range so the segment wraps onto itself
    with the smallest seam. `band` limits the other axis to these (start, end) spans."""
    if axis == "y":
        img = img.transpose(Image.Transpose.TRANSPOSE)
    w, h = img.size
    spans = band or [(0, h)]
    sub = Image.new("RGBA", (w, sum(e - s for s, e in spans)))
    y = 0
    for s, e in spans:
        sub.paste(img.crop((0, s, w, e)), (0, y))
        y += e - s
    cols = _cols(sub)
    step = [_cdiff(cols[i], cols[i + 1]) for i in range(w - 1)]
    pre = [0.0]
    for s in step:
        pre.append(pre[-1] + s)
    best = None
    for a in lo_range:
        for b in hi_range:
            if b - a < 4:
                continue
            wrap = _cdiff(cols[b - 1], cols[a])
            typ = (pre[b - 1] - pre[a]) / max(1, b - 1 - a)
            r = wrap / typ if typ > 0.5 else (0.0 if wrap < 0.5 else 99.0)
            # prefer longer segments a little: fewer junctions when repeated
            score = r - 0.0004 * (b - a)
            if best is None or score < best[0]:
                best = (score, a, b, round(r, 2))
    return best[1], best[2], best[3]


def alpha_bbox(img):
    return img.getchannel("A").getbbox()


def to_alpha(img):
    """Additive texture -> normal-blend texture that looks the same on black."""
    w, h = img.size
    out = Image.new("RGBA", (w, h))
    src = img.load()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            r, g, b = r * a // 255, g * a // 255, b * a // 255
            m = max(r, g, b)
            if m == 0:
                dst[x, y] = (0, 0, 0, 0)
            else:
                dst[x, y] = (min(255, r * 255 // m), min(255, g * 255 // m), min(255, b * 255 // m), m)
    return out


# --------------------------------------------------------------------------------------------
# Recording sprites

def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, "/")


def save(group, name, img, kind="sprite", source=None, notes="", slice_=None, blend=None,
         seamless=None, extra=None, sheet=1, alpha_twin=True):
    assert name == name.lower() and " " not in name, name
    key = f"{group}/{name}"
    assert key not in images, f"duplicate {key}"
    path = os.path.join(OUT[group], name + ".png")
    img.save(path, optimize=True)
    e = {"name": name, "file": rel(path), "w": img.width, "h": img.height, "source": source or {}, "kind": kind}
    if slice_:
        e["slice"] = slice_
    e["scale"] = 1
    if seamless is not None:
        e["seamless"] = seamless
    if blend:
        e["blend"] = blend
    if extra:
        e.update(extra)
    e["notes"] = notes
    entries[group].append(e)
    images[key] = (img, sheet, kind, slice_)
    if blend == "add" and alpha_twin:
        save(group, name + "-alpha", to_alpha(img), kind=kind, source=source, slice_=slice_,
             notes="Normal-blend twin of the additive " + name + ": alpha = brightest channel of the premultiplied colour, colour un-premultiplied. Pixel-identical to ADD on black.",
             extra={"from": name}, sheet=sheet)
    return e


JUDGED = {"parchment-tile": True, "stone-tile": True, "marble-tile": True, "char-dark-tile": True, "marble-dark-tile": True,
          "parchment-tile-small": False, "bronze-tile": False, "silver-tile": False, "dark-tile": False}


def tile_entry(group, name, img, source, notes, sheet=1, judged=None):
    judged = JUDGED.get(name, judged)
    rx, ry = seam_ratio(img)
    ok = rx <= 1.6 and ry <= 1.6
    n = f"{notes} Seam check (wrap step / typical step) x={rx}, y={ry}: {'tiles seamlessly' if ok else 'visible seam when tiled'}."
    if judged is not None:
        ok = judged
        n += " Judged by eye on the contact sheet: " + ("seamless." if ok else "not seamless.")
    return save(group, name, img, kind="tile" if ok else "surface", source=source, notes=n, seamless=ok, sheet=sheet)


# --------------------------------------------------------------------------------------------
# Backdrops (the 1.12 resizable border: edge file of eight segments + background tile)

def backdrop_nine(edge_path):
    E = tex(edge_path)
    e = E.height
    assert E.width == 8 * e, (edge_path, E.size)
    seg = [E.crop((i * e, 0, (i + 1) * e, e)) for i in range(8)]
    cw = Image.Transpose.ROTATE_270  # 90 degrees clockwise
    out = Image.new("RGBA", (3 * e, 3 * e))
    out.paste(seg[4], (0, 0))
    out.paste(seg[5], (2 * e, 0))
    out.paste(seg[6], (0, 2 * e))
    out.paste(seg[7], (2 * e, 2 * e))
    out.paste(seg[2].transpose(cw), (e, 0))
    out.paste(seg[3].transpose(cw), (e, 2 * e))
    out.paste(seg[0], (0, e))
    out.paste(seg[1], (2 * e, e))
    return out, e


def backdrop(name, edge_path, bg_path, insets, xml, edge_size, notes, bg_tint=None, filled=True, group="vframes", sheet=1):
    nine, e = backdrop_nine(edge_path)
    sl = {"top": e, "right": e, "bottom": e, "left": e}
    ins = dict(zip(("left", "right", "top", "bottom"), insets)) if insets else None
    src = {"path": blp_path(edge_path), "xml": xml, "layout": "edgeFile: 8 segments of %dx%d (L, R, T, B, TL, TR, BL, BR); T and B rotated 90 degrees clockwise" % (e, e),
           "edgeSize": edge_size}
    if bg_path:
        src["bgFile"] = blp_path(bg_path)
    if ins:
        src["insets"] = ins
    stretch = {k: flatness(nine.crop(box), ax) <= 2.5 for k, box, ax in (
        ("top", (e, 0, 2 * e, e), "x"), ("bottom", (e, 2 * e, 2 * e, 3 * e), "x"),
        ("left", (0, e, e, 2 * e), "y"), ("right", (2 * e, e, 3 * e, 2 * e), "y"))}
    n = (f"{notes} 1.12 backdrop assembled into one nine-slice: slices {e} on every side (= the edge file's segment size). "
         f"Centre transparent; the game tiles the background inside the insets ({ins}) under the border. "
         f"Edges repeat cleanly at {e} px.")
    save(group, name, nine, kind="nineslice", source=src, slice_=sl, notes=n,
         extra={"repeat": "repeat", "stretchable": stretch, "bgInset": ins} if ins else {"repeat": "repeat", "stretchable": stretch}, sheet=sheet)
    proofs.append((f"{group}/{name}", nine, sl, [(200, 110, "repeat"), (90, 160, "repeat")]))
    if bg_path:
        bg = tex(bg_path)
        stat = ImageStat.Stat(bg)
        flat = all(lo == hi for lo, hi in stat.extrema)
        cnote = f" Flat colour rgba{tuple(round(v) for v in stat.mean)}: a CSS colour does the same job." if flat else ""
        tile_entry(group, name + "-bg", bg, {"path": blp_path(bg_path), "xml": xml}, f"Background tile of {name} (tile=true).{cnote}", sheet=sheet)
        if bg_tint:
            tinted = Image.new("RGBA", bg.size)
            tp = tinted.load()
            bp = bg.load()
            for y in range(bg.height):
                for x in range(bg.width):
                    r, g, b, a = bp[x, y]
                    tp[x, y] = (round(r * bg_tint[0]), round(g * bg_tint[1]), round(b * bg_tint[2]), a)
            stat = ImageStat.Stat(tinted)
            tile_entry(group, name + "-bg-tinted", tinted, {"path": blp_path(bg_path), "xml": xml, "vertexColor": bg_tint},
                       f"{name}-bg multiplied by the colour the game sets with SetBackdropColor{tuple(bg_tint)} (what the player sees). "
                       f"Flat rgba{tuple(round(v) for v in stat.mean)}.", sheet=sheet)
            bg = tinted
        if filled and ins:
            f = Image.new("RGBA", nine.size)
            x0, y0 = ins["left"], ins["top"]
            x1, y1 = nine.width - ins["right"], nine.height - ins["bottom"]
            for yy in range(y0, y1, bg.height):
                for xx in range(x0, x1, bg.width):
                    f.paste(bg.crop((0, 0, min(bg.width, x1 - xx), min(bg.height, y1 - yy))), (xx, yy))
            f.alpha_composite(nine)
            save(group, name + "-filled", f, kind="nineslice", source=dict(src, composed="background tile under the border inside the insets"), slice_=sl,
                 notes=f"{name} with its background{' (tinted as in game)' if bg_tint else ''} already under it inside the insets, as the game draws it. Use with `border-image … fill`.",
                 extra={"repeat": "repeat", "stretchable": stretch}, sheet=sheet)
            proofs.append((f"{group}/{name}-filled", f, sl, [(200, 110, "repeat"), (90, 160, "repeat")]))


# --------------------------------------------------------------------------------------------
# Windows

def compose(size, layers):
    """layers: (path, x, y[, w, h[, texcoords]]). Pixels are pasted, never resized: a layer whose
    XML size differs from its file is cropped (TexCoords) to that size."""
    c = Image.new("RGBA", size)
    srcs = []
    for L in layers:
        path, x, y = L[:3]
        im = tex(path)
        coords = L[5] if len(L) > 5 else None
        if coords:
            im = tc(im, *coords)
        if len(L) > 3 and L[3]:
            w, h = L[3], L[4]
            if (w, h) != im.size:
                im = im.crop((0, 0, w, h))  # only ever smaller here (checked below)
                assert im.size == (w, h), (path, im.size, w, h)
        c.alpha_composite(im, (x, y))
        s = {"path": blp_path(path), "at": [x, y], "size": list(im.size)}
        if coords:
            s["texcoords"] = list(coords)
        srcs.append(s)
    return c, srcs


def quad(prefix, names, folder_tr=None, size=(384, 512), sizes=((256, 256), (128, 256), (256, 256), (128, 256))):
    tl, tr, bl, br = [n if "\\" in n or "/" in n else prefix + n for n in names]
    (w0, h0), (w1, _), (_, h2), _ = sizes
    return [(tl, 0, 0), (tr, w0, 0), (bl, 0, h0), (br, w0, h0)]


def window(name, size, layers, xml, notes, frame=None, parts=None, sheet=2, whole_from=None):
    """Save the whole window (cropped to its visible bounds), its frame-only nine-slice and parts.
    frame = dict(clear=[(x0, y0, x1, y1), ...], x0=range, x1=range, y0=range, y1=range) in canvas px."""
    canvas, srcs = compose(size, layers)
    if whole_from is not None:
        canvas = whole_from
    bx0, by0, bx1, by1 = alpha_bbox(canvas)
    whole = canvas.crop((bx0, by0, bx1, by1))
    src = {"xml": xml, "layers": srcs, "crop": [bx0, by0, bx1 - bx0, by1 - by0]}
    save("vframes", name, whole, kind="sprite", source=src, sheet=sheet,
         notes=f"{notes} Whole window at native size, cropped to its visible bounds (canvas {size[0]}x{size[1]} from x {bx0}, y {by0}).")
    if parts:
        for pname, (x0, y0, x1, y1), pnote in parts:
            piece = canvas.crop((x0, y0, x1, y1))
            pb = alpha_bbox(piece)
            save("vframes", f"{name}-{pname}", piece, kind="sprite", sheet=sheet + 1,
                 source={"xml": xml, "from": name, "rect": [x0, y0, x1 - x0, y1 - y0]}, notes=pnote)
    if frame:
        fr = canvas.copy()
        for (cx0, cy0, cx1, cy1) in frame.get("clear", []):
            fr.paste(Image.new("RGBA", (cx1 - cx0, cy1 - cy0)), (cx0, cy0))
        fr = fr.crop((bx0, by0, bx1, by1))
        W, H = fr.size
        sh = lambda r: [v - bx0 for v in r]
        sv = lambda r: [v - by0 for v in r]
        ylo, yhi = sv(frame["y0"]), sv(frame["y1"])
        xlo, xhi = sh(frame["x0"]), sh(frame["x1"])
        # choose x first on the top and bottom bands, then y on the left and right bands
        a, b, rx = best_period(fr, "x", xlo, xhi, band=[(0, min(ylo)), (max(yhi), H)])
        c, d, ry = best_period(fr, "y", ylo, yhi, band=[(0, a), (b, W)])
        sl = {"top": c, "right": W - b, "bottom": H - d, "left": a}
        edges = {"top": fr.crop((a, 0, b, c)), "bottom": fr.crop((a, d, b, H)), "left": fr.crop((0, c, a, d)), "right": fr.crop((b, c, W, d))}
        seams = {k: seam_ratio(v)[0 if k in ("top", "bottom") else 1] for k, v in edges.items()}
        stretch = {k: flatness(v, "x" if k in ("top", "bottom") else "y") <= 2.5 for k, v in edges.items()}
        n = (f"Frame of {name} as a nine-slice, interior cleared to transparent (put a fill behind it). "
             f"Slices t{sl['top']} r{sl['right']} b{sl['bottom']} l{sl['left']}: the corners keep the portrait ring, title bar ends, close socket and bottom corners whole. "
             f"Edge segments were picked inside the art's safe range so each wraps onto itself: seam (wrap step / typical step) "
             + ", ".join(f"{k} {v}" for k, v in seams.items())
             + ". Under about 1.6 the repeat is invisible. Use `border-image-repeat: repeat`; with CSS's centred tiling the joint between a corner and the first partial tile falls at any phase, so noisy stone may show a faint joint there. "
             + frame.get("notes", ""))
        save("vframes", f"{name}-frame", fr, kind="nineslice", slice_=sl, sheet=sheet + 2,
             source=dict(src, cleared=[list(r) for r in frame.get("clear", [])]), notes=n,
             extra={"repeat": "repeat", "stretchable": stretch, "seam": seams, "fill": frame.get("fill"), "content": frame.get("content")})
        proofs.append((f"vframes/{name}-frame", fr, sl, [(260, 900, "repeat"), (760, 420, "repeat")]))
    return canvas


# --------------------------------------------------------------------------------------------

def clean():
    for g, d in OUT.items():
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)
    os.makedirs(SHEETS, exist_ok=True)
    for f in os.listdir(SHEETS):
        if f.startswith("vanilla-frames-") and f.endswith(".png"):
            os.remove(os.path.join(SHEETS, f))


def cut_backdrops():
    I = "Interface\\"
    backdrop("dialog", I + "DialogFrame\\UI-DialogBox-Border", I + "DialogFrame\\UI-DialogBox-Background", (11, 12, 12, 11),
             "FrameXML/StaticPopup.xml:35 (and 21 other <Backdrop>s)", 32, "The grey dialog box (StaticPopup, game menu, options).")
    backdrop("dialog-gold", I + "DialogFrame\\UI-DialogBox-Gold-Border", I + "DialogFrame\\UI-DialogBox-Gold-Background", (11, 12, 12, 11),
             "FrameXML/LootFrame.lua:264 (SetBackdrop for group loot)", 32, "The gold dialog box (group loot roll).")
    backdrop("tooltip", I + "Tooltips\\UI-Tooltip-Border", I + "Tooltips\\UI-Tooltip-Background", (5, 5, 5, 5),
             "FrameXML/GameTooltip.xml:41; colours GameTooltip.lua:3-4", 16, "The game tooltip (also dropdown lists, party frames, options boxes).",
             bg_tint=(0.09, 0.09, 0.19))
    backdrop("chat-bubble", I + "Tooltips\\ChatBubble-Backdrop", I + "Tooltips\\ChatBubble-Background", (32, 32, 32, 32),
             "no XML: chat bubbles are drawn by the client, insets not stated. The edge segments carry their own dark fill behind the rim, so the background only covers the centre cell (insets = 32)", 32,
             "Chat bubble (the tail is vframes/chat-bubble-tail).")
    tail = tex(I + "Tooltips\\ChatBubble-Tail")
    save("vframes", "chat-bubble-tail", tail, source={"path": blp_path(I + "Tooltips\\ChatBubble-Tail"), "xml": "client"},
         notes="Chat bubble tail, hangs under the bubble's bottom edge (left third in game).", sheet=1)
    backdrop("quest-text", I + "QuestFrame\\UI-TextBackground-Backdrop", I + "QuestFrame\\UI-TextBackground-BackdropBackground", (3, 3, 3, 3),
             "no <Backdrop> uses it in 1.12 FrameXML; insets measured", 16, "Soft grey text backdrop from QuestFrame.")
    backdrop("minimap-tooltip", I + "Minimap\\TooltipBackdrop", I + "Minimap\\TooltipBackdrop-Background", (4, 4, 4, 4),
             "no XML: used by the client for minimap tooltips; insets measured", 16, "Gold-rimmed minimap tooltip.")
    backdrop("glue-tooltip", I + "Glues\\Common\\Glue-Tooltip-Border", I + "Glues\\Common\\Glue-Tooltip-Background", (10, 5, 4, 9),
             "GlueXML/CharacterSelect.xml:415", 16, "Login-screen panel border (character select lists).")
    backdrop("text-panel", I + "Glues\\Common\\TextPanel-Border", I + "Tooltips\\UI-Tooltip-Background", (8, 4, 4, 8),
             "GlueXML/CharacterCreate.xml:349", 32, "Character-create text panel (grey rim with gold trim).")
    backdrop("party", I + "CharacterFrame\\UI-Party-Border", I + "CharacterFrame\\UI-Party-Background", (32, 32, 32, 32),
             "FrameXML/PartyFrame.xml:297", 32, "Rounded black party-member box.", filled=False)
    backdrop("tutorial", I + "TutorialFrame\\TutorialFrameBorder", I + "TutorialFrame\\TutorialFrameBackground", (6, 2, 4, 5),
             "GlueXML/AccountLogin.xml:509", 32, "Tutorial / login-news frame.")
    backdrop("slider-border", I + "Buttons\\UI-SliderBar-Border", I + "Buttons\\UI-SliderBar-Background", (3, 3, 6, 6),
             "FrameXML/OptionsFrameTemplates.xml:74 (OptionsSliderTemplate)", 8, "Slider track border.", group="vcontrols", sheet=1)

    # Chat frame: ChatFrameBorder is drawn as eight 16x16 pieces (FloatingChatFrame.xml, resize frames).
    cb = tex(I + "ChatFrame\\ChatFrameBorder")
    nine = cb.crop((0, 0, 64, 109))
    sl = {"top": 16, "right": 16, "bottom": 16, "left": 16}
    save("vframes", "chat-frame", nine, kind="nineslice", slice_=sl, extra={"repeat": "repeat", "stretchable": {"top": True, "bottom": True, "left": True, "right": True}},
         source={"path": blp_path(I + "ChatFrame\\ChatFrameBorder"), "xml": "FrameXML/FloatingChatFrame.xml:273-560",
                 "texcoords": {"tl": [0, 0.25, 0, 0.125], "tr": [0.75, 1, 0, 0.125], "bl": [0, 0.25, 0.7265625, 0.8515625], "br": [0.75, 1, 0.7265625, 0.8515625],
                               "top": [0.25, 0.75, 0, 0.125], "bottom": [0.25, 0.75, 0.7265625, 0.8515625], "left": [0, 0.25, 0.125, 0.7265625], "right": [0.75, 1, 0.125, 0.7265625]}},
         notes="Chat frame border: the outline the game shows round a chat window while it is moved or resized (pieces are 16x16; corners from the TexCoords, rect 0,0,64,109). "
               "A normal chat window has no border, only chat-frame-bg (white, tinted black at alpha 0.25 by DEFAULT_CHATFRAME_COLOR/ALPHA, FloatingChatFrame.lua:11-12).", sheet=1)
    proofs.append(("vframes/chat-frame", nine, sl, [(200, 110, "repeat"), (90, 160, "repeat")]))
    bg = tex(I + "ChatFrame\\ChatFrameBackground")
    tile_entry("vframes", "chat-frame-bg", bg, {"path": blp_path(I + "ChatFrame\\ChatFrameBackground"), "xml": "FrameXML/FloatingChatFrame.xml:233"},
               "Chat frame background: white, the game tints it with SetVertexColor(0,0,0) and alpha 0.25 (rgba(0,0,0,.25)).", sheet=1)
    inner = tex(I + "ChatFrame\\ChatFrameInnerBorder")
    save("vframes", "chat-frame-inner-border", inner, source={"path": blp_path(I + "ChatFrame\\ChatFrameInnerBorder"), "xml": "not referenced by 1.12 FrameXML"},
         notes="ChatFrameInnerBorder as stored (a small atlas of rim pieces); 1.12 code never uses it, so there are no TexCoords to cut it by.", sheet=1)

    # Status-bar border: one stretched picture (no XML in 1.12; nameplates/client).
    sb = tex(I + "Tooltips\\UI-StatusBar-Border")
    sl = {"top": 5, "right": 8, "bottom": 5, "left": 8}
    save("vframes", "statusbar-border", sb, kind="nineslice", slice_=sl, extra={"repeat": "stretch"},
         source={"path": blp_path(I + "Tooltips\\UI-StatusBar-Border"), "xml": "not referenced by 1.12 FrameXML"},
         notes="Status-bar border, one 128x16 picture with rounded ends; slices measured (ends 8, rims 5). Its middle is flat: stretch or repeat both work.", sheet=1)
    proofs.append(("vframes/statusbar-border", sb, sl, [(200, 16, "repeat"), (90, 24, "repeat")]))
    nb = tex(I + "Tooltips\\Nameplate-Border")
    save("vframes", "nameplate-border", nb, source={"path": blp_path(I + "Tooltips\\Nameplate-Border"), "xml": "client (nameplates)"},
         notes="Nameplate health-bar border with the level socket on the right, as stored.", sheet=1)

    # Dialog pieces
    D = I + "DialogFrame\\"
    hdr = tex(D + "UI-DialogBox-Header")
    save("vframes", "dialog-header", hdr, source={"path": blp_path(D + "UI-DialogBox-Header"), "xml": "FrameXML/SoundOptionsFrame.xml:38 (256x64, anchored TOP, y +12)"},
         notes="Dialog title plate, whole file as the game draws it: centred on the dialog's top edge, 12 px above it. Title text sits at its middle (y about 14 from its top).", sheet=1)
    b = alpha_bbox(hdr)
    h3 = hdr.crop(b)
    save("vframes", "dialog-header-3", h3, kind="threeslice", slice_={"top": 0, "right": 24, "bottom": 0, "left": 24}, extra={"repeat": "repeat"},
         source={"path": blp_path(D + "UI-DialogBox-Header"), "rect": [b[0], b[1], b[2] - b[0], b[3] - b[1]]},
         notes=f"The title plate cropped to its art ({b[2]-b[0]}x{b[3]-b[1]}) as a three-slice: 24 px end caps with the studs, the middle repeats (check seam on the sheet). Not a game cut: the game only draws it at one size.", sheet=1)
    proofs.append(("vframes/dialog-header-3", h3, {"top": 0, "right": 24, "bottom": 0, "left": 24}, [(300, h3.height, "repeat"), (120, h3.height, "repeat")]))
    gh = tex(D + "UI-DialogBox-Gold-Header")
    save("vframes", "dialog-gold-header", gh, source={"path": blp_path(D + "UI-DialogBox-Gold-Header"), "xml": "none in 1.12 FrameXML (gold twin of UI-DialogBox-Header)"},
         notes="Gold title plate, whole file. Draw it like dialog-header (centred, 12 px above the top edge).", sheet=1)
    b = alpha_bbox(gh)
    g3 = gh.crop(b)
    save("vframes", "dialog-gold-header-3", g3, kind="threeslice", slice_={"top": 0, "right": 24, "bottom": 0, "left": 24}, extra={"repeat": "repeat"},
         source={"path": blp_path(D + "UI-DialogBox-Gold-Header"), "rect": [b[0], b[1], b[2] - b[0], b[3] - b[1]]},
         notes="Gold title plate cropped to its art as a three-slice (24 px caps).", sheet=1)
    proofs.append(("vframes/dialog-gold-header-3", g3, {"top": 0, "right": 24, "bottom": 0, "left": 24}, [(300, g3.height, "repeat"), (120, g3.height, "repeat")]))
    for n, f, x in (("dialog-corner", "UI-DialogBox-Corner", "FrameXML/LootFrame.xml:299 (32x32 at TOPRIGHT -6,-7)"),
                    ("dialog-gold-corner", "UI-DialogBox-Gold-Corner", "none in 1.12 FrameXML (gold twin of UI-DialogBox-Corner)"),
                    ("dialog-gold-dragon", "UI-DialogBox-Gold-Dragon", "FrameXML/LootFrame.xml:287 (drawn 120x120 at TOPLEFT -30,+15)")):
        save("vframes", n, tex(D + f), source={"path": blp_path(D + f), "xml": x}, notes={
            "dialog-corner": "Corner socket with a close-button hole, sits in the top right corner of a dialog.",
            "dialog-gold-corner": "Gold corner socket.",
            "dialog-gold-dragon": "The gold dragon that wraps the group-loot frame's left edge. The game draws this 128x128 file at 120x120; here it is native."}[n], sheet=1)


def cut_windows():
    I = "Interface\\"
    Q = I + "QuestFrame\\"
    # Quest log -------------------------------------------------------------------------------
    ql = window("questlog", (384, 512), quad(Q + "UI-QuestLog-", ["TopLeft", "TopRight", "BotLeft", "BotRight"]),
                "FrameXML/QuestLogFrame.xml:158-189", "Quest log (QuestLogFrame, 384x512).",
                frame=dict(clear=[(18, 72, 322, 170), (18, 176, 320, 434)], x0=range(138, 145), x1=range(259, 267),
                           y0=range(196, 230), y1=range(330, 404), fill="questlog-list (top) and questlog-parchment (bottom), or vframes/parchment-tile",
                           content=[18, 72, 319, 433],
                           notes="Content: quest list x 18-322 y 72-170, parchment pane x 18-319 y 178-433 (canvas px). The bottom bar's slot dividers sit in the bottom edge segment and repeat with it."),
                parts=[("ring", (0, 0, 72, 70), "Portrait ring of the quest log (the book icon sits in it in game: QuestFrame/UI-QuestLog-BookIcon)."),
                       ("title-bar", (66, 10, 352, 38), "Title bar strip with the close-button socket at its right end."),
                       ("list", (18, 72, 322, 170), "Black quest list area (the upper pane)."),
                       ("divider", (14, 166, 350, 182), "The bevelled divider between list and parchment."),
                       ("parchment", (18, 176, 319, 434), "The quest log's lower parchment pane, torn right and bottom edges."),
                       ("scroll-strip", (318, 72, 350, 434), "The scrollbar channel on the right with its sockets."),
                       ("bottom-bar", (8, 430, 354, 468), "Bottom button bar with three slots.")])
    emp, _ = compose((384, 512), [(Q + "UI-QuestLog-Empty-TopLeft", 0, 0), (Q + "UI-QuestLog-Empty-TopRight", 256, 0),
                                  (Q + "UI-QuestLog-Empty-BotLeft", 0, 256), (Q + "UI-QuestLog-Empty-BotRight", 256, 256)])
    b = alpha_bbox(emp)
    save("vframes", "questlog-empty-page", emp.crop(b), sheet=2,
         source={"xml": "FrameXML/QuestLogFrame.xml:370-420 (EmptyQuestLogFrame at TOPLEFT 19,-73)", "layers": ["Interface/QuestFrame/UI-QuestLog-Empty-TopLeft.blp", "-TopRight", "-BotLeft", "-BotRight"], "crop": list(b)},
         notes="The 'no quests' overlay (cobweb list, book page). In game it sits at x 19, y 73 of the quest log.")
    full = ql.copy()
    full.alpha_composite(emp, (19, 73))
    b = alpha_bbox(full)
    save("vframes", "questlog-empty", full.crop(b), sheet=2, source={"xml": "FrameXML/QuestLogFrame.xml", "composed": "questlog + questlog-empty-page at 19,73"},
         notes="Quest log in its empty state, whole window.")

    # Quest greeting (the 1.12 quest frame: QuestFramePanelTemplate) ---------------------------
    window("quest-greeting", (384, 512), quad(Q + "UI-QuestGreeting-", ["TopLeft", "TopRight", "BotLeft", "BotRight"]),
           "FrameXML/QuestFrameTemplates.xml:3-44 (QuestFramePanelTemplate)",
           "Quest frame as 1.12 draws it for every quest panel (greeting, detail, progress, reward): QuestFramePanelTemplate. The close-button socket and the two button holes in the bottom bar are transparent: the game puts buttons there.",
           frame=dict(clear=[(20, 78, 321, 414)], x0=range(98, 140), x1=range(230, 267), y0=range(100, 140), y1=range(330, 392),
                      fill="vframes/quest-greeting-parchment stretched, or a material page (vframes/page-*)", content=[20, 80, 320, 414],
                      notes="Content: parchment x 20-320 y 80-414. Material pages (stone, marble, ...) go at x 21, y 75 in game."),
           parts=[("ring", (0, 0, 70, 70), "Portrait ring (the NPC portrait sits at 7,6, 60x60)."),
                  ("title-bar", (66, 16, 352, 42), "Title bar with the (transparent) close socket."),
                  ("parchment", (20, 78, 320, 414), "Quest text parchment, torn edges."),
                  ("scroll-strip", (318, 80, 350, 414), "Scrollbar channel."),
                  ("bottom-bar", (12, 408, 354, 450), "Bottom bar with two transparent button holes.")])

    # Quest dialog, UI-Quest-* (marble) -------------------------------------------------------
    window("quest-dialog", (384, 512), quad(Q + "UI-Quest-", ["TopLeft", "TopRight", "BotLeft", "BotRight"]),
           "none: UI-Quest-TopLeft/TopRight/BotLeft/BotRight are shipped in 1.12 but no FrameXML file draws them; laid out like every 384x512 panel (256+128 by 256+256)",
           "Marble quest dialog (UI-Quest-*), the person's assembled quest-dialog.png. Unused by 1.12's own code.",
           frame=dict(clear=[(30, 58, 376, 444)], x0=range(212, 260), x1=range(300, 356), y0=range(72, 120), y1=range(300, 420),
                      fill="vframes/quest-dialog-marble", content=[30, 58, 376, 444],
                      notes="Content: marble x 30-376 y 58-444."),
           parts=[("ring", (0, 0, 70, 70), "Portrait ring (silver)."),
                  ("nameplate", (66, 26, 208, 54), "NPC name plate."),
                  ("marble", (30, 58, 376, 444), "Dark marble interior.")])

    # Spellbook ------------------------------------------------------------------------------
    S = I + "Spellbook\\"
    sbk = window("spellbook", (384, 512), quad(S + "UI-SpellbookPanel-", ["TopLeft", "TopRight", "BotLeft", "BotRight"]),
                 "FrameXML/SpellBookFrame.xml:232-262", "Spellbook (SpellBookFrame, 384x512). Its bottom tabs are separate (vcontrols/spellbook-tab-*).",
                 frame=dict(clear=[(20, 74, 343, 431)], x0=range(72, 140), x1=range(230, 325), y0=range(76, 140), y1=range(300, 428),
                            fill="vframes/spellbook-parchment stretched, or vframes/parchment-tile", content=[20, 74, 343, 431],
                            notes="The cleanest classic window frame: ring, title bar, close socket, plain border. Recommended for any tall panel (the sidebar)."),
                 parts=[("ring", (0, 0, 72, 70), "Portrait ring (Spellbook-Icon sits at 10,8)."),
                        ("title-bar", (66, 10, 354, 38), "Title bar with close socket."),
                        ("header", (14, 34, 354, 76), "Dark stone band under the title bar."),
                        ("parchment", (20, 72, 343, 433), "Spellbook parchment page, torn on all sides."),
                        ("bottom-bar", (8, 426, 354, 444), "Bottom rim.")])

    # Item text (parchment) and its materials -------------------------------------------------
    IT = I + "ItemTextFrame\\"
    it_layers = [(IT + "UI-ItemText-TopLeft", 0, 0), (S + "UI-SpellbookPanel-TopRight", 256, 0), (IT + "UI-ItemText-BotLeft", 0, 256), (S + "UI-SpellbookPanel-BotRight", 256, 256)]
    itc = window("item-text", (384, 512), it_layers, "FrameXML/ItemTextFrame.xml:34-77", "Item text (books, letters, plaques) in its default Parchment material.",
                 frame=dict(clear=[(20, 74, 343, 431)], x0=range(72, 140), x1=range(230, 325), y0=range(76, 140), y1=range(300, 428),
                            fill="vframes/item-text-parchment or a material page", content=[20, 74, 343, 431]),
                 parts=[("parchment", (20, 72, 343, 433), "Item-text parchment page (the default material).")])
    for mat in ("Stone", "Marble", "Bronze", "Silver", "Valentine"):
        ml = [(IT + f"ItemText-{mat}-TopLeft", 21, 75), (IT + f"ItemText-{mat}-TopRight", 277, 75), (IT + f"ItemText-{mat}-BotLeft", 21, 331), (IT + f"ItemText-{mat}-BotRight", 277, 331)]
        page, psrc = compose((384, 512), ml)
        b = alpha_bbox(page)
        save("vframes", f"page-{mat.lower()}", page.crop(b), kind="surface", sheet=5,
             source={"xml": "FrameXML/ItemTextFrame.xml:80-120 (ItemTextMaterial*, 256+64 by 256+128 at 21,-75), ItemTextFrame.lua:66-69", "layers": psrc, "crop": list(b)},
             notes=f"The {mat.lower()} item-text page, whole ({b[2]-b[0]}x{b[3]-b[1]}). The game lays it over the parchment at x 21, y 75. Also used by quest frames of that material (QuestFrame.lua:591, drawn there at 239+64 by 241+128).")
        whole = itc.copy()
        whole.alpha_composite(page)
        b = alpha_bbox(whole)
        save("vframes", f"item-text-{mat.lower()}", whole.crop(b), sheet=2, source={"xml": "FrameXML/ItemTextFrame.xml", "composed": f"item-text + page-{mat.lower()} at 21,75"},
             notes=f"Item text window in the {mat.lower()} material, whole.")

    # Character sheet ------------------------------------------------------------------------
    PD = I + "PaperDollInfoFrame\\"
    window("character", (384, 512), [(PD + "UI-Character-CharacterTab-L1", 0, 0), (PD + "UI-Character-CharacterTab-R1", 256, 0),
                                     (PD + "UI-Character-CharacterTab-BottomLeft", 0, 256), (PD + "UI-Character-CharacterTab-BottomRight", 256, 256)],
           "FrameXML/PaperDollFrame.xml:130-170", "Character sheet (PaperDollFrame): equipment slot columns, weapon slots, model area. No clean nine-slice: the slot grid and the weapon row are fixed; use vframes/spellbook-frame and these parts.",
           parts=[("ring", (0, 0, 72, 70), "Portrait ring."),
                  ("title-bar", (66, 10, 354, 38), "Title bar with close socket."),
                  ("slots-left", (16, 70, 66, 410), "Left equipment slot column (8 sockets)."),
                  ("slots-right", (300, 70, 352, 410), "Right equipment slot column."),
                  ("model", (64, 72, 302, 380), "Black model area between the slot columns."),
                  ("weapons", (144, 376, 232, 430), "Weapon slot row (3 sockets).")])
    st = tex(PD + "UI-Character-StatBackground")
    for n, c in (("top", (0, 0.8984375, 0, 0.125)), ("middle", (0, 0.8984375, 0.125, 0.1953125)), ("bottom", (0, 0.8984375, 0.484375, 0.609375))):
        save("vframes", f"character-stat-{n}", tc(st, *c), sheet=3, source={"path": blp_path(PD + "UI-Character-StatBackground"), "xml": "FrameXML/PaperDollFrame.xml:287-320", "texcoords": list(c)},
             notes=f"Stat box background, {n} piece (the middle is stretched vertically in game).")
    for n, f in (("general", "UI-Character-General"), ("honor", "UI-Character-Honor")):
        window(f"character-{n}", (384, 512), [(PD + f + "-TopLeft", 0, 0), (PD + f + "-TopRight", 256, 0), (PD + f + "-BottomLeft", 0, 256), (PD + f + "-BottomRight", 256, 256)],
               "FrameXML/FriendsFrame.xml:536 / PaperDollInfoFrame", f"Character-frame family window ({f}).")

    # Options frame --------------------------------------------------------------------------
    O = I + "OptionsFrame\\"
    opt = window("options", (1024, 768), [(O + "UIOptionsFrame-TopLeft", 0, 0), (O + "UIOptionsFrame-TopRight", 512, 0), (O + "UIOptionsFrame-BottomLeft", 0, 512), (O + "UIOptionsFrame-BottomRight", 512, 512)],
                 "FrameXML/UIOptionsFrame.xml:23-70 (four pieces round CENTER, y -128)", "Interface options frame (UIOptionsFrame), 1024x768, a full screen at 1x.",
                 frame=dict(clear=[(12, 68, 1012, 736)], x0=range(96, 300), x1=range(700, 928), y0=range(70, 200), y1=range(500, 734),
                            fill="vframes/parchment-page-large (stretched) or vframes/parchment-tile", content=[12, 68, 1012, 736]),
                 parts=[("title-bar", (0, 0, 1024, 24), "Title bar across the top."),
                        ("header", (0, 22, 1024, 70), "Header band with the scroll ornaments at both ends."),
                        ("bottom-bar", (0, 734, 1024, 768), "Bottom band.")])
    pg = opt.crop((12, 68, 1012, 736))
    save("vframes", "parchment-page-large", pg, kind="surface", sheet=5,
         source={"path": "Interface/OptionsFrame/UIOptionsFrame-*.blp", "xml": "FrameXML/UIOptionsFrame.xml:23-70", "rect": [12, 68, 1000, 668]},
         notes="The largest clean parchment in 1.12: the options frame's page, 1000x668, torn edges, gold corner ornaments top left and bottom right. Stretch it (T3).")

    # Other windows, whole only ----------------------------------------------------------------
    F = I + "FriendsFrame\\"
    others = [
        ("friends", [(PD + "UI-Character-General-TopLeft", 0, 0), (PD + "UI-Character-General-TopRight", 256, 0), (F + "UI-FriendsFrame-BotLeft", 0, 256), (F + "UI-FriendsFrame-BotRight", 256, 256)], "FrameXML/FriendsFrame.xml:536-580", "Friends list."),
        ("open-mail", [(I + "ClassTrainerFrame\\UI-ClassTrainer-TopLeft", 0, 0), (I + "ClassTrainerFrame\\UI-ClassTrainer-TopRight", 256, 0), (I + "MailFrame\\UI-OpenMail-BotLeft", 0, 256), (I + "ClassTrainerFrame\\UI-ClassTrainer-BotRight", 256, 256)], "FrameXML/MailFrame.xml:1333-1364", "Open mail (the inbox frame is the item-text frame)."),
        ("merchant", quad(I + "MerchantFrame\\UI-Merchant-", ["TopLeft", "TopRight", "BotLeft", "BotRight"]), "FrameXML/MerchantFrame.xml:146-176", "Merchant."),
        ("trainer", quad(I + "ClassTrainerFrame\\UI-ClassTrainer-", ["TopLeft", "TopRight", "BotLeft", "BotRight"]), "AddOns/Blizzard_TrainerUI/Blizzard_TrainerUI.xml:34-64", "Class trainer."),
        ("talents", [(PD + "UI-Character-General-TopLeft", 0, 0), (PD + "UI-Character-General-TopRight", 256, 0), (I + "TalentFrame\\UI-TalentFrame-BotLeft", 0, 256), (I + "TalentFrame\\UI-TalentFrame-BotRight", 256, 256)], "AddOns/Blizzard_TalentUI/Blizzard_TalentUI.xml:35-80 (offset 2,-1 dropped)", "Talents (without the class background)."),
        ("tradeskill", [(I + "ClassTrainerFrame\\UI-ClassTrainer-TopLeft", 0, 0), (I + "ClassTrainerFrame\\UI-ClassTrainer-TopRight", 256, 0), (I + "TradeSkillFrame\\UI-TradeSkill-BotLeft", 0, 256), (I + "ClassTrainerFrame\\UI-ClassTrainer-BotRight", 256, 256)], "AddOns/Blizzard_TradeSkillUI/Blizzard_TradeSkillUI.xml:66-96", "Trade skill."),
        ("macro", [(PD + "UI-Character-General-TopLeft", 0, 0), (PD + "UI-Character-General-TopRight", 256, 0), (I + "MacroFrame\\MacroFrame-BotLeft", 0, 256), (I + "MacroFrame\\MacroFrame-BotRight", 256, 256)], "AddOns/Blizzard_MacroUI/Blizzard_MacroUI.xml:103-133", "Macro window."),
    ]
    for n, layers, xml, note in others:
        window(n, (384, 512), layers, xml, note)
    window("bank", (512, 512), [(I + "BankFrame\\UI-BankFrame", 0, 0)], "FrameXML/BankFrame.xml:107", "Bank (one 512x512 texture).")
    H = I + "HelpFrame\\"
    window("help", (640, 512), [(H + "HelpFrame-TopLeft", 0, 0), (H + "HelpFrame-Top", 256, 0), (H + "HelpFrame-TopRight", 512, 0), (H + "HelpFrame-BotLeft", 0, 256), (H + "HelpFrame-Bottom", 256, 256), (H + "HelpFrame-BotRight", 512, 256)],
           "FrameXML/HelpFrame.xml:143-198", "Help (GM) window, 640 wide.")
    W = I + "WorldMap\\"
    wl = []
    for r, row in enumerate(("Top", "Middle", "Bottom")):
        for c in range(4):
            wl.append((W + f"UI-WorldMap-{row}{c + 1}", c * 256, r * 256))
    window("world-map-frame", (1024, 768), wl, "FrameXML/WorldMapFrame.xml:19-160 (12 tiles round CENTER)", "World map border (the map itself is not part of it).")


def best_tile(img, sizes, step=8, label=""):
    """Search crops of `img` for the one that wraps best in both axes (no pixels are changed)."""
    best = None
    W, H = img.size
    p = premul(img)
    for s in sizes:
        sw, sh = s
        for y in range(0, H - sh + 1, step):
            for x in range(0, W - sw + 1, step):
                c = p.crop((x, y, x + sw, y + sh))
                rx, ry = seam_ratio(Image.merge("RGBA", (*c.split(), Image.new("L", c.size, 255))))
                m = ImageStat.Stat(c.convert("L"))
                # brightness drift across the tile shows as a grid when repeated
                lh = ImageStat.Stat(c.crop((0, 0, sw // 4, sh)).convert("L")).mean[0] - ImageStat.Stat(c.crop((sw - sw // 4, 0, sw, sh)).convert("L")).mean[0]
                lv = ImageStat.Stat(c.crop((0, 0, sw, sh // 4)).convert("L")).mean[0] - ImageStat.Stat(c.crop((0, sh - sh // 4, sw, sh)).convert("L")).mean[0]
                score = max(rx, ry) + (abs(lh) + abs(lv)) / 6 - sw * sh / 400000
                if best is None or score < best[0]:
                    best = (score, x, y, sw, sh, rx, ry, round(lh, 1), round(lv, 1))
    return best


def cut_fills():
    I = "Interface\\"
    canvases = {}
    # parchment tile: search the options page (largest, most even), then the spellbook page
    opt_pg = Image.open(os.path.join(OUT["vframes"], "parchment-page-large.png")).convert("RGBA")
    inner = opt_pg.crop((150, 120, 860, 560))
    b = best_tile(inner, [(128, 128), (160, 160), (192, 192), (256, 256)], step=6)
    _, x, y, sw, sh, rx, ry, lh, lv = b
    t = inner.crop((x, y, x + sw, y + sh))
    tile_entry("vframes", "parchment-tile", t, {"from": "vframes/parchment-page-large", "rect": [150 + x, 120 + y, sw, sh], "path": "Interface/OptionsFrame/UIOptionsFrame-*.blp"},
               f"Parchment tile: the crop of the options-frame parchment that wraps best (searched, pixels untouched). Brightness drift across it: {lh} horizontally, {lv} vertically (0-255).", sheet=5)
    sp = Image.open(os.path.join(OUT["vframes"], "spellbook-parchment.png")).convert("RGBA")
    inner = sp.crop((30, 40, 300, 330))
    b = best_tile(inner, [(96, 96), (128, 128)], step=4)
    _, x, y, sw, sh, rx, ry, lh, lv = b
    tile_entry("vframes", "parchment-tile-small", inner.crop((x, y, x + sw, y + sh)), {"from": "vframes/spellbook-parchment", "rect": [50 + x, 112 + y, sw, sh]},
               f"Smaller parchment tile from the spellbook page (warmer, a little more contrast). Brightness drift {lh} / {lv}.", sheet=5)
    # material tiles from the item-text pages
    for mat in ("stone", "marble", "bronze", "silver"):
        pg = Image.open(os.path.join(OUT["vframes"], f"page-{mat}.png")).convert("RGBA")
        w, h = pg.size
        inner = pg.crop((24, 24, w - 24, h - 40))
        b = best_tile(inner, [(96, 96), (128, 128), (160, 160)], step=4)
        _, x, y, sw, sh, rx, ry, lh, lv = b
        tile_entry("vframes", f"{mat}-tile", inner.crop((x, y, x + sw, y + sh)), {"from": f"vframes/page-{mat}", "rect": [24 + x, 24 + y, sw, sh]},
                   f"{mat.capitalize()} tile: best-wrapping crop of the {mat} item-text page. Brightness drift {lh} / {lv}.", sheet=5)
    # dark fills
    for src_name, rect, name, note in (("questlog-list", None, "dark-tile", "Dark stone from the quest log's list pane."),
                                       ("character-model", None, "char-dark-tile", "Dark stone from the character sheet's model area."),
                                       ("quest-dialog-marble", None, "marble-dark-tile", "Dark marble from the UI-Quest dialog.")):
        pg = Image.open(os.path.join(OUT["vframes"], f"{src_name}.png")).convert("RGBA")
        w, h = pg.size
        inner = pg.crop((6, 6, w - 6, h - 6))
        sizes = [(s, s) for s in (64, 80, 96, 128, 160) if s <= min(inner.size)]
        b = best_tile(inner, sizes, step=4)
        _, x, y, sw, sh, rx, ry, lh, lv = b
        tile_entry("vframes", name, inner.crop((x, y, x + sw, y + sh)), {"from": f"vframes/{src_name}", "rect": [6 + x, 6 + y, sw, sh]},
                   f"{note} Best-wrapping crop. Brightness drift {lh} / {lv}.", sheet=5)
    # Stationery (mail letter paper) and other stored surfaces
    ST = I + "Stationery\\"
    for n, out_name in (("StationeryTest", "stationery-plain"), ("Stationery_OG", "stationery-orgrimmar"), ("Stationery_TB", "stationery-thunderbluff"),
                        ("Stationery_UC", "stationery-undercity"), ("Stationery_Val", "stationery-valentine"), ("AuctionStationery", "stationery-auction"),
                        ("GMStationery", "stationery-gm")):
        a, bb = tex(ST + n + "1"), tex(ST + n + "2")
        c = Image.new("RGBA", (a.width + bb.width, max(a.height, bb.height)))
        c.paste(a, (0, 0))
        c.paste(bb, (a.width, 0))
        bx = alpha_bbox(c)
        c = c.crop(bx)
        save("vframes", out_name, c, kind="surface", sheet=5,
             source={"path": [blp_path(ST + n + "1"), blp_path(ST + n + "2")], "xml": "FrameXML/MailFrame.xml:557-575 (StationeryBackgroundLeft/Right, side by side)", "crop": list(bx)},
             notes=f"Mail stationery {n}: the two halves side by side, cropped to the art.")
    # Spell background, slot backgrounds
    sbg = tex(I + "Spellbook\\UI-Spellbook-SpellBackground")
    save("vframes", "spell-slot-bg", sbg, sheet=5, source={"path": blp_path(I + "Spellbook\\UI-Spellbook-SpellBackground"), "xml": "FrameXML/SpellBookFrame.xml:80"},
         notes="Spell button socket background (64x64 drawn at -3,3 of a 37x37 button).")


def threeslice(group, name, img, l, r, src, notes, sheet=1, blend=None, proof=True):
    sl = {"top": 0, "right": r, "bottom": 0, "left": l}
    mid = img.crop((l, 0, img.width - r, img.height))
    flat = flatness(mid, "x")
    rx = seam_ratio(mid)[0]
    n = f"{notes} Three-slice: caps {l} and {r}; middle {img.width - l - r} px, {'flat enough to stretch' if flat <= 2.5 else 'textured: repeat it'} (flatness {flat}, wrap seam {rx})."
    save(group, name, img, kind="threeslice", slice_=sl, source=src, notes=n, sheet=sheet, blend=blend,
         extra={"repeat": "stretch" if flat <= 2.5 else "repeat"})
    if proof:
        proofs.append((f"{group}/{name}", img, sl, [(max(img.width * 2, 160), img.height, "stretch" if flat <= 2.5 else "repeat"), (max(l + r + 6, img.width // 2), img.height, "stretch" if flat <= 2.5 else "repeat")]))


def cut_controls():
    I = "Interface\\"
    B = I + "Buttons\\"
    G = "vcontrols"
    UPT = "FrameXML/UIPanelTemplates.xml"
    # red panel button
    for st, f in (("up", "UI-Panel-Button-Up"), ("down", "UI-Panel-Button-Down"), ("disabled", "UI-Panel-Button-Disabled"), ("disabled-down", "UI-Panel-Button-Disabled-Down")):
        threeslice(G, f"red-button-{st}", tc(tex(B + f), 0, 0.625, 0, 0.6875), 12, 12,
                   {"path": blp_path(B + f), "xml": UPT + ":3-17 and UIPanelButtonTemplate2 :28-75", "texcoords": [0, 0.625, 0, 0.6875], "slices_from": "UIPanelButtonTemplate2 Left 0-0.09375, Right 0.53125-0.625"},
                   f"Red panel button, {st} (80x22, the game's default button height is 22).", proof=(st == "up"))
    threeslice(G, "red-button-highlight", tc(tex(B + "UI-Panel-Button-Highlight"), 0, 0.625, 0, 0.6875), 12, 12,
               {"path": blp_path(B + "UI-Panel-Button-Highlight"), "xml": UPT + ":15", "texcoords": [0, 0.625, 0, 0.6875], "alphaMode": "ADD"},
               "Red button hover glow (ADD), laid over the whole button.", blend="add", proof=False)
    # glue (login) button
    GL = I + "Glues\\Common\\"
    for st, f in (("up", "Glue-Panel-Button-Up"), ("down", "Glue-Panel-Button-Down"), ("disabled", "Glue-Panel-Button-Disabled")):
        threeslice(G, f"glue-button-{st}", tc(tex(GL + f), 0, 0.578125, 0, 0.75), 24, 24,
                   {"path": blp_path(GL + f), "xml": "GlueXML/GlueButtons.xml:24-35 (GlueButtonTemplate 170x45)", "texcoords": [0, 0.578125, 0, 0.75]},
                   f"Big login-screen button, {st}: 148x48 cut, the game stretches it to 170x45. Caps 24 measured (no 1.12 three-slice of it).", proof=(st == "up"))
    threeslice(G, "glue-button-highlight", tc(tex(GL + "Glue-Panel-Button-Highlight"), 0, 0.625, 0, 0.6875), 24, 24,
               {"path": blp_path(GL + "Glue-Panel-Button-Highlight"), "xml": "GlueXML/GlueButtons.xml:36", "texcoords": [0, 0.625, 0, 0.6875], "alphaMode": "ADD"},
               "Login button hover (ADD). Note its TexCoords differ from the button's (160x44 vs 148x48), as in the XML.", blend="add", proof=False)
    threeslice(G, "glue-button-glow", tc(tex(GL + "Glue-Panel-Button-Glow"), 0, 0.578125, 0, 0.75), 24, 24,
               {"path": blp_path(GL + "Glue-Panel-Button-Glow"), "xml": "GlueXML/CharacterSelect.xml:225", "texcoords": [0, 0.578125, 0, 0.75], "alphaMode": "ADD"},
               "Gold pulsing glow round the login button (ADD). 1.12 has no UI-Panel-Button-Glow; this is the closest.", blend="add", proof=False)
    # dialog button (StaticPopup)
    for st, f in (("up", "UI-DialogBox-Button-Up"), ("down", "UI-DialogBox-Button-Down"), ("disabled", "UI-DialogBox-Button-Disabled")):
        threeslice(G, f"dialog-button-{st}", tex(B + f).crop((0, 0, 128, 23)), 12, 12, {"path": blp_path(B + f), "rect": [0, 0, 128, 23], "xml": "client / StaticPopup (no TexCoords in 1.12 XML)"},
                   f"Wide red dialog button, {st}, rect 0,0,128,23 (the art's bounds). Caps 12 as the panel button.", proof=False)
    save(G, "dialog-button-highlight", tex(B + "UI-DialogBox-Button-Highlight").crop((0, 0, 128, 23)), source={"path": blp_path(B + "UI-DialogBox-Button-Highlight"), "rect": [0, 0, 128, 23]},
         blend="add", notes="Dialog button hover (ADD).")
    # close button
    for st, f, bl in (("up", "UI-Panel-MinimizeButton-Up", None), ("down", "UI-Panel-MinimizeButton-Down", None), ("disabled", "UI-Panel-MinimizeButton-Disabled", None), ("highlight", "UI-Panel-MinimizeButton-Highlight", "add")):
        save(G, f"close-{st}", tex(B + f), source={"path": blp_path(B + f), "xml": UPT + ":91-98 (UIPanelCloseButton 32x32)"}, blend=bl,
             notes=f"Close (X) button, {st}, 32x32 as drawn. The game places it in the window's close socket.")
    # check box, radio
    for st, f, bl in (("up", "UI-CheckBox-Up", None), ("down", "UI-CheckBox-Down", None), ("highlight", "UI-CheckBox-Highlight", "add"), ("check", "UI-CheckBox-Check", None), ("check-disabled", "UI-CheckBox-Check-Disabled", None)):
        save(G, f"checkbox-{st}", tex(B + f), source={"path": blp_path(B + f), "xml": UPT + ":280-302 (UICheckButtonTemplate 32x32)"}, blend=bl,
             notes=f"Check box {st}, 32x32. The check mark is a separate layer over the box.")
    save(G, "checkbox-swordcheck", tex(B + "UI-Checkbox-SwordCheck"), source={"path": blp_path(B + "UI-Checkbox-SwordCheck")}, notes="Alternative sword check mark (unused by 1.12 templates).")
    rb = tex(B + "UI-RadioButton")
    for st, c, bl in (("normal", (0, 0.25, 0, 1), None), ("checked", (0.25, 0.5, 0, 1), None), ("highlight", (0.5, 0.75, 0, 1), "add")):
        save(G, f"radio-{st}", tc(rb, *c), source={"path": blp_path(B + "UI-RadioButton"), "xml": UPT + ":411-432 (UIRadioButtonTemplate)", "texcoords": list(c)}, blend=bl,
             notes=f"Radio button {st}, 16x16.")
    # slider
    for n, f in (("slider-thumb", "UI-SliderBar-Button-Horizontal"), ("slider-thumb-vertical", "UI-SliderBar-Button-Vertical")):
        save(G, n, tex(B + f), source={"path": blp_path(B + f), "xml": "FrameXML/OptionsFrameTemplates.xml:67-110 (ThumbTexture 32x32)"}, notes="Slider thumb, 32x32 as drawn.")
    # scrollbar
    for d in ("Up", "Down"):
        for st in ("Up", "Down", "Disabled", "Highlight"):
            f = f"UI-ScrollBar-Scroll{d}Button-{st}"
            save(G, f"scroll-{d.lower()}-{st.lower()}", tc(tex(B + f), 0.25, 0.75, 0.25, 0.75), blend="add" if st == "Highlight" else None,
                 source={"path": blp_path(B + f), "xml": UPT + ":103-124 (UIPanelScrollBarButton, 16x16)", "texcoords": [0.25, 0.75, 0.25, 0.75]},
                 notes=f"Scrollbar {d.lower()} button, {st.lower()}, 16x16 (the XML's TexCoords take the middle of the 32x32 file).")
    save(G, "scroll-knob", tc(tex(B + "UI-ScrollBar-Knob"), 0.25, 0.75, 0.25, 0.75), source={"path": blp_path(B + "UI-ScrollBar-Knob"), "xml": UPT + ":160 (ThumbTexture 16x16)", "texcoords": [0.25, 0.75, 0.25, 0.75]},
         notes="Scrollbar knob, 16x16. 1.12 draws no track behind it (the windows' scroll channels are painted into the frame art).")
    # plus / minus
    for n in ("Plus", "Minus"):
        for st in ("Up", "Down", "Disabled") + (("Hilight",) if n == "Plus" else ()):
            f = f"UI-{n}Button-{st}"
            save(G, f"{n.lower()}-{st.lower().replace('hilight', 'highlight')}", tex(B + f), blend="add" if st == "Hilight" else None,
                 source={"path": blp_path(B + f), "xml": "FrameXML/QuestLogFrame.lua / QuestLogTitleButtonTemplate (SetNormalTexture)"},
                 notes=f"{n} (expand / collapse) button, {st.lower()}, 16x16." + (" Used for the minus too." if st == "Hilight" else ""))
    # page arrows
    for d in ("Prev", "Next"):
        for st in ("Up", "Down", "Disabled"):
            f = f"UI-SpellbookIcon-{d}Page-{st}"
            save(G, f"page-{d.lower()}-{st.lower()}", tex(B + f), source={"path": blp_path(B + f), "xml": "FrameXML/SpellBookFrame.xml (SpellBookPrevPageButton / NextPage, 32x32)"},
                 notes=f"Page {d.lower()} arrow, {st.lower()}, 32x32.")
    save(G, "page-button-bg", tex(B + "UI-PageButton-Background"), source={"path": blp_path(B + "UI-PageButton-Background")}, notes="Round socket behind page buttons.")
    # dropdown
    lf = tex(I + "Glues\\CharacterCreate\\CharacterCreate-LabelFrame")
    threeslice(G, "dropdown", lf, 25, 25, {"path": blp_path(I + "Glues\\CharacterCreate\\CharacterCreate-LabelFrame"), "xml": "FrameXML/UIDropDownMenuTemplates.xml:253-290 (Left 0-0.1953125, Middle, Right 0.8046875-1; 64 tall at y +17)"},
               "Dropdown field (UIDropDownMenuTemplate draws CharacterCreate-LabelFrame). Art rows 13-51 of the 64; the game anchors it 17 px above the frame. The arrow button sits on the right cap.")
    for st, f in (("up", "UI-ChatIcon-ScrollDown-Up"), ("down", "UI-ChatIcon-ScrollDown-Down"), ("disabled", "UI-ChatIcon-ScrollDown-Disabled")):
        save(G, f"dropdown-button-{st}", tex(I + "ChatFrame\\" + f), source={"path": blp_path(I + "ChatFrame\\" + f), "xml": "FrameXML/UIDropDownMenuTemplates.xml:300-355 (24x24, at TOPRIGHT -16,-18)"},
             notes=f"Dropdown arrow button, {st}. 32x32 file; the game draws it at 24x24 (shown here native).")
    save(G, "mouse-highlight", tex(B + "UI-Common-MouseHilight"), blend="add", source={"path": blp_path(B + "UI-Common-MouseHilight"), "xml": "FrameXML/UIDropDownMenuTemplates.xml:346 and others"},
         notes="Round hover glow for small icon buttons (dropdown arrow, page arrows, chat icons). ADD.")
    # edit boxes
    ci = tc(tex(I + "Common\\Common-Input-Border"), 0, 1, 0, 0.625)
    threeslice(G, "input", ci, 8, 8, {"path": blp_path(I + "Common\\Common-Input-Border"), "xml": UPT + ":226-276 (InputBoxTemplate: Left 0-0.0625, Middle, Right 0.9375-1; rows 0-0.625)"},
               "Edit box (InputBoxTemplate), 20 tall. Text starts 5 px into the left cap's box in game.")
    cl = tex(I + "ChatFrame\\UI-ChatInputBorder-Left")
    cr = tex(I + "ChatFrame\\UI-ChatInputBorder-Right")
    chat_in = Image.new("RGBA", (cl.width + 16, 32))
    chat_in.paste(cl, (0, 0))
    chat_in.paste(tc(cr, 0.9375, 1, 0, 1), (cl.width, 0))
    threeslice(G, "chat-input", chat_in, 16, 16, {"path": [blp_path(I + "ChatFrame\\UI-ChatInputBorder-Left"), blp_path(I + "ChatFrame\\UI-ChatInputBorder-Right")],
                                                  "xml": "FrameXML/ChatFrame.xml:24-50 (Left 256 wide, Right end TexCoords 0.9375-1, stretch from Right 0-0.9375)"},
               "Chat edit box: the 256 px left piece plus the 16 px right end, as the game joins them. Caps 16 (the left piece's end cap; the middle is the left piece's interior).")
    save(G, "chat-input-full", cl, source={"path": blp_path(I + "ChatFrame\\UI-ChatInputBorder-Left")}, notes="UI-ChatInputBorder-Left as stored.")
    # tabs
    PD = I + "PaperDollInfoFrame\\"
    for n, f, c, l, r, xml, note in (
        ("chat-tab", I + "ChatFrame\\ChatFrameTab", (0, 1, 0, 1), 16, 16, "FrameXML/FloatingChatFrame.xml:49-75 (ChatTabTemplate: 16 | 44 | 16)", "Chat frame tab."),
        ("char-tab-active", PD + "UI-Character-ActiveTab", (0, 1, 0, 1), 20, 20, "FrameXML/CharacterFrameTemplates.xml:9-35 (20 | 88 | 20, drawn 5 px lower)", "Character-frame bottom tab, selected."),
        ("char-tab-inactive", PD + "UI-Character-InactiveTab", (0, 1, 0, 1), 20, 20, "FrameXML/CharacterFrameTemplates.xml:40-65", "Character-frame bottom tab, not selected."),
        ("options-tab-active", I + "OptionsFrame\\OptionsFrameTab-Active", (0, 1, 0, 1), 16, 16, "FrameXML/UIOptionsFrame.xml:1304 (TabButtonTemplate's LeftDisabled/MiddleDisabled/RightDisabled)", "Options-frame top tab, selected."),
        ("tab-active", I + "HelpFrame\\HelpFrameTab-Active", (0, 1, 0, 1), 16, 16, UPT + ":303-400 (TabButtonTemplate, 16 | 32 | 16)", "Generic top tab (TabButtonTemplate), selected."),
        ("tab-inactive", I + "HelpFrame\\HelpFrameTab-Inactive", (0, 1, 0, 1), 16, 16, UPT + ":303-400", "Generic top tab (TabButtonTemplate; also the options frame's unselected tab), not selected."),
    ):
        threeslice(G, n, tc(tex(f), *c), l, r, {"path": blp_path(f), "xml": xml}, note)
    save(G, "tab-highlight", tex(PD + "UI-Character-Tab-Highlight"), blend="add", source={"path": blp_path(PD + "UI-Character-Tab-Highlight"), "xml": "FrameXML/CharacterFrameTemplates.xml:94 and all tab templates"},
         notes="Tab hover glow (ADD), stretched across the tab in game.")
    ql = Image.new("RGBA", (80, 32))
    ql.paste(tex(I + "QuestFrame\\UI-QuestLogSortTab-Left"), (0, 0))
    ql.paste(tex(I + "QuestFrame\\UI-QuestLogSortTab-Middle"), (8, 0))
    ql.paste(tex(I + "QuestFrame\\UI-QuestLogSortTab-Right"), (72, 0))
    threeslice(G, "questlog-tab", ql, 8, 8, {"path": ["Interface/QuestFrame/UI-QuestLogSortTab-Left.blp", "-Middle.blp", "-Right.blp"], "xml": "FrameXML/QuestLogFrame.xml:272-305 (8 | 38 | 8)"},
               "Quest log expand/collapse-all tab: the three files joined (middle 64 native; the game shows 38 of it).")
    SB = I + "Spellbook\\"
    for n, f, bl, note in (("spellbook-tab", "UI-SpellBook-Tab-Unselected", None, "Spellbook bottom tab, not selected (128x64 as drawn)."),
                           ("spellbook-tab1-selected", "UI-SpellBook-Tab1-Selected", None, "Spellbook bottom tab, first tab selected."),
                           ("spellbook-tab3-selected", "UI-SpellBook-Tab3-Selected", None, "Spellbook bottom tab, a middle tab selected."),
                           ("spellbook-tab-highlight", "UI-SpellbookPanel-Tab-Highlight", "add", "Spellbook tab hover (ADD)."),
                           ("spellbook-skillline-tab", "SpellBook-SkillLineTab", None, "Spellbook side tab (school icon goes inside), 64x64 drawn at -3,11.")):
        save(G, n, tex(SB + f), blend=bl, source={"path": blp_path(SB + f), "xml": "FrameXML/SpellBookFrame.xml:1-80"}, notes=note)
    # list highlights
    for n, f, xml, note in (("quest-title-highlight", I + "QuestFrame\\UI-QuestTitleHighlight", "FrameXML/FriendsFrame.xml:43 (and quest/gossip lists)", "Gold list-row highlight (ADD)."),
                            ("questlog-title-highlight", I + "QuestFrame\\UI-QuestLogTitleHighlight", "FrameXML/QuestLogFrame.xml:531", "Quest log row highlight (ADD), white: the game tints it with the quest's difficulty colour."),
                            ("listbox-highlight", B + "UI-Listbox-Highlight", "not referenced in 1.12 FrameXML (treated as ADD like its twin)", "Gold listbox highlight."),
                            ("listbox-highlight2", B + "UI-Listbox-Highlight2", "FrameXML/BattlefieldFrame.xml:38", "Silver listbox highlight (ADD).")):
        save(G, n, tex(f), blend="add", source={"path": blp_path(f), "xml": xml}, notes=note + " Stretch it over the row.")
    save(G, "quest-item-highlight", tex(I + "QuestFrame\\UI-QuestItemHighlight"), blend="add", source={"path": blp_path(I + "QuestFrame\\UI-QuestItemHighlight"), "xml": "FrameXML/QuestFrame.xml:263"},
         notes="Quest reward item highlight (ADD).")
    save(G, "quest-item-name-frame", tex(I + "QuestFrame\\UI-QuestItemNameFrame"), source={"path": blp_path(I + "QuestFrame\\UI-QuestItemNameFrame"), "xml": "FrameXML/QuestFrameTemplates.xml:96 (128x64 beside the 39x39 icon, -10 px)"},
         notes="The name plate beside a quest reward icon.")
    # dividers
    save(G, "horizontal-break", tex(I + "QuestFrame\\UI-HorizontalBreak"), source={"path": "Interface/QuestFrame/UI-HorizontalBreak.blp", "xml": "FrameXML/QuestFrame.xml:801 (256x32)"},
         notes="Ornamental scroll divider used on quest parchment (semi-transparent brown).")
    save(G, "dialog-divider", tex(I + "DialogFrame\\UI-DialogBox-Divider"), source={"path": "Interface/DialogFrame/UI-DialogBox-Divider.blp", "xml": "FrameXML/ReputationFrame.xml:705 (256x32)"},
         notes="Grey metal divider bar for dialog boxes (ends in a stud on the right, cut off on the left: the game lets the dialog border cover it).")
    # glows / generic highlights
    for n, f, xml, note in (("buttonhilight-square", B + "ButtonHilight-Square", "FrameXML/ItemButtonTemplate.xml:44", "Square hover glow for item and action buttons (ADD)."),
                            ("checkbuttonhilight", B + "CheckButtonHilight", "FrameXML/SpellBookFrame.xml:38", "Square 'checked' glow (ADD)."),
                            ("buttonhilight-round", B + "ButtonHilight-Round", "client", "Round hover glow (ADD)."),
                            ("chat-dock-highlight", I + "ChatFrame\\UI-ChatFrame-DockHighlight", "FrameXML/FloatingChatFrame.xml:18", "Chat dock drop highlight (ADD).")):
        save(G, n, tex(f), blend="add", source={"path": blp_path(f), "xml": xml}, notes=note)
    # small icons
    for n, f, xml, note in (("color-swatch", I + "ChatFrame\\ChatFrameColorSwatch", "FrameXML/UIDropDownMenuTemplates.xml:82", "Colour swatch (white, the game sets SetVertexColor to the colour)."),
                            ("lock-icon", I + "ChatFrame\\UI-ChatFrame-LockIcon", "client (locked chat frame)", "Lock icon."),
                            ("expand-arrow", I + "ChatFrame\\ChatFrameExpandArrow", "FrameXML/UIDropDownMenuTemplates.xml:107", "Dropdown submenu arrow."),
                            ("sort-arrow", B + "UI-SortArrow", "column headers", "Sort arrow (16x8 file, art in the left 9 px).")):
        save(G, n, tex(f), source={"path": blp_path(f), "xml": xml}, notes=note)
    for ic in ("ScrollUp", "ScrollDown", "ScrollEnd", "Chat"):
        for st in ("Up", "Down", "Disabled"):
            f = I + f"ChatFrame\\UI-ChatIcon-{ic}-{st}"
            save(G, f"chat-{ic.lower()}-{st.lower()}", tex(f), source={"path": blp_path(f), "xml": "FrameXML/FloatingChatFrame.xml / ChatFrame.xml (32x32)"},
                 notes=f"Chat frame button {ic}, {st.lower()}.")
    # cursors
    names = sorted(os.path.splitext(os.path.basename(p))[0] for k, p in RAW_IDX.items() if k.startswith("interface/cursor/") and k.endswith(".blp"))
    names.sort(key=lambda n: (n != "Point", n))
    for n in names:
        f = I + "Cursor\\" + n
        im = tex(f)
        save(G, "cursor-" + n.lower(), im, sheet=5, source={"path": blp_path(f), "decoded": "BLP2 palette with 1-bit alpha, read from the .blp (the PNG conversion lost the alpha)"},
             notes=f"Cursor {n}, 32x32. Hotspot top left (0,0) as in the client." if n == "Point" else f"Cursor {n}, 32x32.")


# --------------------------------------------------------------------------------------------
# Contact sheets

try:
    FONT = ImageFont.load_default(size=12)
except TypeError:
    FONT = ImageFont.load_default()

GREY = (128, 128, 128, 255)
DARK = (22, 22, 22, 255)


def on(bg, img):
    c = Image.new("RGBA", img.size, bg)
    c.alpha_composite(img)
    return c


def render9(img, sl, W, H, mode="repeat"):
    """CSS border-image with border widths = slices (1 CSS px per stored px)."""
    t, r, b, l = sl["top"], sl["right"], sl["bottom"], sl["left"]
    iw, ih = img.size
    f = min(1.0, W / max(1, l + r), H / max(1, t + b))  # CSS shrinks all widths when they overlap
    dt, dr, db, dl = [round(v * f) for v in (t, r, b, l)]
    out = Image.new("RGBA", (W, H))
    xs = [(0, l, 0, dl), (l, iw - r, dl, W - dr), (iw - r, iw, W - dr, W)]
    ys = [(0, t, 0, dt), (t, ih - b, dt, H - db), (ih - b, ih, H - db, H)]
    kx = (dt / t) if t else (db / b if b else 1.0)  # scale of the top/bottom edge tiles
    ky = (dl / l) if l else (dr / r if r else 1.0)  # scale of the left/right edge tiles

    def tiled(cell, dw, dh, rep_x, rep_y, sx, sy):
        tw = max(1, round(cell.width * sx)) if rep_x else dw
        th = max(1, round(cell.height * sy)) if rep_y else dh
        tile = cell if (tw, th) == cell.size else cell.resize((tw, th), Image.BILINEAR)
        o = Image.new("RGBA", (dw, dh))
        ox = ((dw - tw) // 2) % tw - tw if rep_x else 0  # CSS 'repeat' centres the tiles
        oy = ((dh - th) // 2) % th - th if rep_y else 0
        for yy in range(oy, dh, th):
            for xx in range(ox, dw, tw):
                o.paste(tile, (xx, yy))
        return o

    for ri, (sy0, sy1, dy0, dy1) in enumerate(ys):
        for ci, (sx0, sx1, dx0, dx1) in enumerate(xs):
            if sx1 <= sx0 or sy1 <= sy0 or dx1 <= dx0 or dy1 <= dy0:
                continue
            cell = img.crop((sx0, sy0, sx1, sy1))
            dw, dh = dx1 - dx0, dy1 - dy0
            if ri != 1 and ci != 1:
                part = cell if (dw, dh) == cell.size else cell.resize((dw, dh), Image.BILINEAR)
            elif mode == "stretch":
                part = cell.resize((dw, dh), Image.BILINEAR)
            elif ri == 1 and ci == 1:
                part = tiled(cell, dw, dh, True, True, kx, ky)
            elif ri == 1:  # left / right edge: repeat down
                s = dw / cell.width
                part = tiled(cell, dw, dh, False, True, s, s)
            else:  # top / bottom edge: repeat across
                s = dh / cell.height
                part = tiled(cell, dw, dh, True, False, s, s)
            out.alpha_composite(part, (dx0, dy0))
    return out


def label(d, xy, text, fill=(255, 230, 120, 255)):
    d.text(xy, text, font=FONT, fill=fill)


def shelf(items, maxw=2360, gap=14):
    """items: (w, h, draw_fn). Returns canvas."""
    x = y = 0
    rowh = 0
    pos = []
    for w, h, fn in items:
        if x + w > maxw and x > 0:
            x = 0
            y += rowh + gap
            rowh = 0
        pos.append((x, y, fn))
        x += w + gap
        rowh = max(rowh, h)
    H = y + rowh + gap
    c = Image.new("RGBA", (maxw, H), (60, 60, 60, 255))
    d = ImageDraw.Draw(c)
    for x, y, fn in pos:
        fn(c, d, x, y)
    return c


def sprite_cell(key, img, kind, sl, blend, seamless_flag=None):
    w, h = img.size
    big = w > 320 or h > 320
    if big:
        crop = img.crop((0, 0, min(w, 200), min(h, 200)))
        views = [("1x grey", on(GREY, img)), ("1x dark", on(DARK, img)),
                 ("2x px crop", on(DARK, crop.resize((crop.width * 2, crop.height * 2), Image.NEAREST))),
                 ("2x bilinear crop", on(GREY, crop.resize((crop.width * 2, crop.height * 2), Image.BILINEAR)))]
    else:
        views = [("1x", on(GREY, img)), ("1x", on(DARK, img)),
                 ("2x px", on(DARK, img.resize((w * 2, h * 2), Image.NEAREST))),
                 ("2x bilinear", on(GREY, img.resize((w * 2, h * 2), Image.BILINEAR)))]
    if kind in ("tile", "surface") and seamless_flag is not None and not big:
        rep = Image.new("RGBA", (w * 2, h * 2))
        for yy in (0, h):
            for xx in (0, w):
                rep.paste(img, (xx, yy))
        views.append(("2x2 repeat", on(GREY, rep)))
    vw = sum(v.width for _, v in views) + 6 * (len(views) - 1)
    vh = max(v.height for _, v in views)
    title = f"{key}  {w}x{h}" + (f"  {kind}" if kind not in ("sprite",) else "") + ("  ADD" if blend == "add" else "")
    if sl:
        title += f"  t{sl['top']} r{sl['right']} b{sl['bottom']} l{sl['left']}"
    tw = int(FONT.getlength(title)) + 4 if hasattr(FONT, "getlength") else len(title) * 7
    CW = max(vw, tw)

    def draw(c, d, x, y):
        label(d, (x, y), title)
        xx = x
        for i, (lab, v) in enumerate(views):
            c.alpha_composite(v, (xx, y + 16))
            if sl and i < 2:
                # slice guides on the 1x views
                gd = ImageDraw.Draw(c)
                col = (0, 255, 255, 255)
                gx0, gx1 = xx + sl["left"], xx + w - sl["right"]
                gy0, gy1 = y + 16 + sl["top"], y + 16 + h - sl["bottom"]
                for gx in (gx0, gx1):
                    if sl["left"] or sl["right"]:
                        for yy in range(y + 16, y + 16 + h, 4):
                            gd.point((gx, yy), fill=col)
                for gy in (gy0, gy1):
                    if sl["top"] or sl["bottom"]:
                        for xx2 in range(xx, xx + w, 4):
                            gd.point((xx2, gy), fill=col)
            xx += v.width + 6
    return CW, vh + 18, draw


def proof_cell(key, img, sl, boxes):
    rend = [(f"{bw}x{bh} {mode}", render9(img, sl, bw, bh, mode)) for bw, bh, mode in boxes]
    W = sum(r.width for _, r in rend) + 12 * (len(rend) - 1)
    H = max(r.height for _, r in rend) + 18

    def draw(c, d, x, y):
        label(d, (x, y), f"{key} as a box: " + ", ".join(t for t, _ in rend) + "  (1x)")
        xx = x
        for i, (_t, r) in enumerate(rend):
            c.alpha_composite(on(GREY if i % 2 == 0 else DARK, r), (xx, y + 16))
            xx += r.width + 12
    return W, H, draw


def write_sheets():
    groups = {}
    for key, (img, sheet, kind, sl) in images.items():
        g, name = key.split("/", 1)
        e = next(x for x in entries[g] if x["name"] == name)
        if g == "vcontrols":
            sheet = 11 if name.startswith("cursor-") else 10
        groups.setdefault(sheet, []).append(sprite_cell(key, img, kind, sl, e.get("blend"), e.get("seamless")))
    for key, img, sl, boxes in proofs:
        big = any(bw >= 260 and bh >= 400 for bw, bh, _ in boxes)
        groups.setdefault(12 if big else 13, []).append(proof_cell(key, img, sl, boxes))
    out = []
    n = 0
    for s in sorted(groups):
        cells = groups[s]
        # split very tall sheets
        chunk = []
        acc = 0
        for cell in cells:
            chunk.append(cell)
            acc += cell[1] * cell[0] / 2360
            if acc > 2600:
                out.append(chunk)
                chunk, acc = [], 0
        if chunk:
            out.append(chunk)
    for chunk in out:
        n += 1
        c = shelf(chunk)
        c.convert("RGB").save(os.path.join(SHEETS, f"vanilla-frames-{n}.png"), optimize=True)
    return n


def main():
    clean()
    cut_backdrops()
    cut_windows()
    cut_fills()
    cut_controls()
    for g in OUT:
        with open(MAN[g], "w") as fh:
            json.dump(entries[g], fh, indent=1)
            fh.write("\n")
    n = write_sheets()
    print(f"vframes {len(entries['vframes'])}, vcontrols {len(entries['vcontrols'])} sprites; {n} contact sheets")


if __name__ == "__main__":
    main()
