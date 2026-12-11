"""Where each file of a run folder lives. One table, so no script hard-codes a path.

The root of a run folder holds only three files: <name>.md (the text to edit), build.sh (rebuilds the PDF) and <name>.pdf (the rebuilt PDF). Everything else is in a folder named for what it is:
  template/  what the rebuild is made from: the original PDF, layout.json, adjust.json
  check/     the evidence: run.json, findings.json, gates.json, recon.json, inventory-original.txt, fonts.json, verify-N/
  report/    REPORT.md and report.html, the two files a person opens
Scripts ask for a logical name ("gates.json", "doc.md", "rebuilt.pdf") and get a path. build.sh, which is shell, repeats the paths it needs and a test keeps the two in step.
"""
import json, os

FILES = {
    "run.json": "check/run.json", "findings.json": "check/findings.json", "gates.json": "check/gates.json", "recon.json": "check/recon.json",
    "inventory-original.txt": "check/inventory-original.txt", "fonts.json": "check/fonts.json",
    "REPORT.md": "report/REPORT.md", "report.html": "report/report.html",
    "build.sh": "build.sh", "doc.typ": "template/doc.typ",
    "original.pdf": "template/original.pdf", "layout.json": "template/layout.json", "adjust.json": "template/adjust.json",
}
DIRS = ("template", "check", "report")
ROOT = {"doc.md": ".md", "rebuilt.pdf": ".pdf"}  # logical name -> the extension of the single file of that kind in the root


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
