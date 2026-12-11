#!/usr/bin/env python3
"""Usage: pdfinfo.py file.pdf [--out OUT-DIR]
Prints the facts of a PDF as JSON. With --out it also writes them to OUT-DIR/check/inventory-original.txt, so no path has to be typed in a redirect.
"""
import html, json, os, re, subprocess, sys
import xml.etree.ElementTree as ET


ZOOM = 3  # pdftohtml stops scaling above 3


def run(*args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{args[0]} failed: {r.stderr.strip()[:200]}")
    return r.stdout


def clean_family(name):
    name = re.sub(r"^[A-Z]{6}\+", "", name).split("-")[0].split(",")[0]
    name = re.sub(r"(PSMT|MT|PS)$", "", name)
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).strip()


def fonts(pdf):
    out, seen = [], set()
    for line in run("pdffonts", pdf).splitlines()[2:]:
        m = re.match(r"(\S+)\s+.*?\s(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+\s*$", line)
        if m and (fam := clean_family(m.group(1))) not in seen:
            seen.add(fam)
            out.append({"family": fam, "embedded": m.group(2) == "yes"})
    return out


def installed(family):
    got = run("fc-match", "-f", "%{family}", family).split(",")[0].strip()
    return None if got.lower() == family.lower() else got


def word_boxes(pdf):
    """Every word of every page with six decimals, from pdftotext. pdftohtml rounds to a third of a point, which hides small errors."""
    xml = run("pdftotext", "-bbox", pdf, "-")
    return [[(float(a), float(b), float(c), float(d)) for a, b, c, d in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">', pg)]
            for pg in re.split(r"<page ", xml)[1:]]


def attach_core(result, words):
    """Give each run the exact left edge and width of its visible text (cleft, cwidth) from the words inside it, so leading and trailing spaces need no guess. A word that
    crosses into a neighbouring run (a word split over two runs) is clipped to this run: its far side is then only as exact as the run's own edge, which pdftohtml
    rounds to a third of a point, and the run is marked cclip so a report can say so. A run with no word of its own keeps the estimate."""
    for pg, ws in zip(result, words):
        for r in pg["runs"]:
            lo, hi = r["left"], r["left"] + r["width"]
            edges, clipped = [], False
            for w in ws:
                if not (r["top"] - 1 <= (w[1] + w[3]) / 2 <= r["top"] + r["height"] + 1):
                    continue
                overlap = min(w[2], hi) - max(w[0], lo)
                if overlap < min(0.5, 0.3 * (w[2] - w[0])):
                    continue
                cut = w[0] < lo - 0.4 or w[2] > hi + 0.4
                clipped = clipped or cut
                edges.append((max(w[0], lo) if cut else w[0], min(w[2], hi) if cut else w[2]))
            if edges:
                left, right = min(e[0] for e in edges), max(e[1] for e in edges)
                r["cleft"], r["cwidth"] = round(left, 3), round(right - left, 3)
                if clipped:
                    r["cclip"] = True


def pages(pdf):
    root = ET.fromstring(run("pdftohtml", "-xml", "-i", "-zoom", str(ZOOM), "-stdout", pdf).split("?>", 1)[1].replace("<!DOCTYPE pdf2xml SYSTEM \"pdf2xml.dtd\">", ""))
    spec = {f.get("id"): (clean_family(f.get("family")), round(float(f.get("size")) / ZOOM, 2), f.get("color")) for f in root.iter("fontspec")}
    sizes = [(float(a), float(b)) for a, b in re.findall(r"Page\s+\d+ size:\s+([\d.]+) x ([\d.]+) pts", run("pdfinfo", "-f", "1", "-l", "100000", pdf))]
    result = []
    for k, pg in enumerate(root.iter("page")):
        runs = []
        for t in pg.iter("text"):
            text = "".join(t.itertext())
            if not text.strip():
                continue
            fam, size, color = spec[t.get("font")]
            z = lambda k: round(float(t.get(k)) / ZOOM, 2)
            runs.append({"text": text, "left": z("left"), "top": z("top"), "width": z("width"), "height": z("height"), "family": fam, "size": size, "color": color,
                         "bold": t.find(".//b") is not None, "italic": t.find(".//i") is not None})
        w, h = sizes[k] if k < len(sizes) else (float(pg.get("width")) / ZOOM, float(pg.get("height")) / ZOOM)
        result.append({"width": round(w, 2), "height": round(h, 2), "runs": runs})
    attach_core(result, word_boxes(pdf))
    return result


def links(pdf):
    return len(re.findall(r"<a href=", run("pdftohtml", "-xml", "-i", "-zoom", "1", "-stdout", pdf)))


def facts(pdf):
    info = run("pdfinfo", pdf)
    get = lambda k: (re.search(rf"^{k}:\s*(.*)$", info, re.M) or [None, ""])[1].strip()
    pg = pages(pdf)
    return {"pages": len(pg), "tagged": get("Tagged") == "yes", "encrypted": get("Encrypted").startswith("yes"), "form": get("Form") not in ("", "none"), "links": links(pdf),
            "runs_per_page": [len(p["runs"]) for p in pg], "text_families": sorted({r["family"] for p in pg for r in p["runs"]}), "fonts": [dict(f, stand_in=installed(f["family"]) or "") for f in fonts(pdf)], "images": max(0, len(run("pdfimages", "-list", pdf).splitlines()) - 2)}


if __name__ == "__main__":
    a = sys.argv[1:]
    out_dir = None
    if "--out" in a:
        k = a.index("--out")
        out_dir, a = a[k + 1], a[:k] + a[k + 2:]
    if len(a) != 1:
        sys.exit(__doc__)
    text = json.dumps(facts(a[0]), indent=1)
    print(text)
    if out_dir:
        import layout as lay
        os.makedirs(os.path.dirname(lay.at(out_dir, "inventory-original.txt")), exist_ok=True)
        open(lay.at(out_dir, "inventory-original.txt"), "w", encoding="utf-8").write(text + "\n")
