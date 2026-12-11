#!/usr/bin/env python3
"""Usage: verify.py original.pdf out-dir [--no-render] [--accept-unsupported]
Exit 0 when structure, fidelity and identity pass and the look gate did not fail. Stand-in fonts are read from out-dir/fonts.json when it exists.
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graphics
import layout as lay
import pdfinfo


def gate_detail(lines, err=""):
    """The overall percentage and the verdict of identity.py, as one line."""
    pct = next((l.split()[1] for l in lines if l.startswith("overall")), "")
    verdict = next((l.split(None, 1)[1] for l in lines if l.startswith("verdict")), "")
    return f"{pct} the same; {verdict}" if verdict else (err.strip()[:200] or "no output")


def main():
    args = sys.argv[1:]
    render, accept = "--no-render" not in args, "--accept-unsupported" in args
    args = [a for a in args if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    orig, out = args
    rebuilt = lay.at(out, "rebuilt.pdf")
    gates = {}
    facts = pdfinfo.facts(orig)
    # only the fonts the text really uses count: a PDF can embed a font (Calibri in a Word export) that no run uses
    chosen = json.load(open(lay.at(out, "fonts.json"), encoding="utf-8")).get("stand_ins", {}) if os.path.exists(lay.at(out, "fonts.json")) else {}
    swapped = {f: chosen.get(f) or s for f in facts["text_families"] if (s := pdfinfo.installed(f))}
    gates["fonts"] = {"result": "missing" if swapped else "ok",
                      "detail": ("not installed, stand-in used: " + ", ".join(f"{k} -> {v}" for k, v in sorted(swapped.items()))) if swapped else f"{len(facts['text_families'])} fonts used by the text, all installed"}

    shapes = graphics.pages(orig, facts["pages"])
    unsupported = sum(u for _, u in shapes)
    notes = []
    if not sum(facts["runs_per_page"]):
        notes.append("no text layer")
    if unsupported and not accept:
        notes.append(f"{unsupported} curves or pictures that are not redrawn")
    if facts["links"] and not accept:
        notes.append(f"{facts['links']} links that are not kept")
    if facts["form"] and not accept:
        notes.append("form fields that are not kept")
    if facts["encrypted"]:
        notes.append("encrypted")
    gates["structure"] = {"result": "fail" if notes else "pass", "detail": "; ".join(notes) or f"{facts['pages']} pages, text layer present, {sum(len(s) for s, _ in shapes)} line shapes", "lines": notes}

    r = subprocess.run([sys.executable, os.path.join(HERE, "fidelity.py"), orig, rebuilt] + (["--accept-unsupported"] if accept else []), capture_output=True, text=True)
    lines = r.stdout.strip().splitlines()
    gates["fidelity"] = {"result": "pass" if r.returncode == 0 else "fail", "detail": lines[-1] if lines else r.stderr.strip()[:200], "lines": [l for l in lines if l.startswith("FAIL")]}

    idc = [sys.executable, os.path.join(HERE, "identity.py"), orig, rebuilt] + [x for k, v in swapped.items() for x in ("--stand-in", f"{k}={v}")] + (["--accept-unsupported"] if accept else [])
    r = subprocess.run(idc, capture_output=True, text=True)
    lines = r.stdout.strip().splitlines()
    gates["identity"] = {"result": "pass" if r.returncode == 0 else "fail", "detail": gate_detail(lines, r.stderr), "lines": [l for l in lines if not l.startswith("verdict")]}

    look = {"result": "not verified", "detail": "no renderer or --no-render"}
    if render and shutil.which("pdftoppm") and shutil.which("magick"):
        n = 1
        while os.path.exists(lay.at(out, f"verify-{n}")):
            n += 1
        d = lay.at(out, f"verify-{n}")
        os.makedirs(d)
        r = subprocess.run([sys.executable, os.path.join(HERE, "pagescore.py"), orig, rebuilt, os.path.join(d, "score")], capture_output=True, text=True)
        if r.returncode == 0:
            s = json.loads(r.stdout.splitlines()[-1])
            look = {"result": "pass" if s["pages_original"] == s["pages_rebuilt"] else "fail", "scores": s, "folder": f"verify-{n}",
                    "detail": f"pages {s['pages_original']} and {s['pages_rebuilt']}, identical {s['identical']}, mean {s['mean']}, median {s['median']}, worst {s['worst']} (pages {s['worst_pages']})"}
            px = subprocess.run([sys.executable, os.path.join(HERE, "pixels.py"), orig, rebuilt], capture_output=True, text=True)
            if px.returncode == 0:
                look["pixels"] = json.loads(px.stdout.splitlines()[-1])
                look["detail"] += f"; {look['pixels']['visible_pct']:.2f}% of inked pixels the same (strict {look['pixels']['strict_pct']:.2f}%)"
            if swapped:
                look["detail"] += "; rendered with stand-in fonts"
    gates["look"] = look
    gates["env"] = {t: (subprocess.run([t, "--version"], capture_output=True, text=True).stdout.splitlines() or ["?"])[0] for t in ("typst",) if shutil.which(t)}
    gates["env"]["pdftotext"] = (subprocess.run(["pdftotext", "-v"], capture_output=True, text=True).stderr.splitlines() or ["?"])[0]
    os.makedirs(os.path.dirname(lay.at(out, "gates.json")), exist_ok=True)
    json.dump(gates, open(lay.at(out, "gates.json"), "w"), indent=1)
    for k in ("fonts", "structure", "fidelity", "identity", "look"):
        print(f"{k:10s} {gates[k]['result']:12s} {gates[k].get('detail', '')}")
    sys.exit(0 if all(gates[g]["result"] == "pass" for g in ("structure", "fidelity", "identity")) and gates["look"]["result"] != "fail" else 1)


if __name__ == "__main__":
    main()
