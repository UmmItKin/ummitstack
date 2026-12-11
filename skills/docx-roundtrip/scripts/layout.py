"""Where each file of a run folder lives. One table, so no Python script hard-codes a path.

The root of a run folder holds only three files: <name>.md (the text to edit), build.sh (rebuilds the file) and <name>.docx (the rebuilt file). Everything else is in a folder named for what it is:
  template/  what the rebuild is made from: reference.docx (the original's styles, page setup, headers and footers), toc.xml, extra-styles.xml, media/, shapes/
  data/      the pieces Pandoc cannot carry, read while building: table-*.txt, empty-paragraphs.txt, raw-inlines.json, breaks.txt, original-flat.xml
  check/     the evidence: run.json, findings.json, gates.json, coverage.json, inventory-original.txt, fonts.json, fonts.conf, verify-N/
  report/    REPORT.md and report.html, the two files a person opens
Scripts ask for a logical name ("gates.json", "doc.md", "rebuilt.docx") and get a path. build.sh, build.lua and reverse.sh are not Python and repeat the paths they need;
a test keeps them in step with this table.
"""
import json, os

FILES = {
    "run.json": "check/run.json", "findings.json": "check/findings.json", "gates.json": "check/gates.json", "coverage.json": "check/coverage.json",
    "inventory-original.txt": "check/inventory-original.txt", "fonts.json": "check/fonts.json", "fonts.conf": "check/fonts.conf",
    "REPORT.md": "report/REPORT.md", "report.html": "report/report.html",
    "build.sh": "build.sh",
    "reference.docx": "template/reference.docx", "extra-styles.xml": "template/extra-styles.xml", "toc.xml": "template/toc.xml", "media": "template/media", "shapes": "template/shapes",
    "table-widths.txt": "data/table-widths.txt", "table-cells.txt": "data/table-cells.txt", "table-props.json": "data/table-props.json", "table-styles.txt": "data/table-styles.txt",
    "empty-paragraphs.txt": "data/empty-paragraphs.txt", "raw-inlines.json": "data/raw-inlines.json", "breaks.txt": "data/breaks.txt", "original-flat.xml": "data/original-flat.xml",
}
DIRS = ("template", "data", "check", "report")
ROOT = {"doc.md": ".md", "rebuilt.docx": ".docx"}  # logical name -> the extension of the single file of that kind in the root


def stem(out):
    """The name of the input without its extension, from run.json, when there is one."""
    p = os.path.join(out, FILES["run.json"])
    try:
        return os.path.splitext(json.load(open(p, encoding="utf-8"))["input"])[0]
    except (OSError, ValueError, KeyError):
        return None


def root_file(out, ext):
    """The one file with this extension in the root of the run folder, or None. With several, the one named like the input; otherwise an error."""
    found = sorted(f for f in os.listdir(out) if f.endswith(ext) and os.path.isfile(os.path.join(out, f))) if os.path.isdir(out) else []
    if len(found) <= 1:
        return os.path.join(out, found[0]) if found else None
    named = [f for f in found if f == (stem(out) or "") + ext]
    if len(named) == 1:
        return os.path.join(out, named[0])
    raise SystemExit(f"more than one {ext} file in {out}; the root of a run folder holds one {ext} file, the one to {'edit' if ext == '.md' else 'open'}")


def at(out, name):
    """The path of a logical file in a run folder (it may not exist yet)."""
    if name in ROOT:
        return root_file(out, ROOT[name]) or os.path.join(out, "(no " + ROOT[name] + " file yet)")
    if name.startswith("verify-"):
        return os.path.join(out, "check", name)
    return os.path.join(out, FILES.get(name, name))


def make_dirs(out):
    for d in DIRS:
        os.makedirs(os.path.join(out, d), exist_ok=True)
