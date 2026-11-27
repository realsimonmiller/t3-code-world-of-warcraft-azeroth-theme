#!/usr/bin/env python3
"""Build assets/fonts/azeroth-ui.woff2: the embedded stand-in for Friz Quadrata.

Source: Artifika Regular (SIL OFL 1.1, assets/fonts/OFL.txt), the closest open face to the
game's Friz Quadrata in width, weight and its small flared serifs. Run once; the result is
committed, so tools/build.mjs does not need Python.

    python3 -m venv /tmp/fv && /tmp/fv/bin/pip install fonttools brotli
    /tmp/fv/bin/python tools/make-font.py [--upem 1000]

What it does:
  1. Redraws the capital I. Artifika's I has one flag top left and one foot bottom right,
     exactly like its lowercase l, so "I added" reads "l added". The new I is the old one
     plus its mirror image with shortened serifs: a plain serifed stem, as in Friz Quadrata.
  2. Keeps ASCII plus the Nordic and typographic characters the theme needs.
  3. Drops hinting, kerning, layout tables and names, and scales the em to --upem
     (coarser coordinates compress better; invisible at text sizes).
"""
import argparse, os, sys
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools import subset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets/fonts/Artifika-Regular.ttf")
OUT = os.path.join(ROOT, "assets/fonts/azeroth-ui.woff2")
EXTRA = "æøåÆØÅäöüÄÖÜéèáíóú’“”–—…•·"

ap = argparse.ArgumentParser()
ap.add_argument("--upem", type=int, default=1000)
ap.add_argument("--out", default=OUT)
ap.add_argument("--kern", action="store_true")
a = ap.parse_args()

f = TTFont(SRC)
glyf, hmtx = f["glyf"], f["hmtx"]

# 1. the capital I
pts = list(glyf["I"].getCoordinates(glyf)[0])
xs = sorted(x for x, _ in pts)
stemL, stemR = 257, 492                      # the stem's edges in the source outline
assert stemL in xs and stemR in xs, "Artifika's I changed; check the stem edges"
K = 0.62                                     # serif length kept
def squeeze(x):
    if x < stemL: return stemL - (stemL - x) * K
    if x > stemR: return stemR + (x - stemR) * K
    return x
half = [(squeeze(x), y) for x, y in pts]
axis = stemL + stemR                         # mirror about the stem's centre
mirror = [(axis - x, y) for x, y in reversed(half)]
pen = TTGlyphPen(None)
flags = list(glyf["I"].flags)
def draw(points, onoff):
    # rebuild a quadratic contour from points and their on-curve flags
    from fontTools.pens.pointPen import SegmentToPointPen
    pp = pen
    # use the point-pen interface through a tiny adapter
    from fontTools.pens.pointPen import PointToSegmentPen
    p2s = PointToSegmentPen(pp)
    p2s.beginPath()
    for (x, y), on in zip(points, onoff):
        p2s.addPoint((round(x), round(y)), segmentType="qcurve" if on else None)
    p2s.endPath()
draw(half, flags)
draw(mirror, list(reversed(flags)))
newI = pen.glyph()
glyf["I"] = newI
newI.recalcBounds(glyf)
side = 70
shift = side - newI.xMin
if shift:
    newI.coordinates.translate((shift, 0)); newI.recalcBounds(glyf)
hmtx["I"] = (newI.xMax + side, side)

# 2 and 3. subset
opts = subset.Options()
opts.layout_features = ["kern"] if a.kern else []
opts.hinting = False
opts.desubroutinize = True
opts.name_IDs = []
opts.notdef_outline = True
opts.glyph_names = False
opts.drop_tables += ["DSIG", "FFTM", "GDEF", "meta", "gasp"] + ([] if a.kern else ["GPOS", "GSUB", "kern"])
sub = subset.Subsetter(opts)
sub.populate(unicodes=list(range(0x20, 0x7F)) + [ord(c) for c in EXTRA])
sub.subset(f)
if a.upem != f["head"].unitsPerEm:
    scale_upem(f, a.upem)
f.flavor = "woff2"
f.save(a.out)
n = os.path.getsize(a.out)
hh, os2, head = f["hhea"], f["OS/2"], f["head"]
print(f"{a.out}: {n} bytes, {((n + 2) // 3) * 4} base64 characters")
print(f"upem {head.unitsPerEm} ascent {hh.ascent} descent {hh.descent} lineGap {hh.lineGap} xHeight {os2.sxHeight} capHeight {os2.sCapHeight}")
