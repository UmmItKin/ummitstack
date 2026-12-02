#!/usr/bin/env python3
"""Usage: check_report.py"""
import base64, hashlib, json, os, re, struct, subprocess, sys, tempfile, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "report.py")
results = []


def check(name, ok):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name)


def png(path, width, height, rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = (b"\0" + bytes(rgb) * width) * height
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    return path


with tempfile.TemporaryDirectory() as tmp:
    def render(**data):
        out = os.path.join(tmp, "out.html")
        r = subprocess.run([sys.executable, "-B", SCRIPT, "-o", out], input=json.dumps(dict({"repo": "owner/name", "pr": 1}, **data)),
                           capture_output=True, text=True)
        return open(out, encoding="utf-8").read() if r.returncode == 0 else "FAILED " + r.stderr

    red = png(os.path.join(tmp, "a.png"), 40, 20, (200, 0, 0))
    green = png(os.path.join(tmp, "b.png"), 20, 60, (0, 200, 0))
    jpg = os.path.join(tmp, "c.jpg")
    with open(jpg, "wb") as f:
        f.write(b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x0b\x08" + struct.pack(">HH", 33, 44) + b"\x01\x01\x11\x00\xff\xd9")
    svg = os.path.join(tmp, "d.svg")
    with open(svg, "w") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg"/>')

    page = render(comparisons=[{"caption": "Home", "before": red, "after": green}])
    check("a pair offers 2-up, Swipe and Onion skin", all(">%s</label>" % m in page for m in ("2-up", "Swipe", "Onion skin")))
    check("2-up is the mode shown first", re.findall(r'class="mode (\w+)"[^>]* checked>', page) == ["side"])
    check("each side shows its own size", "W: 40px | H: 20px" in page and "W: 20px | H: 60px" in page)
    check("the stage fits both images and keeps them at one scale",
          "aspect-ratio:40/60" in page and 'style="width:100.0000%"' in page and 'style="width:50.0000%"' in page)
    script = re.search(r"<script>(.*?)</script>", page, re.S).group(1)
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    check("the page allows only its own script and makes no requests",
          "script-src 'sha256-%s'" % digest in page and "default-src 'none'" in page and 'src="http' not in page)

    two = render(comparisons=[{"caption": "A", "before": red, "after": green}, {"caption": "B", "before": green, "after": red}])
    check("every comparison switches on its own", 'name="m0"' in two and 'name="m1"' in two
          and len(re.findall(r' id="(m\d-\d)"', two)) == len(set(re.findall(r' id="(m\d-\d)"', two))) == 6)
    check("a JPEG size is read too", "W: 44px | H: 33px" in render(comparisons=[{"before": jpg, "after": jpg}]))
    page = render(comparisons=[{"before": svg, "after": red}])
    check("an image with no known size gets 2-up only", "<b>Before</b>" in page and "<b>After</b>" in page and 'class="over"' not in page)
    page = render(comparisons=[{"after": red}])
    check("a new screen is labelled Added, alone", "<b>Added</b>" in page and "Before</b>" not in page and 'class="over"' not in page)
    page = render(comparisons=[{"before": red}])
    check("a removed screen is labelled Deleted, alone", "<b>Deleted</b>" in page and "After</b>" not in page and 'class="over"' not in page)
    page = render(comparisons=[{"before": os.path.join(tmp, "gone.png"), "after": red}])
    check("a missing file is named, not called Added", "Missing image: " in page and "gone.png" in page and "<b>After</b>" in page and "Added" not in page)
    check("identical images say No change", "No change" in render(comparisons=[{"before": red, "after": red}]))
    check("different images do not", "No change" not in two)
    page = render(comparisons=[{"caption": "<script>x</script>", "before": "/<img src=x>", "after": red}])
    check("captions and paths are escaped", "<script>x" not in page and "<img src=x>" not in page)
    page = render(screenshots=[{"path": red, "caption": "Alone"}])
    check("a single screenshot still works, with no script on the page", "Alone" in page and "data:image/png" in page and "<script>" not in page)
    example = json.load(open(os.path.join(HERE, "..", "references", "example.json"), encoding="utf-8"))
    page = render(**example)
    check("references/example.json renders every section",
          all("<h2>%s</h2>" % h in page for h in ("At a glance", "Findings", "Visual changes", "Screenshots", "Diff")))

with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, "r.html")
    data = {"repo": "owner/name", "pr": 1, "verdict": "blocked", "findings": [{"severity": "high", "title": "t"}]}
    subprocess.run([sys.executable, "-B", SCRIPT, "-o", out], input=json.dumps(data), capture_output=True, text=True)
    check("the findings are saved as JSON beside the page", json.load(open(os.path.join(tmp, "r.json"))) == data)
    check("a blocked page points at the fix skill, not at merge",
          "/fix-pr-blocked" in open(out).read() and "/merge-pr-good-to-go" not in open(out).read())

print("passed %d, failed %d" % (results.count(True), results.count(False)))
sys.exit(0 if all(results) else 1)
