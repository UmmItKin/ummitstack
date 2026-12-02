#!/usr/bin/env python3
"""Usage: report.py [-o out.html] < report.json   (prints the output path)
"""
import base64, datetime, hashlib, html, json, os, struct, sys

CSS = """
:root{color-scheme:dark;--bg:#0d1117;--panel:#161b22;--text:#bbbbbb;--dim:#9ca3af;--faint:#6b7280;
--line:rgba(125,125,125,.3);--line-strong:rgba(82,82,82,.7);--link:#fff;
--ok:#34d399;--warn:#eab308;--err:#f87171;
--sans:"Google Sans Flex","Google Sans",Roboto,"Noto Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
--mono:"Google Sans Code","Google Sans Mono","JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;min-height:100vh;position:relative;background:var(--bg);color:var(--text);
font:16px/1.7 var(--sans);-webkit-font-smoothing:antialiased}
body::before{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;
background:linear-gradient(90deg,#0d1117 22px,transparent 1%) 50%,
linear-gradient(#0d1117 22px,transparent 1%) 50%,#2f353c;
background-position:center center;background-size:24px 24px;
mask-image:linear-gradient(0deg,transparent 5%,#000)}
a{color:var(--link);text-decoration:none;border-bottom:1px solid var(--line);transition:border-color .2s}
a:hover{border-color:rgba(125,125,125,.8)}
:focus-visible{outline:2px solid var(--link);outline-offset:2px}
header,main,footer{max-width:48rem;margin:0 auto;padding-left:1.5rem;padding-right:1.5rem}
header{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1rem;padding-top:1.5rem;padding-bottom:1.5rem}
header .brand{font-weight:700;font-size:1.25rem;color:var(--link)}
header .repo{opacity:.5}
header a{margin-left:auto;opacity:.7;border-bottom:none;transition:opacity .2s}
header a:hover{opacity:1}
main{padding-bottom:4rem}
h1{margin:2rem 0 1.5rem;font-size:2.25rem;font-weight:800;line-height:1.11;color:inherit}
section{margin:2.5rem 0 0;padding-top:1.5rem;border-top:1px solid var(--line)}
section h2{margin:0 0 1rem;font-size:1.5rem;font-weight:700;line-height:1.33}
.verdict{margin-top:1rem;padding-top:0;border-top:0;border-left:3px solid var(--line-strong);
padding-left:1rem}
.verdict.ok{border-left-color:var(--ok)}.verdict.warn{border-left-color:var(--warn)}
.verdict.err{border-left-color:var(--err)}
.verdict strong{display:block;font-size:1.5rem;font-weight:800;line-height:1.2}
.verdict.ok strong{color:var(--ok)}.verdict.warn strong{color:var(--warn)}
.verdict.err strong{color:var(--err)}
.verdict p{margin:.35rem 0 0;color:var(--dim)}
.verdict code{font:13px var(--mono);background:rgba(115,115,115,.15);border-radius:.25rem;padding:.15em .4em}
.chips{display:flex;flex-wrap:wrap;gap:.5rem}
.chip{display:inline-flex;align-items:center;gap:.35rem;padding:.25rem .6rem;border-radius:.25rem;
background:rgba(115,115,115,.15);font-size:.8125rem;line-height:1;white-space:nowrap}
.chip b{font-weight:600}
.chip.add,.chip.pass{color:var(--ok)}.chip.del,.chip.fail{color:var(--err)}
.chip.pending{color:var(--warn)}
table{width:100%;border-collapse:collapse;font-size:.875rem;line-height:1.7}
th,td{padding:.55rem .7rem;text-align:left;vertical-align:top;border-bottom:1px solid rgba(136,136,136,.13)}
th{padding-top:0;color:var(--dim);font-weight:600}
.sev{display:inline-block;padding:.15rem .8rem;border-radius:.25rem;font-size:.75rem;font-weight:600}
.sev.high{background:rgba(248,81,73,.15);color:var(--err)}
.sev.med{background:rgba(234,179,8,.15);color:var(--warn)}
.sev.low{background:rgba(52,211,153,.15);color:var(--ok)}
.sev.info{background:rgba(115,115,115,.15);color:var(--dim)}
code,pre{font-family:var(--mono)}
.findings .file{font:12px var(--mono);color:var(--faint);margin:.15rem 0}
.shots{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:1rem;align-items:start}
.cmps{width:min(76rem,calc(100vw - 3rem));margin-left:50%;transform:translateX(-50%)}
.cmp{position:relative;border:1px solid var(--line);border-radius:.375rem;background:var(--panel);margin:0 0 1.5rem;padding:1rem;text-align:center}
.cmp h3{margin:0 0 1rem;font-size:1rem;font-weight:600;text-align:left}
.cmp h3 .sev{margin-left:.5rem}
.cmp .mode{position:absolute;opacity:0;pointer-events:none}
.cmp .mode+label{display:inline-block;padding:.3rem .9rem;border:1px solid var(--line);border-radius:.375rem;
margin:0 .15rem;font-size:.8125rem;color:var(--dim);cursor:pointer}
.cmp .mode:checked+label{background:rgba(115,115,115,.25);color:var(--link)}
.cmp .mode:focus-visible+label{outline:2px solid var(--link);outline-offset:2px}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;align-items:start;margin-top:1rem}
.two.one{grid-template-columns:minmax(0,1fr)}
.side b{display:block;margin-bottom:.4rem;font-size:.875rem}
.side.before b{color:var(--err)}.side.after b{color:var(--ok)}
.side img{display:block;max-width:100%;height:auto;margin:0 auto;border:1px solid var(--line)}
.side.before img{border-color:var(--err)}.side.after img{border-color:var(--ok)}
.side .dim{margin-top:.4rem;font:12px var(--mono);color:var(--faint)}
.over{display:none;margin-top:1rem}
.swipe:checked~.over,.onion:checked~.over{display:block}
.swipe:checked~.two,.onion:checked~.two{display:none}
.over input{width:min(24rem,100%);accent-color:var(--link)}
.ends{display:flex;justify-content:space-between;width:min(24rem,100%);margin:0 auto .75rem;font-size:.75rem}
.ends :first-child{color:var(--err)}.ends :last-child{color:var(--ok)}
.stage{--p:50;position:relative;margin:0 auto;overflow:hidden;border:1px solid var(--line)}
.layer{position:absolute;inset:0;background:var(--panel)}
.layer img{display:block;height:auto}
.swipe:checked~.over .layer.after{clip-path:inset(0 0 0 calc(var(--p)*1%))}
.swipe:checked~.over .stage::after{content:"";position:absolute;top:0;bottom:0;left:calc(var(--p)*1%);
width:2px;margin-left:-1px;background:var(--link);box-shadow:0 0 0 1px #000}
.onion:checked~.over .layer.after{opacity:calc(var(--p)/100)}
@media(max-width:640px){.two{grid-template-columns:minmax(0,1fr)}}
figure{margin:0;border:1px solid var(--line);border-radius:.375rem;overflow:hidden;background:var(--panel)}
figure img{display:block;width:100%;height:auto}
figcaption{padding:.5rem .75rem;font-size:.8125rem;color:var(--dim)}
details{border:1px solid var(--line);border-radius:.375rem;margin:.75rem 0;overflow:hidden}
summary{cursor:pointer;display:flex;flex-wrap:wrap;align-items:baseline;gap:.6rem;
padding:.55rem .8rem;background:rgba(115,115,115,.08);font-weight:500}
summary .stats{margin-left:auto;font:12px var(--mono);color:var(--faint)}
pre{margin:0;overflow:auto;background:var(--panel);font-size:12.5px;line-height:1.6}
.dl{display:block;padding:0 .9rem;white-space:pre-wrap;word-break:break-word}
.dl.add{background:rgba(52,211,153,.09);color:#7ee2b8}
.dl.del{background:rgba(248,81,73,.09);color:#f0a3a0}
.dl.hunk{color:#8b949e;padding-top:.25rem}
footer{border-top:1px solid rgba(82,82,82,.5);padding-top:1rem;padding-bottom:2rem;font-size:.8125rem}
footer .meta{font:12px var(--mono);opacity:.5;margin-top:.35rem}
"""

JS = """document.querySelectorAll(".over").forEach(function(o){
var r=o.querySelector("input"),s=o.querySelector(".stage");
function set(){s.style.setProperty("--p",r.value)}
r.addEventListener("input",set);set()});"""
CSP = ("default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'sha256-%s'"
       % base64.b64encode(hashlib.sha256(JS.encode()).digest()).decode())
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}

VERDICTS = {
    "good": ("ok", "Good to go"),
    "caution": ("warn", "Caution"),
    "blocked": ("err", "Blocked"),
}
CHECK_MARK = {"pass": "✓", "fail": "✗", "pending": "…"}


def esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def diff_html(text):
    out = []
    for line in (text or "").split("\n"):
        cls = ""
        if line.startswith("+") and not line.startswith("+++"):
            cls = "add"
        elif line.startswith("-") and not line.startswith("---"):
            cls = "del"
        elif line.startswith("@@"):
            cls = "hunk"
        out.append('<span class="dl %s">%s</span>' % (cls, esc(line) or "&nbsp;"))
    return "".join(out)


def image_size(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
        return struct.unpack(">II", raw[16:24])
    if raw[:6] in (b"GIF87a", b"GIF89a") and len(raw) >= 10:
        return struct.unpack("<HH", raw[6:10])
    if raw[:2] == b"\xff\xd8":
        i = 2
        while i + 9 <= len(raw) and raw[i] == 0xFF:
            if raw[i + 1] in range(0xC0, 0xD0) and raw[i + 1] not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", raw[i + 5:i + 9])
                return width, height
            i += 2 + struct.unpack(">H", raw[i + 2:i + 4])[0]
    return None


def load_image(path):
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except (OSError, TypeError):
        return None
    mime = MIME.get(os.path.splitext(str(path))[1].lower(), "image/png")
    size = image_size(raw)
    return {"src": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii")),
            "size": size if size and all(size) else None, "bytes": len(raw)}


def side_html(name, label, path, image):
    if not image:
        return '<div class="side %s"><b>%s</b><div class="dim">Missing image: %s</div></div>' % (name, label, esc(path))
    dims = "W: %dpx | H: %dpx | " % image["size"] if image["size"] else ""
    return ('<div class="side %s"><b>%s</b><img src="%s" alt="%s"><div class="dim">%s%.1f KB</div></div>'
            % (name, label, image["src"], label, dims, image["bytes"] / 1024))


def comparison_html(index, item):
    paths = {"before": item.get("before"), "after": item.get("after")}
    images = {k: load_image(v) for k, v in paths.items() if v}
    labels = {"before": "Before" if paths["after"] else "Deleted", "after": "After" if paths["before"] else "Added"}
    sides = "".join(side_html(k, labels[k], paths[k], images[k]) for k in images)
    both = len(images) == 2 and all(images.values())
    tag = ""
    if both and images["before"]["src"] == images["after"]["src"]:
        tag = '<span class="sev info">No change</span>'
    out = ['<div class="cmp"><h3>%s%s</h3>' % (esc(item.get("caption")), tag)]
    two = '<div class="two%s">%s</div>' % ("" if len(images) == 2 else " one", sides)
    if both and all(i["size"] for i in images.values()):
        for n, (mode, label) in enumerate((("side", "2-up"), ("swipe", "Swipe"), ("onion", "Onion skin"))):
            out.append('<input class="mode %s" type="radio" name="m%d" id="m%d-%d"%s><label for="m%d-%d">%s</label>'
                       % (mode, index, index, n, " checked" if n == 0 else "", index, n, label))
        width = max(i["size"][0] for i in images.values())
        height = max(i["size"][1] for i in images.values())
        layers = "".join('<div class="layer %s"><img src="%s" alt="%s" style="width:%.4f%%"></div>'
                         % (k, images[k]["src"], labels[k], images[k]["size"][0] * 100 / width) for k in images)
        out.append(two)
        out.append('<div class="over"><input type="range" min="0" max="100" value="50" aria-label="Compare before and after">'
                   '<div class="ends"><span>Before</span><span>After</span></div>'
                   '<div class="stage" style="max-width:%dpx;aspect-ratio:%d/%d">%s</div></div>'
                   % (width, width, height, layers))
    else:
        out.append(two)
    out.append("</div>")
    return "".join(out)


def render(report):
    verdict = str(report.get("verdict", "caution"))
    vcls, vlabel = VERDICTS.get(verdict, VERDICTS["caution"])
    stats = report.get("stats") or {}
    checks = report.get("checks") or []
    findings = report.get("findings") or []
    comparisons = [c for c in report.get("comparisons") or [] if c.get("before") or c.get("after")]
    screenshots = report.get("screenshots") or []
    files = report.get("files") or []
    repo = report.get("repo")
    pr = report.get("pr")

    parts = []
    parts.append('<!doctype html><html lang="en"><head><meta charset="utf-8">')
    parts.append('<meta http-equiv="Content-Security-Policy" content="%s">' % CSP)
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append("<title>Review %s #%s</title><style>%s</style></head><body>"
                 % (esc(repo), esc(pr), CSS))

    url = str(report.get("url") or "")
    link = ('<a href="%s">Open on GitHub</a>' % esc(url)
            if url.startswith(("http://", "https://")) else "")
    parts.append('<header><span class="brand">PR review</span><span class="repo">%s #%s</span>%s</header><main>'
                 % (esc(repo), esc(pr), link))
    parts.append("<h1>%s</h1>" % (esc(report.get("title")) or "(no title)"))

    parts.append('<section class="verdict %s"><strong>%s</strong><p>%s</p>'
                 % (vcls, vlabel, esc(report.get("summary"))))
    if verdict == "good":
        parts.append('<p>Merge with <code>/merge-pr-good-to-go</code>.</p>')
    elif verdict == "blocked":
        parts.append('<p>Fix with <code>/fix-pr-blocked</code>.</p>')
    parts.append("</section>")

    chips = []
    for label, key in (("Files", "files"), ("Commits", "commits"), ("Additions", "additions"),
                       ("Deletions", "deletions")):
        if key in stats:
            cls = "add" if key == "additions" else "del" if key == "deletions" else ""
            sign = "+" if key == "additions" else "-" if key == "deletions" else ""
            chips.append('<span class="chip %s">%s <b>%s%s</b></span>'
                         % (cls, label, sign, esc(stats.get(key))))
    for c in checks:
        status = str(c.get("status", "pending"))
        chips.append('<span class="chip %s">%s %s</span>'
                     % (status, CHECK_MARK.get(status, "•"), esc(c.get("name"))))
    if report.get("state"):
        chips.append('<span class="chip">%s</span>' % esc(report.get("state")))
    if report.get("draft"):
        chips.append('<span class="chip pending">Draft</span>')
    if report.get("base") or report.get("head"):
        chips.append('<span class="chip">%s into %s</span>'
                     % (esc(report.get("head")), esc(report.get("base"))))
    if chips:
        parts.append('<section><h2>At a glance</h2><div class="chips">%s</div></section>'
                     % "".join(chips))

    if findings:
        rows = []
        for f in findings:
            where = esc(f.get("file"))
            if f.get("line"):
                where += ":%s" % esc(f.get("line"))
            rows.append('<tr><td><span class="sev %s">%s</span></td><td><b>%s</b>'
                        '<div class="file">%s</div><div>%s</div></td></tr>'
                        % (esc(f.get("severity", "info")), esc(f.get("severity", "info")),
                           esc(f.get("title")), where, esc(f.get("body"))))
        parts.append('<section class="findings"><h2>Findings</h2>'
                     '<table><thead><tr><th>Severity</th><th>Detail</th></tr></thead><tbody>%s</tbody></table></section>'
                     % "".join(rows))

    if comparisons:
        parts.append('<section><h2>Visual changes</h2><div class="cmps">%s</div></section>'
                     % "".join(comparison_html(i, c) for i, c in enumerate(comparisons)))

    if screenshots:
        figs = []
        for s in screenshots:
            image = load_image(s.get("path"))
            if image:
                figs.append('<figure><img src="%s" alt="%s"><figcaption>%s</figcaption></figure>'
                            % (image["src"], esc(s.get("caption")), esc(s.get("caption"))))
            else:
                figs.append('<figure><figcaption>Missing screenshot: %s</figcaption></figure>'
                            % esc(s.get("path")))
        parts.append('<section><h2>Screenshots</h2><div class="shots">%s</div></section>'
                     % "".join(figs))

    if files:
        blocks = []
        for f in files:
            stats_txt = "+%s −%s" % (esc(f.get("added", 0)), esc(f.get("removed", 0)))
            lines = (f.get("diff") or "").count("\n") + 1
            opened = " open" if lines <= 80 else ""
            blocks.append('<details%s><summary>%s<span class="stats">%s</span></summary>'
                          '<pre>%s</pre></details>'
                          % (opened, esc(f.get("path")), stats_txt, diff_html(f.get("diff"))))
        parts.append('<section><h2>Diff</h2>%s</section>' % "".join(blocks))

    if comparisons:
        parts.append("<script>%s</script>" % JS)
    parts.append('</main><footer><div>Read-only review of %s #%s</div>'
                 '<div class="meta">generated %s</div></footer></body></html>'
                 % (esc(repo), esc(pr), esc(datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))))
    return "".join(parts)


def main():
    out = None
    args = sys.argv[1:]
    if args[:1] == ["-o"] and len(args) > 1:
        out = args[1]
    try:
        report = json.load(sys.stdin)
    except json.JSONDecodeError as err:
        sys.exit("error: report is not valid JSON (%s)" % err)
    if not out:
        directory = os.path.expanduser("~/.review-pr")
        os.makedirs(directory, exist_ok=True)
        name = str(report.get("repo") or "repo").replace("/", "-")
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        out = os.path.join(directory, "%s-pr%s-%s.html" % (name, report.get("pr", 0), stamp))
    page = render(report)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(report, f)
    print(os.path.abspath(out))


if __name__ == "__main__":
    main()
