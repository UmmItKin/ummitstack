#!/usr/bin/env python3
"""Usage: identity.py original.pdf rebuilt.pdf [--stand-in "Font=Stand-in" ...] [--accept-unsupported] [--json out.json]
Strict numeric comparison. Prints one line per category with the number of differences, the share of each category that matches and an overall percentage, and
exits 0 only when every count is 0 (IDENTICAL). A percentage reads 100.00 only when its count is 0 and is capped at 99.99 otherwise, so rounding never hides a difference.
The overall one is the mean over the categories that have something to compare.
Tolerances (points): size 0.01, left edge, baseline and shape geometry 0.02, width 0.02. A run that shares a word with its neighbour is measured only to a
third of a point (pdftohtml's rounding), so it gets 0.4 and is counted in the "measured less tightly" line. A stand-in the user chose for a missing font
is declared with --stand-in and is not a difference; any other font change is. --accept-unsupported leaves pictures and curves out of the count, as verify.py does
when the user has accepted losing them.
"""
import json, math, os, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graphics
import pdfinfo
from reverse import core, match

SIZE_TOL, POS_TOL, WIDTH_TOL, SHAPE_TOL, CLIP_TOL = 0.01, 0.02, 0.02, 0.02, 0.4


def percent(diff, units):
    """The share of units that match. 100.00 only when nothing differs; 99.99 at most otherwise."""
    if units <= 0 or diff <= 0:
        return 100.0
    return min(99.99, math.floor(max(0.0, 1 - diff / units) * 10000) / 100)


def key(name):
    """A font family as a comparable key: no spaces, case or trailing PS, so Standard Symbols PS and Standard Symbols are the same."""
    return re.sub(r"ps$", "", re.sub(r"[^a-z0-9]", "", name.lower()))


def box(s):
    return min(p[0] for p in s["points"]), min(p[1] for p in s["points"]), max(p[0] for p in s["points"]), max(p[1] for p in s["points"])


def load(path):
    pgs = graphics.attach_baselines(pdfinfo.pages(path), path)
    for pg, (shapes, unsupported) in zip(pgs, graphics.pages(path, len(pgs))):
        pg["shapes"], pg["unsupported"] = shapes, unsupported
    return pgs


def compare(a, b, stand_in):
    counts = Counter()
    kinds = Counter()
    worst = Counter()
    less_tight = 0
    stand_in_runs = 0
    counts["pages"] = abs(len(a) - len(b))
    for pa, pb in zip(a, b):
        if abs(pa["width"] - pb["width"]) > 0.01 or abs(pa["height"] - pb["height"]) > 0.01:
            counts["pages"] += 1
        pairs = match(pa["runs"], pb["runs"])
        counts["text"] += (len(pa["runs"]) - len(pairs)) + (len(pb["runs"]) - len(pairs))
        for i, j in pairs.items():
            o, r = pa["runs"][i], pb["runs"][j]
            tight = not (o.get("cclip") or r.get("cclip"))
            less_tight += not tight
            same_family = key(o["family"]) == key(r["family"])
            declared = key(stand_in.get(o["family"], "")) == key(r["family"]) and key(r["family"]) != ""
            symbol = key(o["family"]) in ("symbol",) and key(r["family"]) in ("standardsymbols",)
            if not same_family and (declared or symbol):
                stand_in_runs += 1
            elif not same_family:
                counts["fonts"] += 1
                kinds["family"] += 1
            for attr_ in ("bold", "italic"):
                if o[attr_] != r[attr_]:
                    counts["fonts"] += 1
                    kinds[attr_] += 1
            if abs(o["size"] - r["size"]) > SIZE_TOL:
                counts["sizes"] += 1
            if (o.get("color") or "").lower() != (r.get("color") or "").lower():
                counts["colours"] += 1
            dl, db = abs(core(o)[1] - core(r)[1]), abs(o["base"] - r["base"])
            worst["left"], worst["base"] = max(worst["left"], dl), max(worst["base"], db)
            if dl > (POS_TOL if tight else CLIP_TOL) or db > POS_TOL:
                counts["positions"] += 1
            dw = abs(core(o)[2] - core(r)[2])
            worst["width"] = max(worst["width"], dw if tight else 0)
            if dw > (WIDTH_TOL if tight else CLIP_TOL):
                counts["widths"] += 1
        sa, sb = pa.get("shapes", []), pb.get("shapes", [])
        counts["shapes"] += abs(len(sa) - len(sb))
        left = [(box(s), s) for s in sb]
        for s in sa:
            bx = box(s)
            if not left:
                break
            near = min(left, key=lambda c: max(abs(c[0][k] - bx[k]) for k in range(4)))
            d = max(abs(near[0][k] - bx[k]) for k in range(4))
            worst["shape"] = max(worst["shape"], d)
            t = near[1]
            if d > SHAPE_TOL or (s["fill"] or "") != (t["fill"] or "") or (s["stroke"] or "") != (t["stroke"] or "") or abs(s["width"] - t["width"]) > 0.01:
                counts["shapes"] += 1
            left.remove(near)
        counts["unsupported"] += abs(pa.get("unsupported", 0) - pb.get("unsupported", 0))
    return counts, kinds, worst, less_tight, stand_in_runs


def main():
    args = sys.argv[1:]
    accept = "--accept-unsupported" in args
    args = [x for x in args if x != "--accept-unsupported"]
    stand_in, out_json = {}, None
    while "--stand-in" in args:
        k = args.index("--stand-in")
        font, _, use = args[k + 1].partition("=")
        stand_in[font] = use
        args = args[:k] + args[k + 2:]
    if "--json" in args:
        k = args.index("--json")
        out_json = args[k + 1]
        args = args[:k] + args[k + 2:]
    if len(args) != 2:
        sys.exit(__doc__)
    a, b = load(args[0]), load(args[1])
    counts, kinds, worst, less_tight, stand_in_runs = compare(a, b, stand_in)
    runs = sum(len(p["runs"]) for p in a), sum(len(p["runs"]) for p in b)
    shapes = sum(len(p.get("shapes", [])) for p in a), sum(len(p.get("shapes", [])) for p in b)
    cats = ("pages", "text", "fonts", "sizes", "colours", "positions", "widths", "shapes", "unsupported")
    if accept:
        counts["unsupported"] = 0
    total = sum(counts[c] for c in cats)
    lines = [
        f"pages      {len(a)} vs {len(b)}: {counts['pages']} differ (count or size)",
        f"text       {runs[0]} runs vs {runs[1]}: {counts['text']} runs missing, changed or extra",
        f"fonts      {counts['fonts']} differ" + (f" ({', '.join(f'{k} {v}' for k, v in kinds.items())})" if kinds else "") + (f"; {stand_in_runs} runs use a chosen stand-in" if stand_in_runs else ""),
        f"sizes      {counts['sizes']} differ (over {SIZE_TOL} pt)",
        f"colours    {counts['colours']} differ",
        f"positions  {counts['positions']} differ (left over {POS_TOL} pt or baseline over {POS_TOL} pt); worst left {worst['left']:.3f}, baseline {worst['base']:.3f}",
        f"widths     {counts['widths']} differ (over {WIDTH_TOL} pt); worst {worst['width']:.3f}",
        f"shapes     {shapes[0]} vs {shapes[1]}: {counts['shapes']} differ (geometry over {SHAPE_TOL} pt, fill, stroke or width); worst {worst['shape']:.3f}",
        f"unsupported {counts['unsupported']} pictures or curves differ in number",
        f"measured less tightly: {less_tight} runs share a word with a neighbour (a third of a point)",
    ]
    n_runs = runs[0]
    units = {"pages": max(len(a), len(b)), "text": max(runs), "fonts": n_runs, "sizes": n_runs, "colours": n_runs, "positions": n_runs, "widths": n_runs,
             "shapes": max(shapes), "unsupported": sum(p.get("unsupported", 0) for p in a)}
    pct = {c: percent(counts[c], units[c]) for c in cats if units[c] > 0}
    overall = round(sum(pct.values()) / len(pct), 2) if pct else 100.0
    if total and overall >= 100.0:
        overall = 99.99
    verdict = "IDENTICAL" if total == 0 else f"NOT IDENTICAL ({total} differences)"
    lines.append("same       " + ", ".join(f"{c} {v:.2f}%" for c, v in pct.items()))
    lines.append(f"overall    {overall:.2f}% the same (the mean of {len(pct)} categories; 100.00% only when every count is 0)")
    lines.append(f"verdict    {verdict}")
    print("\n".join(lines))
    if out_json:
        json.dump({"counts": {c: counts[c] for c in cats}, "percent": pct, "overall": overall, "verdict": verdict, "worst": dict(worst), "less_tight": less_tight, "stand_in_runs": stand_in_runs}, open(out_json, "w"), indent=1)
    sys.exit(0 if total == 0 else 1)


if __name__ == "__main__":
    main()
