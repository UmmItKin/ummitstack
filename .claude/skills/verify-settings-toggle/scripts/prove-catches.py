#!/usr/bin/env python3
"""Usage: prove-catches.py
Breaks a copy of each covered settings script in each way listed in ../mutants.json and checks that check.py reports a
violation of the property the break should trip that did not already appear before the break. CAUGHT means the check
fails on that kind of break. MISSED means the check is blind to it. STALE means the text to break no longer exists in
the target script. Exit 1 on any MISSED or STALE. Real product files are never changed."""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
TARGETS = {
    "toggle": ("--toggle", os.path.join(ROOT, "skills/auto-find-best-skill/scripts/toggle.py")),
    "hook-toggle": ("--hook-toggle", os.path.join(ROOT, "skills/check-commit-info/scripts/hook-toggle.py")),
    "no-coauthor": ("--no-coauthor", os.path.join(ROOT, "skills/conventional-commit/scripts/no-coauthor.py")),
}


def new_ids(args=()):
    r = subprocess.run([sys.executable, os.path.join(HERE, "check.py"), *args], capture_output=True, text=True)
    ids = {l.split()[1] for l in r.stdout.splitlines() if l.startswith("NEW")}
    return r.returncode, ids


def main():
    _, baseline = new_ids()
    bad = 0
    for m in json.load(open(os.path.join(HERE, "..", "mutants.json"), encoding="utf-8")):
        target = m.get("target", "toggle")
        flag, src = TARGETS[target]
        text = open(src, encoding="utf-8").read()
        if text.count(m["old"]) != 1:
            print(f"STALE  {m['name']}: the text to break occurs {text.count(m['old'])} times in {os.path.basename(src)}")
            bad = 1
            continue
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, os.path.basename(src))
            open(path, "w", encoding="utf-8").write(text.replace(m["old"], m["new"]))
            rc, ids = new_ids([flag, path])
        added = ids - baseline
        caught = rc == 1 and m["expect"] in added
        print(("CAUGHT " if caught else "MISSED ") + f"{m['name']} (expected {m['expect']})")
        bad |= 0 if caught else 1
    sys.exit(bad)


if __name__ == "__main__":
    main()
