#!/usr/bin/env python3
"""Usage: pixels.py original.pdf rebuilt.pdf [--dpi 100]
Prints one JSON line: of the pixels that carry ink (are not near-white) in either file, the share that are the same, over every page, drawn at --dpi.
Whitespace is left out on purpose: a mostly white page would otherwise score 99 percent however wrong its text is.
The pages are drawn with pdftocairo, which does not hint glyphs. pdftoppm hints a simple TrueType font but not a CID one, so it drew the same letters about a quarter
thinner in the original than in a rebuild that embeds the font another way, and the score then measured the renderer, not the layout.
visible_pct counts a pixel as different when a channel differs by more than 16 percent (a difference the eye can see); strict_pct counts any difference at all
(the edges of letters differ by a few pixels when a font is embedded from another copy). A page the other file lacks counts as entirely different. A percentage
reads 100.00 only when no pixel differs and is capped at 99.99 otherwise. all_pixels_pct is the share over every pixel, shown only so the dilution is visible.
"""
import glob, json, math, os, re, subprocess, sys, tempfile


def percent(diff, total):
    if total <= 0 or diff <= 0:
        return 100.0
    return min(99.99, math.floor(max(0.0, 1 - diff / total) * 10000) / 100)


def render(pdf, prefix, dpi):
    subprocess.run(["pdftocairo", "-png", "-r", str(dpi), pdf, prefix], check=True)
    return {int(re.search(r"-(\d+)\.png$", f).group(1)): f for f in glob.glob(prefix + "-*.png")}


def size(png):
    w, h = subprocess.run(["magick", "identify", "-format", "%w %h", png], capture_output=True, text=True, check=True).stdout.split()
    return int(w) * int(h)


def ink(a, b):
    """How many pixels are not near-white in the darker of the two pages."""
    r = subprocess.run(["magick", a, b, "-compose", "darken", "-composite", "-colorspace", "Gray", "-threshold", "95%", "-negate", "-format", "%[fx:round(mean*w*h)]", "info:"],
                       capture_output=True, text=True)
    return int(float(r.stdout.strip() or 0))


def differing(a, b, fuzz):
    r = subprocess.run(["magick", "compare", "-metric", "AE", *(["-fuzz", fuzz] if fuzz else []), a, b, "null:"], capture_output=True, text=True)
    m = re.match(r"\s*([0-9.eE+]+)", r.stderr)
    return int(float(m.group(1))) if m else size(a)


def main():
    args = sys.argv[1:]
    dpi = 100
    if "--dpi" in args:
        k = args.index("--dpi")
        dpi = int(args[k + 1])
        args = args[:k] + args[k + 2:]
    if len(args) != 2:
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as d:
        pa, pb = render(args[0], os.path.join(d, "o"), dpi), render(args[1], os.path.join(d, "r"), dpi)
        total = inked = visible = strict = 0
        per_page = {}
        for n in sorted(set(pa) | set(pb)):
            if n in pa and n in pb:
                px, i, v, s = size(pa[n]), ink(pa[n], pb[n]), differing(pa[n], pb[n], "16%"), differing(pa[n], pb[n], None)
            else:
                px = size(pa[n] if n in pa else pb[n])
                i = v = s = px
            i = max(i, v, s)  # a differing pixel is part of the ink even if both pages are faint there
            total, inked, visible, strict = total + px, inked + i, visible + v, strict + s
            per_page[n] = percent(v, i)
    print(json.dumps({"pages_original": len(pa), "pages_rebuilt": len(pb), "dpi": dpi, "pixels": total, "ink_pixels": inked, "visible_pct": percent(visible, inked),
                      "strict_pct": percent(strict, inked), "all_pixels_pct": percent(visible, total),
                      "worst_page": min(per_page, key=per_page.get) if per_page else None, "worst_page_pct": min(per_page.values()) if per_page else None}))


if __name__ == "__main__":
    main()
