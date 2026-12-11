#!/usr/bin/env python3
"""Usage: report_html.py OUT-DIR
Write OUT-DIR/report.html from a closed run: the gates, the identity counts, the font decisions, the original and rebuilt pages with the
differing pixels marked, and the build steps. One file, no scripts, nothing fetched. Exit 1 unless run.json says the run is complete.
"""
import base64, glob, html, io, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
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


def load(out, name, default):
    p = os.path.join(out, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def table(head, rows):
    return "<table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


def png64(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def pages_section(out):
    folders = sorted(glob.glob(os.path.join(out, "verify-*")), key=lambda p: int(p.rsplit("-", 1)[1]))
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
    ref, built = os.path.join(out, "reference.docx"), os.path.join(out, "rebuilt.docx")
    ident = subprocess.run([sys.executable, os.path.join(HERE, "identity.py"), ref, built, "--json", os.path.join(out, ".identity.json")], capture_output=True, text=True)
    counts = load(out, ".identity.json", {}).get("counts", {})
    try:
        os.remove(os.path.join(out, ".identity.json"))
    except FileNotFoundError:
        pass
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

    body.append("<h2>Gates</h2>" + table(["Gate", "Result", "Detail"], [(e(g), e(v.get("result", "")), e(v.get("detail", ""))) for g, v in gates.items()]))
    body.append("<h2>Identity counts</h2><p>Every count is a number of differences between the original and the rebuild; the rebuild is identical only when all are 0.</p>"
                + table(["Category", "Differences"], [(e(k), f'<span class="n">{v}</span>') for k, v in counts.items()]) + f"<pre>{e(ident.stdout)}</pre>")

    missing = [l for l in open(os.path.join(out, "inventory-original.txt"), encoding="utf-8").read().splitlines() if l.startswith("MISSING FONTS")] if os.path.exists(os.path.join(out, "inventory-original.txt")) else []
    rows = [(e(f), e(s)) for f, s in (fonts.get("stand_ins") or {}).items()]
    body.append("<h2>Fonts</h2>" + (f"<p>{e(missing[0])}</p>" if missing else "<p>No font used by the text is missing.</p>")
                + (f"<p>Decision: <b>{e(decision.get('choice', 'none recorded'))}</b>" + (f" ({e(decision['note'])})" if decision.get("note") else "") + ".</p>" if decision or fonts_missing else "")
                + (table(["Font in the file", "Stand-in used for renders"], rows) + "<p>The file keeps the real font names; the stand-ins were used only for the renders on this page.</p>" if rows else ""))

    body.append("<h2>Pages</h2>" + pages_section(out))

    script = open(os.path.join(out, "build.sh"), encoding="utf-8").read() if os.path.exists(os.path.join(out, "build.sh")) else ""
    files = [(e(n), f"{os.path.getsize(os.path.join(out, n)):,}") for n in sorted(os.listdir(out)) if os.path.isfile(os.path.join(out, n)) and not n.startswith(".")]
    body.append("<h2>Build</h2><p>Edit <code>doc.md</code>, then run <code>sh build.sh</code> in the run folder. The template is <code>reference.docx</code> (the original's styles, page setup, headers and footers); "
                "<code>build.lua</code> and <code>postprocess.py</code> come from the shared engine.</p>"
                f"<pre>{e(script)}</pre><p>Run folder: <code>{e(os.path.abspath(out))}</code></p>" + table(["File", "Bytes"], files))
    body.append("<h2>Findings</h2>" + (table(["Id", "Severity", "Area", "Evidence", "State"], [(e(f["id"]), e(f["severity"]), e(f["area"]), e(f["evidence"]), e(f["state"] + (": " + f["reason"] if f.get("reason") else ""))) for f in findings]) if findings else "<p>None.</p>"))
    body.append("<h2>Phases</h2>" + table(["Phase", "State", "Note"], [(e(p["id"]), e(p["state"]), e(p.get("note", ""))) for p in run["phases"]]))
    page = f"<!doctype html><html lang='en'><meta charset='utf-8'><title>Reverse report for {e(run['input'])}</title><style>{CSS}</style><body><main>{''.join(body)}</main></body></html>\n"
    open(os.path.join(out, "report.html"), "w", encoding="utf-8").write(page)
    print(f"wrote {os.path.join(out, 'report.html')}")


if __name__ == "__main__":
    main()
