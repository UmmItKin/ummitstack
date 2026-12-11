#!/usr/bin/env python3
"""Usage:
  fonts.py suggest ORIGINAL.docx
      Print JSON: the fonts the text uses that are not installed, each with the closest installed stand-in and how it was chosen.
  fonts.py apply OUT-DIR CHOICE [FONT=STAND-IN ...]
      CHOICE is substitute (renders use the stand-ins), installed (the user installed the real fonts) or continue (renders use the default fallback).
      Writes OUT-DIR/check/fonts.json and, for substitute, OUT-DIR/check/fonts.conf (read only by render.sh; the file keeps the real font names), and records the decision with run.py.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inventory
import layout as lay

TWINS = {"Calibri": "Carlito", "Cambria": "Caladea", "Arial": "Liberation Sans", "Times New Roman": "Liberation Serif",
         "Courier New": "Liberation Mono", "Helvetica": "Liberation Sans", "Consolas": "Inconsolata"}
KINDS = (("monospace", r"mono|console|courier|code|typewriter"), ("serif", r"serif|times|cambria|georgia|garamond|palatino|book|roman"))


# tried in this order before the system default: families whose widths sit close to common Office fonts (Liberation Mono has Courier New's and Lucida Console's 0.6 em advance)
PREFER = {"sans-serif": ("Carlito", "Noto Sans", "Open Sans", "Liberation Sans"), "serif": ("Caladea", "Liberation Serif", "Noto Serif"),
          "monospace": ("Liberation Mono", "DejaVu Sans Mono", "Noto Sans Mono")}


def installed_family(query):
    for name in PREFER.get(query, ()):
        if inventory.font_available(name):
            return name
    out = subprocess.run(["fc-match", "-f", "%{family}", query], capture_output=True, text=True, timeout=10).stdout
    return out.split(",")[0].strip()


def suggest_for(name):
    twin = TWINS.get(name)
    if twin and inventory.font_available(twin):
        return {"font": name, "stand_in": twin, "how": "free look-alike with the same metrics" if name != "Consolas" else "free look-alike, similar but not the same widths"}
    kind = next((k for k, pattern in KINDS if re.search(pattern, name, re.I)), "sans-serif")
    return {"font": name, "stand_in": installed_family(kind), "how": f"closest installed {kind} font by type; widths can differ, so line breaks and page breaks can move"}


def missing_text_fonts(path):
    fonts = inventory.summarise(path)["fonts"]
    return sorted(n for n, where in fonts.items() if ("document" in where or "headers and footers" in where) and inventory.font_available(n) is False)


def conf(pairs):
    rules = "".join(f'<match target="pattern"><test qual="any" name="family"><string>{a}</string></test>'
                    f'<edit name="family" mode="assign" binding="same"><string>{b}</string></edit></match>' for a, b in pairs)
    return ('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
            '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>' + rules + "</fontconfig>\n")


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "suggest":
        print(json.dumps({"missing": [suggest_for(n) for n in missing_text_fonts(a[1])]}, indent=1))
    elif len(a) >= 3 and a[0] == "apply" and a[2] in ("substitute", "installed", "continue"):
        out, choice = a[1], a[2]
        pairs = [x.split("=", 1) for x in a[3:] if "=" in x]
        if choice == "substitute":
            bad = [b for _, b in pairs if not inventory.font_available(b)]
            if not pairs or bad:
                sys.exit("error: substitute needs FONT=STAND-IN pairs, and every stand-in must be installed" + (f" (not installed: {', '.join(bad)})" if bad else ""))
            os.makedirs(os.path.dirname(lay.at(out, "fonts.conf")), exist_ok=True)
            open(lay.at(out, "fonts.conf"), "w", encoding="utf-8").write(conf(pairs))
        json.dump({"choice": choice, "stand_ins": {x: y for x, y in pairs}}, open(lay.at(out, "fonts.json"), "w", encoding="utf-8"), indent=1)
        note = ", ".join(f"{x} for {y}" for y, x in pairs)
        subprocess.run([sys.executable, os.path.join(HERE, "run.py"), "font", out, choice, note], check=True)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
