#!/usr/bin/env python3
"""Usage: score.py SKILL_DIR [--tests] [--json OUT]
       score.py DIR [--tests] [--json OUT]
Score one skill, or every child of DIR that has a SKILL.md, against the Anthropic guide.
Exit 1 on a hard gate failure, or on a failed test suite when --tests is given.
"""
import json, os, re, subprocess, sys

BANNED = re.compile("[\u2014\u2192\u2190\u21d2\u27a1\u2b05\U0001f300-\U0001faff]")
HOME = re.compile(r"(?<![\w.~$])/home/(?!user\b|you\b|name\b|username\b)[A-Za-z0-9_-]+|C:\\Users\\(?!user\b|you\b|name\b|username\b|Public\b|Default\b)[A-Za-z0-9_-]+|/Users/(?!user\b|you\b|name\b|username\b)[A-Za-z0-9_-]+")
EMAIL = re.compile(r"[\w.+-]+@(?!example\.)[\w-]+\.[\w.-]+")
TEXT = (".md", ".py", ".sh", ".lua", ".json", ".txt", ".typ", ".tla", ".cfg")

ITEMS = [
    ("trigger_when", 'description says when to use it ("Use when")', 15),
    ("trigger_concrete", "description names concrete triggers", 10),
    ("word_5000", "SKILL.md is at most 5,000 words", 10),
    ("refs_linked", "references are linked from SKILL.md", 5),
    ("scripts_linked", "scripts are linked from SKILL.md", 5),
    ("actionable", "instructions include steps or commands", 10),
    ("error_cue", "error handling is mentioned", 8),
    ("examples", "examples are included", 7),
    ("static_ok", "no banned glyph, home path or email", 15),
    ("tests_present", "tests/run.sh exists", 10),
    ("tests_pass", "the skill's own tests pass", 15),
]


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, {}
    data = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"([A-Za-z0-9_-]+):\s*(.*)$", line)
        if mm:
            data[mm.group(1)] = mm.group(2).strip().strip("'\"")
    return m.group(1), data


def valid_yaml(fm):
    if fm is None:
        return False
    try:
        import yaml
        yaml.safe_load(fm)
        return True
    except ImportError:
        for line in fm.splitlines():
            m = re.match(r"[A-Za-z0-9_-]+:\s*(.*)$", line)
            if m:
                v = m.group(1)
                if v and v[0] not in "\"'|>[{" and (": " in v or v.endswith(":") or " #" in v):
                    return False
        return True
    except Exception:
        return False


def static_errors(d):
    errs = []
    for base, dirs, names in os.walk(d):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for n in names:
            if not n.endswith(TEXT):
                continue
            p = os.path.join(base, n)
            rel = os.path.relpath(p, d)
            t = open(p, encoding="utf-8", errors="replace").read()
            m = BANNED.search(t)
            if m:
                errs.append(f"{rel}: banned glyph {m.group(0)!r}")
            if HOME.search(t):
                errs.append(f"{rel}: home path")
            if EMAIL.search(t):
                errs.append(f"{rel}: email")
    return errs


def run_tests(d):
    p = os.path.join(d, "tests", "run.sh")
    if not os.path.isfile(p):
        return "missing", ""
    try:
        r = subprocess.run(["sh", p], cwd=d, capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return "fail", "timed out after 600s"
    out = (r.stdout + r.stderr).strip()
    m = re.search(r"passed (\d+), failed (\d+)", out)
    if "skip:" in out and not m:
        return "skip", out.splitlines()[-1] if out else "skipped"
    if r.returncode != 0 or (m and int(m.group(2)) > 0):
        return "fail", (out.splitlines()[-1] if out else f"exit {r.returncode}")
    return "pass", (out.splitlines()[-1] if out else "passed")


def score_one(d, with_tests):
    folder = os.path.basename(os.path.normpath(d))
    sm = os.path.join(d, "SKILL.md")
    text = open(sm, encoding="utf-8", errors="replace").read()
    fm, data = frontmatter(text)
    name, desc = data.get("name", ""), data.get("description", "")
    words = len(text.split())
    files = [os.path.relpath(os.path.join(b, n), d) for b, _, ns in os.walk(d) for n in ns]
    has_dir = lambda p: any(f.startswith(p + "/") for f in files)
    disable = data.get("disable-model-invocation", "").lower() == "true"
    errs = static_errors(d)

    hard = [
        ("frontmatter", fm is not None, "SKILL.md has YAML frontmatter"),
        ("yaml", valid_yaml(fm), "frontmatter is valid YAML"),
        ("name_kebab", bool(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name or "")), "name is kebab-case"),
        ("name_folder", name == folder, "name matches the folder"),
        ("name_reserved", bool(name) and not name.startswith(("claude", "anthropic")), "name is not reserved"),
        ("desc_len", 1 <= len(desc) <= 1024, "description is 1 to 1024 characters"),
        ("no_xml", fm is not None and "<" not in fm and ">" not in fm, "frontmatter has no XML tags"),
        ("no_readme", "README.md" not in files, "no README.md inside the skill"),
        ("static_ok", not errs, "the static check is clean"),
    ]
    hard_ok = all(v for _, v, _ in hard)

    checks = {
        "trigger_when": disable or bool(re.search(r"\b[Uu]se (when|for|whenever)\b|\bwhen the user\b", desc)),
        "trigger_concrete": bool(re.search(r'such as|for example|when the user|"|(?:^|\s)/[a-z][\w-]+', desc)),
        "word_5000": words <= 5000,
        "refs_linked": (not has_dir("references")) or ("references/" in text),
        "scripts_linked": (not has_dir("scripts")) or ("scripts/" in text),
        "actionable": bool(re.search(r"(?m)^\s*\d+\.\s|```", text)),
        "error_cue": bool(re.search(r"\b(error|fail|exit|refus)\w*", text, re.I)),
        "examples": bool(re.search(r"\bexample|```", text, re.I)),
        "static_ok": not errs,
        "tests_present": os.path.isfile(os.path.join(d, "tests", "run.sh")),
    }
    tests_state, tests_note = "not run", "pass --tests to run them"
    if with_tests:
        tests_state, tests_note = run_tests(d)

    items = []
    for key, label, weight in ITEMS:
        if key == "trigger_when" and disable:
            items.append({"key": key, "label": label, "weight": weight, "state": "na", "note": "explicit invocation only"})
        elif key == "tests_pass":
            state = "na" if tests_state in ("not run", "missing", "skip") else tests_state
            items.append({"key": key, "label": label, "weight": weight, "state": state, "note": tests_note})
        else:
            items.append({"key": key, "label": label, "weight": weight, "state": "pass" if checks[key] else "fail", "note": ""})

    earned = sum(i["weight"] for i in items if i["state"] == "pass")
    possible = sum(i["weight"] for i in items if i["state"] != "na")
    score = round(100 * earned / possible) if possible else 0
    if not hard_ok:
        score = min(score, 59)
    return {
        "skill": folder, "path": os.path.abspath(d), "score": score, "hard": hard_ok,
        "words": words, "hard_items": [{"key": k, "ok": v, "label": l} for k, v, l in hard],
        "items": items, "tests": tests_state, "static_errors": errs,
    }


def show_one(r):
    print(f"skill: {r['skill']}")
    for h in r["hard_items"]:
        print(f"  {'PASS' if h['ok'] else 'FAIL'} hard:{h['key']}  {h['label']}")
    for i in r["items"]:
        print(f"  {i['state'].upper():4} {i['key']}  {i['label']}" + (f"  ({i['note']})" if i["note"] else ""))
    print(f"  score: {r['score']}/100, hard gates: {'ok' if r['hard'] else 'fail'}")
    for e in r["static_errors"]:
        print(f"  static: {e}")


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    paths, with_tests, json_out = [], False, None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--tests":
            with_tests = True; i += 1
        elif a == "--json":
            if i + 1 >= len(args):
                sys.exit(__doc__)
            json_out = args[i + 1]; i += 2
        elif a.startswith("-"):
            sys.exit(__doc__)
        else:
            paths.append(a); i += 1
    if len(paths) != 1:
        sys.exit(__doc__)
    target = os.path.abspath(paths[0])
    if os.path.isfile(os.path.join(target, "SKILL.md")):
        dirs = [target]
    elif os.path.isdir(target):
        dirs = [os.path.join(target, n) for n in sorted(os.listdir(target))
                if os.path.isfile(os.path.join(target, n, "SKILL.md"))]
        if not dirs:
            sys.exit(f"no skill folders under {target}")
    else:
        sys.exit(f"no such skill folder: {target}")

    results = [score_one(d, with_tests) for d in dirs]
    if len(results) == 1:
        show_one(results[0])
    else:
        print(f"{'score':>5} {'hard':4} skill  failed")
        for r in results:
            failed = [i["key"] for i in r["items"] if i["state"] == "fail"]
            failed += [h["key"] for h in r["hard_items"] if not h["ok"] and h["key"] not in failed]
            print(f"{r['score']:>5} {'ok' if r['hard'] else 'fail':4} {r['skill']:28} {','.join(failed) or '-'}")
        print(f"\nskills: {len(results)}, mean: {round(sum(r['score'] for r in results) / len(results), 1)}")
    if json_out:
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=1)
            f.write("\n")
    bad = any(not r["hard"] or r["tests"] == "fail" for r in results)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
