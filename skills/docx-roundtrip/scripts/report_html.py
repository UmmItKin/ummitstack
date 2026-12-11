#!/usr/bin/env python3
"""Usage: report_html.py OUT-DIR
Write OUT-DIR/report/report.html from a closed run: the gates, the identity counts, the font decisions, the original and rebuilt pages with the
differing pixels marked, and the build steps. One file, no scripts, nothing fetched. Exit 1 unless run.json says the run is complete.
"""
import base64, glob, html, io, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as lay
MAX_PAGES = 60
DPI = "45"
CSS = """body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1b1f24}
main{max-width:1100px;margin:0 auto;padding:24px}h1{margin:0 0 4px}h2{margin:32px 0 8px;border-bottom:1px solid #c9cfd6;padding-bottom:4px}
.banner{padding:14px 18px;border-radius:8px;font-size:18px;font-weight:600;margin:16px 0}.ok{background:#d9f2e1;color:#14532d}.bad{background:#fde2e1;color:#7f1d1d}.warn{background:#fff1cc;color:#6b4b00}
table{border-collapse:collapse;width:100%;background:#fff}th,td{border:1px solid #d5dae0;padding:6px 10px;text-align:left;vertical-align:top}th{background:#eef1f4}
td.n{text-align:right;font-variant-numeric:tabular-nums}code,pre{font:13px ui-monospace,monospace;background:#eef1f4;border-radius:4px}pre{padding:10px;overflow:auto}code{padding:1px 4px}
.pages details{background:#fff;border:1px solid #d5dae0;border-radius:6px;margin:6px 0;padding:6px 10px}summary{cursor:pointer;font-weight:600}
.row{display:flex;gap:8px;overflow:auto}.row figure{margin:6px 0}.row img{border:1px solid #888;max-height:420px}.row figcaption{font-size:12px;color:#555}
@media(prefers-color-scheme:dark){body{background:#14171a;color:#e6e8eb}table,.pages details{background:#1c2024}th{background:#252a30}th,td{border-color:#38404a}code,pre{background:#252a30}.ok{background:#12351f;color:#bff0cf}.bad{background:#4a1a19;color:#fcc}.warn{background:#4a3a0c;color:#ffe4a0}}"""


def e(x):
    return html.escape(str(x), quote=True)


FOLDERS = {"template": "what the rebuild is made from: reference.docx, extra styles, media (do not edit)",
           "data": "the pieces Pandoc cannot carry, read while building (do not edit)", "check": "the evidence: gates, coverage, inventory, font decision, run state",
           "report": "REPORT.md and this page"}


def tree_rows(out):
    """The run folder as rows: the root files first, then each folder with its files (a verify-N folder and media are one row each)."""
    rows = []
    for f in sorted(x for x in os.listdir(out) if os.path.isfile(os.path.join(out, x))):
        rows.append((e(f), "the text to edit" if f.endswith(".md") else "run this to rebuild" if f.endswith(".sh") else "the rebuilt file", f"{os.path.getsize(os.path.join(out, f)):,}"))
    for d in sorted(x for x in os.listdir(out) if os.path.isdir(os.path.join(out, x))):
        rows.append((f"<b>{e(d)}/</b>", e(FOLDERS.get(d, "")), ""))
        for dp, dns, fns in os.walk(os.path.join(out, d)):
            for sub in [x for x in dns if x.startswith("verify-") or x in ("media", "shapes")]:
                n = sum(len(z) for _, _, z in os.walk(os.path.join(dp, sub)))
                what = "one render of the original and the rebuild" if sub.startswith("verify-") else "pictures from the original" if sub == "media" else "floating shapes kept as XML"
                rows.append((e(os.path.relpath(os.path.join(dp, sub), out) + "/"), what, f"{n} files"))
            dns[:] = sorted(x for x in dns if not (x.startswith("verify-") or x in ("media", "shapes")))
            for f in sorted(fns):
                p = os.path.join(dp, f)
                rows.append((e(os.path.relpath(p, out)), "", f"{os.path.getsize(p):,}"))
    return rows


def load(out, name, default):
    p = lay.at(out, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def table(head, rows):
    return "<table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


def png64(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def pages_section(out):
    folders = sorted(glob.glob(lay.at(out, "verify-*")), key=lambda p: int(p.rsplit("-", 1)[1]))
    if not folders or not shutil.which("pdftoppm"):
        return "<p>The pages were not rendered in this run, so there is no page comparison.</p>"
    try:
        from PIL import Image, ImageChops
    except ImportError:
        return "<p>Pillow is not installed, so the page comparison is left out.</p>"
    d = folders[-1]
    po, pr = os.path.join(d, "o", "original.pdf"), os.path.join(d, "r", "rebuilt.pdf")
    if not (os.path.exists(po) and os.path.exists(pr)):
        return "<p>The rendered PDFs of the last verify folder are missing.</p>"
    tmp = tempfile.mkdtemp()
    try:
        subprocess.run(["pdftoppm", "-r", DPI, "-png", po, os.path.join(tmp, "o")], check=True)
        subprocess.run(["pdftoppm", "-r", DPI, "-png", pr, os.path.join(tmp, "r")], check=True)
        a, b = sorted(glob.glob(os.path.join(tmp, "o-*.png"))), sorted(glob.glob(os.path.join(tmp, "r-*.png")))
        items = []
        for n, (x, y) in enumerate(zip(a, b), 1):
            ia, ib = Image.open(x).convert("RGB"), Image.open(y).convert("RGB")
            if ia.size != ib.size:
                ib = ib.resize(ia.size)
            mask = ImageChops.difference(ia, ib).convert("L").point([0] * 21 + [255] * 235)
            items.append((n, ia, ib, mask, mask.histogram()[255]))
        differing = [i for i in items if i[4]]
        shown = (differing + [i for i in items if not i[4]])[:MAX_PAGES]
        out_html = [f"<p>{len(items) - len(differing)} of {len(items)} pages are identical at {DPI} dpi (a pixel counts when it differs by more than 20 of 255). "
                    f"The last render is <code>{e(os.path.basename(d))}</code>.</p>"]
        if len(a) != len(b):
            out_html.append(f'<div class="banner bad">The page counts differ: {len(a)} original, {len(b)} rebuilt.</div>')
        for n, ia, ib, mask, count in sorted(shown):
            diff = Image.new("RGB", ia.size, (255, 255, 255))
            diff.paste((220, 30, 30), mask=mask)
            row = "".join(f"<figure><img alt='' src='{png64(im)}'><figcaption>{c}</figcaption></figure>" for im, c in ((ia, "original"), (ib, "rebuilt"), (diff, "differing pixels")))
            out_html.append(f"<details{' open' if count else ''}><summary>Page {n}: {'identical' if not count else f'{count} pixels differ'}</summary><div class='row'>{row}</div></details>")
        if len(items) > len(shown):
            out_html.append(f"<p>{len(items) - len(shown)} more identical pages are not drawn.</p>")
        return '<div class="pages">' + "".join(out_html) + "</div>"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = sys.argv[1]
    run = load(out, "run.json", None)
    if run is None or run.get("run_status") != "complete":
        sys.exit("error: the run is not complete; close it with run.py report first")
    findings = load(out, "findings.json", [])
    fonts = load(out, "fonts.json", {})
    ref, built = lay.at(out, "reference.docx"), lay.at(out, "rebuilt.docx")
    tmp_json = os.path.join(tempfile.mkdtemp(), "identity.json")
    ident = subprocess.run([sys.executable, os.path.join(HERE, "identity.py"), ref, built, "--json", tmp_json], capture_output=True, text=True)
    ident_json = json.load(open(tmp_json, encoding="utf-8")) if os.path.exists(tmp_json) else {}
    counts, percents, overall = ident_json.get("counts", {}), ident_json.get("percent", {}), ident_json.get("overall")
    shutil.rmtree(os.path.dirname(tmp_json), ignore_errors=True)
    identical = ident.returncode == 0
    gates = run.get("gates", {})
    look = gates.get("look", {})
    fonts_missing = gates.get("fonts", {}).get("result") == "missing"
    decision = run.get("font_decision") or {}

    if identical and look.get("result") == "pass" and not fonts_missing:
        banner = ('ok', "Identical: every count is 0 and the rendered pages match.")
    elif identical and fonts_missing:
        banner = ('warn', f"Identical under stand-in fonts: every count is 0, but fonts are missing here (decision: {e(decision.get('choice', 'none recorded'))}), so Word may lay it out differently.")
    elif identical:
        banner = ('warn', "Every count is 0, but the look gate did not pass.")
    else:
        banner = ('bad', f"Not identical: {sum(counts.values())} differences counted.")
    body = [f"<h1>Reverse report for {e(run['input'])}</h1><p>Profile {e(run['profile'])}, fix rounds {e(run['rounds'])}, status {e(run['run_status'])}.</p>",
            f'<div class="banner {banner[0]}">{banner[1]}</div>']

    px = gates.get("look", {}).get("pixels")
    rows = [("Structure (the identity categories below)", f"{overall:.2f}%" if overall is not None else "not measured")]
    rows += [("Look, differences you can see", f"{px['visible_pct']:.2f}%"), ("Look, any difference at all", f"{px['strict_pct']:.2f}%")] if px else [("Look", "not measured (no render in this run)")]
    body.append("<h2>How much is the same</h2>" + table(["Measure", "Same"], rows)
                + "<p>Structure is the mean over the identity categories of the share of units that match; it reads 100.00% only when every count is 0. "
                  "Look is the share of pixels that carry ink in either version and are the same, with the pages drawn at 100 dpi by pdftocairo; white paper is left out, because it would hide differences. "
                  "A figure below 100.00% is never rounded up to it.</p>")
    body.append("<h2>Gates</h2>" + table(["Gate", "Result", "Detail"], [(e(g), e(v.get("result", "")), e(v.get("detail", ""))) for g, v in gates.items()]))
    body.append("<h2>Identity counts</h2><p>Every count is a number of differences between the original and the rebuild; the rebuild is identical only when all are 0.</p>"
                + table(["Category", "Differences", "Same"], [(e(k), f'<span class="n">{v}</span>', f"{percents[k]:.2f}%" if k in percents else "") for k, v in counts.items()]) + f"<pre>{e(ident.stdout)}</pre>")

    missing = [l for l in open(lay.at(out, "inventory-original.txt"), encoding="utf-8").read().splitlines() if l.startswith("MISSING FONTS")] if os.path.exists(lay.at(out, "inventory-original.txt")) else []
    rows = [(e(f), e(s)) for f, s in (fonts.get("stand_ins") or {}).items()]
    body.append("<h2>Fonts</h2>" + (f"<p>{e(missing[0])}</p>" if missing else "<p>No font used by the text is missing.</p>")
                + (f"<p>Decision: <b>{e(decision.get('choice', 'none recorded'))}</b>" + (f" ({e(decision['note'])})" if decision.get("note") else "") + ".</p>" if decision or fonts_missing else "")
                + (table(["Font in the file", "Stand-in used for renders"], rows) + "<p>The file keeps the real font names; the stand-ins were used only for the renders on this page.</p>" if rows else ""))

    body.append("<h2>Pages</h2>" + pages_section(out))

    script = open(lay.at(out, "build.sh"), encoding="utf-8").read() if os.path.exists(lay.at(out, "build.sh")) else ""
    md = os.path.basename(lay.at(out, "doc.md"))
    body.append(f"<h2>Build</h2><p>Edit <code>{e(md)}</code> in the root of the run folder, then run <code>build.sh</code>. The template is <code>template/reference.docx</code> (the original's styles, page setup, headers and footers); "
                "<code>build.lua</code> and <code>postprocess.py</code> come from the shared engine.</p>"
                f"<pre>{e(script)}</pre><p>Run folder: <code>{e(os.path.abspath(out))}</code></p>")
    body.append("<h2>Files</h2>" + table(["Path", "What it is", "Bytes"], tree_rows(out)))
    body.append("<h2>Findings</h2>" + (table(["Id", "Severity", "Area", "Evidence", "State"], [(e(f["id"]), e(f["severity"]), e(f["area"]), e(f["evidence"]), e(f["state"] + (": " + f["reason"] if f.get("reason") else ""))) for f in findings]) if findings else "<p>None.</p>"))
    body.append("<h2>Phases</h2>" + table(["Phase", "State", "Note"], [(e(p["id"]), e(p["state"]), e(p.get("note", ""))) for p in run["phases"]]))
    page = f"<!doctype html><html lang='en'><meta charset='utf-8'><title>Reverse report for {e(run['input'])}</title><style>{CSS}</style><body><main>{''.join(body)}</main></body></html>\n"
    os.makedirs(os.path.dirname(lay.at(out, "report.html")), exist_ok=True)
    open(lay.at(out, "report.html"), "w", encoding="utf-8").write(page)
    print(f"wrote {lay.at(out, 'report.html')}")


if __name__ == "__main__":
    main()
