#!/usr/bin/env python3
"""Usage: typ_build.py NAME.md layout.json adjust.json doc.typ
Writes doc.typ from the edited NAME.md (in a run folder: <name>.md, template/layout.json, template/adjust.json, template/doc.typ). layout.json holds every run with its position and font, adjust.json the corrections found when the file was first rebuilt
(per run: dx, dy, tracking; per page: how to draw shapes) and the order of the runs in the .md. Each text line of the .md is the text of one run, in that order, with
<!-- page N --> before each page's lines. A line count that does not match is refused, so no line lands on the wrong run. This file has no other dependency, so
build.sh can run it from the shared engine folder.
"""
import json, sys

SYMBOL_FAMILIES = ("Symbol", "Standard Symbols PS", "Standard Symbols")  # the last is how the PDF name of the stand-in reads
# Standard Symbols PS, the free stand-in for Symbol, keeps the bullet where the Symbol encoding does (U+00B7), not at U+2022
TO_STAND_IN = str.maketrans("\u2022", "\u00b7")
FROM_STAND_IN = str.maketrans("\u00b7", "\u2022")
SPACE_EM = 0.25
EMPTY = "<!-- empty -->"


def norm_text(r):
    """The visible text, with the stand-in symbol font's bullet read as the original's, so a stand-in does not look like an edit."""
    t = r["text"].strip()
    return t.translate(FROM_STAND_IN) if r["family"] in SYMBOL_FAMILIES else t


def core(r):
    """The visible text with its exact left edge and width. The edges come from the word boxes (pdfinfo.attach_core); a space is only estimated for a run with no word of its own."""
    t = r["text"].strip()
    if "cleft" in r:
        return t, r["cleft"], r["cwidth"]
    lead, trail = len(r["text"]) - len(r["text"].lstrip()), len(r["text"]) - len(r["text"].rstrip())
    return t, r["left"] + lead * SPACE_EM * r["size"], r["width"] - (lead + trail) * SPACE_EM * r["size"]


def q(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'




def typ(layout, adj, maps, texts=None):
    """texts maps (page, run) to the text to write; without it every run keeps its own."""
    out = ['#set text(top-edge: "bounds", bottom-edge: "bounds")']
    for n, pg in enumerate(layout):
        if n == 0:
            out.append(f'#set page(width: {pg["width"]}pt, height: {pg["height"]}pt, margin: 0pt)')
        else:
            out.append("#pagebreak()")
        ax, bx, ay, by = maps[n]
        for s in pg.get("shapes", []):
            pts = [(round((x - bx) / ax, 3), round((y - by) / ay, 3)) for x, y in s["points"]]
            segs = [f"curve.move(({pts[0][0]}pt, {pts[0][1]}pt))"] + [f"curve.line(({x}pt, {y}pt))" for x, y in pts[1:]]
            if s["closed"]:
                segs.append("curve.close()")
            stroke = f'{s["width"]}pt + rgb("{s["stroke"]}")' if s["stroke"] else "none"
            fill = f'rgb("{s["fill"]}")' if s["fill"] else "none"
            out.append(f'#place(top + left, curve(stroke: {stroke}, fill: {fill}, {", ".join(segs)}))')
        for i, r in enumerate(pg["runs"]):
            dx, dy, tr = adj.get((n, i), (0, 0, 0))
            fam = [q(r["stand_in"] if r.get("stand_in") else r["family"])]  # only the stand-in when there is one, or Typst warns about the missing family on every build
            color = f'rgb("{r["color"]}")' if r.get("color") and r["color"] != "#000000" else "black"
            args = f'font: ({", ".join(fam)}), size: {r["size"]}pt, fill: {color}'
            if r["bold"]:
                args += ', weight: "bold"'
            if r["italic"]:
                args += ', style: "italic"'
            if tr:
                args += f", tracking: {tr:.4f}pt"
            out.append(f'#place(top + left, dx: {core(r)[1] + dx:.2f}pt, dy: {r["top"] + dy:.2f}pt, text({args})[#{q(visible(r, texts, n, i))}])')
    return "\n".join(out) + "\n"




def visible(r, texts, n, i):
    t = texts[(n, i)] if texts and (n, i) in texts else r["text"].strip()
    return t.translate(TO_STAND_IN) if r.get("stand_in") == "Standard Symbols PS" else t


def read_md(path, layout, order):
    """The edited text per run. Raises SystemExit when a page has a different number of lines than runs."""
    pages, cur = {}, None
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("<!-- page ") and line.endswith(" -->"):
            cur = int(line[10:-4]) - 1
            pages[cur] = []
        elif cur is not None and line.strip():
            pages[cur].append("" if line.strip() == EMPTY else line.strip())
    texts = {}
    for n, pg in enumerate(layout):
        lines, idx = pages.get(n, []), order[n]
        if len(lines) != len(idx):
            sys.exit(f"{os.path.basename(path)} page {n + 1} has {len(lines)} text lines but the page has {len(idx)} runs; keep one line per run (write {EMPTY} to blank one)")
        for i, t in zip(idx, lines):
            texts[(n, i)] = t
    return texts


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    md, lay, adj_path, out = sys.argv[1:]
    layout = json.load(open(lay, encoding="utf-8"))
    a = json.load(open(adj_path, encoding="utf-8"))
    adj = {tuple(int(x) for x in k.split(",")): tuple(v) for k, v in a["adj"].items()}
    maps = {int(k): v for k, v in a["maps"].items()}
    open(out, "w", encoding="utf-8").write(typ(layout, adj, maps, read_md(md, layout, a["order"])))


if __name__ == "__main__":
    main()
