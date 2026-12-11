#!/usr/bin/env python3
"""Usage: verify.py original.docx out-dir [--no-render]
Exit 0 when structure, fidelity and identity pass and the page counts agree, otherwise 1.
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inventory
import layout as lay


def gate_detail(lines, err=""):
    """The overall percentage and the verdict of identity.py, as one line."""
    pct = next((l.split()[1] for l in lines if l.startswith("overall")), "")
    verdict = next((l.split(None, 1)[1] for l in lines if l.startswith("verdict")), "")
    return f"{pct} the same; {verdict}" if verdict else (err.strip()[:200] or "no output")


def run(*args, env=None):
    r = subprocess.run(args, capture_output=True, text=True, env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


def main():
    args = sys.argv[1:]
    render = "--no-render" not in args
    args = [x for x in args if x != "--no-render"]
    if len(args) != 2:
        sys.exit(__doc__)
    orig, out = args
    rebuilt = lay.at(out, "rebuilt.docx")
    gates = {}

    fonts = inventory.summarise(orig)["fonts"]
    missing = sorted(n for n, w in fonts.items() if ("document" in w or "headers and footers" in w) and inventory.font_available(n) is False)
    styles_only = sorted(n for n, w in fonts.items() if n not in missing and inventory.font_available(n) is False)
    detail = ("missing for the text: " + ", ".join(missing)) if missing else f"{len(fonts)} fonts named, none missing for the text"
    if styles_only:
        detail += ("; " if missing else ", but ") + "named only in styles and not installed: " + ", ".join(styles_only) + " (the text does not use them, so nothing stops)"
    gates["fonts"] = {"result": "missing" if missing else "ok", "detail": detail}

    code, text = run(sys.executable, os.path.join(HERE, "inventory.py"), orig, rebuilt)
    fails = [l for l in text.splitlines() if l.startswith("FAIL")]
    code2, text2 = run(sys.executable, os.path.join(HERE, "coverage.py"), orig)
    unhandled = [l for l in text2.splitlines() if l.startswith("UNHANDLED")]
    gates["structure"] = {"result": "pass" if code == 0 and code2 == 0 else "fail", "detail": f"{len(fails)} differences, {len(unhandled)} unhandled units", "lines": fails + unhandled}

    code, text = run(sys.executable, os.path.join(HERE, "fidelity.py"), orig, rebuilt)
    last = text.splitlines()[-1] if text else ""
    gates["fidelity"] = {"result": "pass" if code == 0 else "fail", "detail": last, "lines": [l for l in text.splitlines() if l.startswith("FAIL")]}

    code, text = run(sys.executable, os.path.join(HERE, "identity.py"), orig, rebuilt)
    lines = text.splitlines()
    gates["identity"] = {"result": "pass" if code == 0 else "fail", "detail": gate_detail(lines, text), "lines": [l for l in lines if not l.startswith("verdict")]}

    look = {"result": "not verified", "detail": "no renderer or --no-render"}
    if render and all(shutil.which(t) for t in ("soffice", "pdftoppm", "magick")):
        n = 1
        while os.path.exists(lay.at(out, f"verify-{n}")):
            n += 1
        d = lay.at(out, f"verify-{n}")
        conf = os.path.abspath(lay.at(out, "fonts.conf"))  # the stand-ins the user chose for missing fonts, used by both renders
        env = {**os.environ, "FONTCONFIG_FILE": conf} if os.path.exists(conf) else None
        code, text = run("sh", os.path.join(HERE, "render.sh"), orig, rebuilt, d, "1", "2", env=env)
        if code == 0:
            code, text = run(sys.executable, os.path.join(HERE, "pagescore.py"), os.path.join(d, "o", "original.pdf"), os.path.join(d, "r", "rebuilt.pdf"), os.path.join(d, "score"))
            s = json.loads(text.splitlines()[-1])
            same = s["pages_original"] == s["pages_rebuilt"]
            look = {"result": "pass" if same else "fail", "scores": s, "folder": f"verify-{n}",
                    "detail": f"pages {s['pages_original']} and {s['pages_rebuilt']}, identical {s['identical']}, mean {s['mean']}, median {s['median']}, worst {s['worst']} (pages {s['worst_pages']})"}
            px = subprocess.run([sys.executable, os.path.join(HERE, "pixels.py"), os.path.join(d, "o", "original.pdf"), os.path.join(d, "r", "rebuilt.pdf")], capture_output=True, text=True)
            if px.returncode == 0:
                look["pixels"] = json.loads(px.stdout.splitlines()[-1])
                look["detail"] += f"; {look['pixels']['visible_pct']:.2f}% of inked pixels the same (strict {look['pixels']['strict_pct']:.2f}%)"
            if missing:
                look["detail"] += "; rendered with stand-in fonts" if env else "; rendered with substitute fonts"
        else:
            look = {"result": "fail", "detail": "render failed: " + (text.strip().splitlines() or ["no output"])[-1]}
    gates["look"] = look

    os.makedirs(os.path.dirname(lay.at(out, "gates.json")), exist_ok=True)
    with open(lay.at(out, "gates.json"), "w", encoding="utf-8") as f:
        json.dump(gates, f, indent=1)
    for k, v in gates.items():
        print(f"{k:10s} {v['result']:12s} {v.get('detail', '')}")
    sys.exit(0 if all(gates[g]["result"] == "pass" for g in ("structure", "fidelity", "identity")) and gates["look"]["result"] != "fail" else 1)


if __name__ == "__main__":
    main()
