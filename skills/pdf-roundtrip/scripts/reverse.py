#!/usr/bin/env python3
"""Usage: reverse.py input.pdf [out-dir] [--allow-substitute-fonts]
Without out-dir the run goes in ~/.pdf-roundtrip/runs/<name> (a new -2, -3 folder when that one is taken); PDF_ROUNDTRIP_HOME replaces ~/.pdf-roundtrip. The shared
helper typ_build.py is installed in <home>/engine, so a run folder holds only its own data and a short build.sh. The root of the run folder gets only
<name>.md (edit it) and <name>.pdf (the rebuilt file); layout.py lists where everything else goes.
Fonts: when out-dir holds a fonts.json (written by fonts.py apply), its stand-ins are used; without one, a font used by the text that is not installed stops the run.
Exit 2: the PDF has no text layer. Exit 3: a font used by the text is not installed and there is neither a fonts.json nor --allow-substitute-fonts.
"""
import json, os, shlex, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import graphics
import layout as lay
import pdfinfo

from typ_build import EMPTY, SYMBOL_FAMILIES, TO_STAND_IN, FROM_STAND_IN, SPACE_EM, norm_text, core, q, typ  # the text-to-Typst half, also installed in the shared engine

TRACK_MAX = 0.6


def shape_map(width, height, cache={}):
    """How a PDF Typst writes comes back from the extractor for this page size. On a page with a fractional size (A4 is 595.38 pt wide) the extracted numbers are stretched a little,
    so a shape drawn at its extracted coordinates would be stretched twice. A probe with two squares at known places gives the line x' = a x + b for each axis."""
    key = (width, height)
    if key not in cache:
        pts = ((50.0, 50.0), (width - 60.0, height - 60.0))
        squares = "".join(f"#place(top + left, curve(stroke: none, fill: black, curve.move(({x}pt, {y}pt)), curve.line(({x + 2}pt, {y}pt)), curve.line(({x + 2}pt, {y + 2}pt)), curve.line(({x}pt, {y + 2}pt)), curve.line(({x}pt, {y}pt)), curve.close()))\n" for x, y in pts)
        with tempfile.TemporaryDirectory() as d:
            src, pdf = os.path.join(d, "probe.typ"), os.path.join(d, "probe.pdf")
            open(src, "w").write(f"#set page(width: {width}pt, height: {height}pt, margin: 0pt)\n" + squares)
            compile_typ(src, pdf)
            found = sorted(((min(p[0] for p in s["points"]), min(p[1] for p in s["points"])) for s in graphics.pages(pdf, 1)[0][0]))
        if len(found) != 2:
            cache[key] = (1.0, 0.0, 1.0, 0.0)
        else:
            ax = (found[1][0] - found[0][0]) / (pts[1][0] - pts[0][0])
            ay = (found[1][1] - found[0][1]) / (pts[1][1] - pts[0][1])
            cache[key] = (ax, found[0][0] - ax * pts[0][0], ay, found[0][1] - ay * pts[0][1])
    return cache[key]


def compile_typ(src, pdf):
    r = subprocess.run(["typst", "compile", src, pdf], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("typst failed: " + r.stderr.strip()[:400])


def match(orig, rebuilt):
    used, pairs = set(), {}
    for i, o in enumerate(orig):
        best = None
        for j, r in enumerate(rebuilt):
            if j in used or norm_text(r) != norm_text(o):
                continue
            d = abs(r["left"] - o["left"]) + abs(r["top"] - o["top"])
            if best is None or d < best[0]:
                best = (d, j)
        if best:
            used.add(best[1])
            pairs[i] = best[1]
    return pairs


def calibrate(layout, src, pdf, maps, rounds=6):
    """Rebuild, measure every run in the rebuilt PDF with the same extractor, and move each run by what is left, until nothing moves. Returns the corrections."""
    adj = {}
    for _ in range(rounds):
        open(src, "w", encoding="utf-8").write(typ(layout, adj, maps))
        compile_typ(src, pdf)
        rebuilt = graphics.attach_baselines(pdfinfo.pages(pdf), pdf)
        moved = False
        for n, pg in enumerate(layout):
            if n >= len(rebuilt):
                break
            for i, j in match(pg["runs"], rebuilt[n]["runs"]).items():
                o, r = pg["runs"][i], rebuilt[n]["runs"][j]
                dx, dy, tr = adj.get((n, i), (0, 0, 0))
                _, ol, ow = core(o)
                _, rl, rw = core(r)
                ndx, ndy = dx + (ol - rl), dy + (o["base"] - r["base"])
                chars = len(o["text"].strip()) - 1
                ntr = max(-TRACK_MAX, min(TRACK_MAX, tr + (ow - rw) / chars)) if chars >= 2 else 0
                if abs(ndx - dx) > 0.004 or abs(ndy - dy) > 0.004 or abs(ntr - tr) > 0.0005:
                    moved = True
                adj[(n, i)] = (ndx, ndy, ntr)
        if not moved:
            break
    open(src, "w", encoding="utf-8").write(typ(layout, adj, maps))
    compile_typ(src, pdf)
    return adj


def reading_indices(runs):
    """The indices of the runs of a page in reading order: top to bottom, then left to right. the .md has one line per run in this order."""
    return sorted(range(len(runs)), key=lambda k: (round(runs[k]["top"] / 3), runs[k]["left"]))


def free_folder(home, name):
    out, n = os.path.join(home, "runs", name), 1
    while os.path.exists(out):
        n += 1
        out = os.path.join(home, "runs", f"{name}-{n}")
    return out


def main():
    args = [a for a in sys.argv[1:] if a != "--allow-substitute-fonts"]
    allow = len(args) != len(sys.argv) - 1
    if len(args) not in (1, 2):
        sys.exit(__doc__)
    pdf = args[0]
    home = os.environ.get("PDF_ROUNDTRIP_HOME") or os.path.join(os.path.expanduser("~"), ".pdf-roundtrip")
    out = args[1] if len(args) == 2 else free_folder(home, os.path.splitext(os.path.basename(pdf))[0])
    name = os.path.splitext(os.path.basename(pdf))[0]
    md, rebuilt = os.path.join(out, name + ".md"), os.path.join(out, name + ".pdf")
    if os.path.realpath(rebuilt) == os.path.realpath(pdf):
        sys.exit(f"{out} is the folder of the input, and the rebuilt {name}.pdf would overwrite it; choose another directory")
    # a folder from init holds only the empty folders and the state files; anything else is an earlier run
    used = [f for f in (os.listdir(out) if os.path.isdir(out) else []) if f not in lay.DIRS] + \
           [os.path.relpath(lay.at(out, n), out) for n in ("layout.json", "adjust.json", "original.pdf", "build.sh", "doc.typ") if os.path.exists(lay.at(out, n))]
    if used:
        sys.exit(f"{out} already holds files from an earlier run ({', '.join(sorted(set(used))[:4])}); choose a new directory")
    layout = graphics.attach_baselines(pdfinfo.pages(pdf), pdf)
    if not any(p["runs"] for p in layout):
        print("the PDF has no text layer (pages are pictures); this skill does not read those", file=sys.stderr)
        sys.exit(2)
    decided = {}
    fj = lay.at(out, "fonts.json")
    if os.path.exists(fj):
        decided = json.load(open(fj, encoding="utf-8")).get("stand_ins", {})
    stand = {f: pdfinfo.installed(f) for f in {r["family"] for p in layout for r in p["runs"]}}
    changed = {f: decided.get(f) or s for f, s in stand.items() if s}
    if changed:
        print("fonts used by the text that are not installed (the stand-in is what is used):", file=sys.stderr)
        for f, s in sorted(changed.items()):
            print(f"  {f} -> {s}", file=sys.stderr)
        if not allow and not os.path.exists(fj):
            print("stopping: run fonts.py suggest, ask the user, then fonts.py apply; or run again with --allow-substitute-fonts", file=sys.stderr)
            sys.exit(3)
    for p in layout:
        for r in p["runs"]:
            r["stand_in"] = changed.get(r["family"], "")
    shapes = graphics.pages(pdf, len(layout))
    for pg, (s, unsupported) in zip(layout, shapes):
        pg["shapes"], pg["unsupported"] = s, unsupported
    if any(u for _, u in shapes):
        print(f"note: {sum(u for _, u in shapes)} curves or pictures are not redrawn (see unsupported in layout.json)", file=sys.stderr)
    os.makedirs(out, exist_ok=True)
    lay.make_dirs(out)
    os.makedirs(os.path.join(home, "engine"), exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    engine = os.path.join(home, "engine", "typ_build.py")
    if not os.path.exists(engine) or open(engine, "rb").read() != open(os.path.join(here, "typ_build.py"), "rb").read():
        shutil.copyfile(os.path.join(here, "typ_build.py"), engine)
    shutil.copyfile(pdf, lay.at(out, "original.pdf"))
    json.dump(layout, open(lay.at(out, "layout.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    maps = {n: shape_map(pg["width"], pg["height"]) for n, pg in enumerate(layout)}
    adj = calibrate(layout, lay.at(out, "doc.typ"), rebuilt, maps)
    order = [reading_indices(pg["runs"]) for pg in layout]
    json.dump({"adj": {f"{n},{i}": list(v) for (n, i), v in adj.items()}, "maps": {str(n): list(m) for n, m in maps.items()}, "order": order},
              open(lay.at(out, "adjust.json"), "w"), indent=1)
    with open(md, "w", encoding="utf-8") as f:
        for n, pg in enumerate(layout, 1):
            f.write(f"<!-- page {n} -->\n")
            for i in order[n - 1]:
                f.write((pg["runs"][i]["text"].strip() or EMPTY) + "\n")
            f.write("\n")
    # the home used now is the default inside build.sh, so it runs from anywhere; PDF_ROUNDTRIP_HOME still overrides it. build.sh sits in the root of the run folder and works from anywhere.
    script = lay.at(out, "build.sh")
    with open(script, "w") as f:
        f.write(f'#!/bin/sh\ne=${{PDF_ROUNDTRIP_HOME:-{os.path.abspath(home)}}}/engine; [ -f "$e/typ_build.py" ] || {{ echo "build.sh: the shared engine is not in $e; set PDF_ROUNDTRIP_HOME to the folder that holds engine/" >&2; exit 1; }}\n'
                f'cd "$(dirname "$0")" && python3 "$e/typ_build.py" {shlex.quote(name + ".md")} template/layout.json template/adjust.json template/doc.typ && typst compile template/doc.typ {shlex.quote(name + ".pdf")}\n')
    os.chmod(script, 0o755)
    print(f"run folder: {out}")
    print(f"  edit:    {md}")
    print(f"  rebuild: {script}")
    print(f"  open:    {rebuilt}")


if __name__ == "__main__":
    main()
