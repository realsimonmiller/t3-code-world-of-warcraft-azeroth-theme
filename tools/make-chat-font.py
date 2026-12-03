#!/usr/bin/env python3
"""Build assets/fonts/chat-narrow.woff2: the embedded stand-in for Arial Narrow, the game's chat font.

Source: Liberation Sans Narrow Regular 1.07.4 (Red Hat, GPL v2 with the font exception, see
assets/fonts/LiberationSansNarrow-LICENSE.txt), from Debian's fonts-liberation 1:1.07.4. It has
Arial Narrow's widths, so text sets as it does in the game's chat frame. Run once; the result is
committed, so tools/build.mjs does not need Python.

    python3 -m venv ~/.venvs/fonttools && ~/.venvs/fonttools/bin/pip install fonttools brotli
    ~/.venvs/fonttools/bin/python tools/make-chat-font.py [--upem 200]

It keeps ASCII and the Nordic letters, drops hinting, kerning, layout tables and names, and
scales the em to --upem (a 200 unit em is a fifteenth of a pixel at 13 px). A character it does
not keep falls back to the next font in --fc, one character at a time. The result carries no
Red Hat name, as the licence asks of a changed copy.
"""
import argparse, os
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools import subset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets/fonts/LiberationSansNarrow-Regular.ttf")
OUT = os.path.join(ROOT, "assets/fonts/chat-narrow.woff2")
EXTRA = "æøåÆØÅäöÄÖ’“”–"

ap = argparse.ArgumentParser()
ap.add_argument("--upem", type=int, default=200)
ap.add_argument("--out", default=OUT)
a = ap.parse_args()

f = TTFont(SRC)
opts = subset.Options()
opts.layout_features = []
opts.hinting = False
opts.desubroutinize = True
opts.name_IDs = []
opts.glyph_names = False
opts.drop_tables += ["DSIG", "FFTM", "GDEF", "GPOS", "GSUB", "kern", "gasp", "meta"]
sub = subset.Subsetter(opts)
sub.populate(unicodes=list(range(0x20, 0x7F)) + [ord(c) for c in EXTRA])
sub.subset(f)
if a.upem != f["head"].unitsPerEm:
    scale_upem(f, a.upem)
f.flavor = "woff2"
f.save(a.out)
n = os.path.getsize(a.out)
print(f"{a.out}: {n} bytes, {((n + 2) // 3) * 4} base64 characters")
