#!/usr/bin/env python3
"""Usage:
  fonts.py suggest ORIGINAL.pdf
      Print JSON: the fonts the text uses that are not installed, each with the closest stand-in that Typst can find and how it was chosen.
  fonts.py apply OUT-DIR CHOICE [FONT=STAND-IN ...]
      CHOICE is substitute (the rebuild uses the stand-ins), installed (the user installed the real fonts) or continue (the rebuild uses the automatic stand-ins).
      Writes OUT-DIR/check/fonts.json, which reverse.py and verify.py read, and records the decision with run.py.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as lay
import pdfinfo

TWINS = {"Calibri": "Carlito", "Cambria": "Caladea", "Arial": "Liberation Sans", "Times New Roman": "Liberation Serif",
         "Courier New": "Liberation Mono", "Helvetica": "Liberation Sans", "Consolas": "Inconsolata", "Symbol": "Standard Symbols PS"}
KINDS = (("monospace", r"mono|console|courier|code|typewriter"), ("serif", r"serif|times|cambria|georgia|garamond|palatino|book|roman"))
PREFER = {"sans-serif": ("Carlito", "Noto Sans", "Open Sans", "Liberation Sans"), "serif": ("Caladea", "Liberation Serif", "Noto Serif"),
          "monospace": ("Liberation Mono", "DejaVu Sans Mono", "Noto Sans Mono")}


def typst_fonts():
    r = subprocess.run(["typst", "fonts"], capture_output=True, text=True)
    return {l.strip().lower(): l.strip() for l in r.stdout.splitlines() if l.strip()}


def text_families(pdf):
    return sorted({r["family"] for pg in pdfinfo.pages(pdf) for r in pg["runs"]})


def missing_text_fonts(pdf):
    return [f for f in text_families(pdf) if pdfinfo.installed(f)]


def suggest_for(name, known):
    twin = TWINS.get(name)
    if twin and twin.lower() in known:
        return {"font": name, "stand_in": known[twin.lower()], "how": "free look-alike" + (" with the same metrics" if name in ("Calibri", "Cambria", "Arial", "Times New Roman", "Courier New") else "")}
    kind = next((k for k, pattern in KINDS if re.search(pattern, name, re.I)), "sans-serif")
    for cand in PREFER[kind]:
        if cand.lower() in known:
            return {"font": name, "stand_in": known[cand.lower()], "how": f"closest installed {kind} font by type; widths can differ, so a longer or shorter line can move"}
    return {"font": name, "stand_in": "", "how": "no stand-in that Typst can find; ask the user to install one"}


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "suggest":
        known = typst_fonts()
        print(json.dumps({"missing": [suggest_for(n, known) for n in missing_text_fonts(a[1])]}, indent=1))
    elif len(a) >= 3 and a[0] == "apply" and a[2] in ("substitute", "installed", "continue"):
        out, choice = a[1], a[2]
        pairs = [x.split("=", 1) for x in a[3:] if "=" in x]
        if choice == "substitute":
            known = typst_fonts()
            bad = [b for _, b in pairs if b.lower() not in known]
            if not pairs or bad:
                sys.exit("error: substitute needs FONT=STAND-IN pairs, and every stand-in must be a font Typst can find (typst fonts)" + (f"; not found: {', '.join(bad)}" if bad else ""))
        os.makedirs(os.path.dirname(lay.at(out, "fonts.json")), exist_ok=True)
        json.dump({"choice": choice, "stand_ins": {x: y for x, y in pairs}}, open(lay.at(out, "fonts.json"), "w", encoding="utf-8"), indent=1)
        subprocess.run([sys.executable, os.path.join(HERE, "run.py"), "font", out, choice, ", ".join(f"{y} for {x}" for x, y in pairs)], check=True)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
