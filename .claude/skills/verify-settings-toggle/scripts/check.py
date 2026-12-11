#!/usr/bin/env python3
"""Usage: check.py [--toggle PATH] [--hook-toggle PATH] [--no-coauthor PATH] [--known FILE]
Runs all three ~/.claude/settings.json writers (auto-find-best-skill/scripts/toggle.py,
check-commit-info/scripts/hook-toggle.py, and conventional-commit/scripts/no-coauthor.py) on every settings file in a
stated space, plus symlink and 0600 permission cases, and checks what they promise: never lose or change anything of
the user's except their own entry, preserve symlinks and 0600 file mode, and leave an unreadable or malformed file alone.
Exit 0 when every violation is in the known findings; exit 1 on a new violation or on a known finding that no longer
occurs."""
import atexit, contextlib, copy, importlib.util, io, itertools, json, os, shutil, stat, sys, tempfile

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))



def scratch_dir():
    """A temporary folder that is removed when the check ends (each run writes about 3,000 small files, and /tmp is a tmpfs with a fixed number of inodes)."""
    d = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, d, True)
    return d

def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_script(path):
    return compile(open(path, encoding="utf-8").read(), path, "exec")


def run_toggle(mod, path, op):
    argv, out = sys.argv, io.StringIO()
    sys.argv = ["toggle.py", op, "--settings", path]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            mod.main()
        return "ok", out.getvalue().strip()
    except SystemExit as e:
        return ("ok" if e.code in (None, 0) else "error"), out.getvalue().strip()
    except Exception as e:
        return "crash", f"{type(e).__name__}: {e}"
    finally:
        sys.argv = argv


def run_script(code, path):
    argv, out = sys.argv, io.StringIO()
    sys.argv = ["no-coauthor.py", path]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            exec(code, {"__name__": "__main__"})
        return "ok", out.getvalue().strip()
    except SystemExit as e:
        return ("ok" if e.code in (None, 0) else "error"), out.getvalue().strip()
    except Exception as e:
        return "crash", f"{type(e).__name__}: {e}"
    finally:
        sys.argv = argv


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(path):
    return json.load(open(path, encoding="utf-8"))


def norm(s, event):
    s = copy.deepcopy(s)
    hooks = s.get("hooks")
    if isinstance(hooks, dict):
        if hooks.get(event) == []:
            del hooks[event]
        if not hooks:
            del s["hooks"]
    return s


def build_toggle_cases(canon, event, other_event, mark):
    ours_hook = canon["hooks"][0]
    items = {
        "other": {"matcher": "startup", "hooks": [{"type": "command", "command": "echo other"}]},
        "empty": {"matcher": "x", "hooks": []},
        "ours": canon,
        "mixed": {"matcher": "y", "hooks": [{"type": "command", "command": "echo keep"}, ours_hook]},
        "lookalike": {"matcher": "z", "hooks": [{"type": "command", "command": f"notify about {mark}"}]},
    }
    other = {other_event: [{"matcher": "Bash", "hooks": [{"type": "command", "command": "true"}]}]}
    empty_tag = "empty-session-start-list" if event == "SessionStart" else "empty-pre-tool-use-list"
    bases = [{}, {"model": "x", "env": {"K": "v"}}]
    cases = []
    for base in bases:
        for n in range(0, 4):
            for seq in itertools.product(items, repeat=n):
                groups = [copy.deepcopy(items[k]) for k in seq]
                tags = set()
                if "mixed" in seq:
                    tags.add("group-shared-with-ours")
                if "lookalike" in seq:
                    tags.add("hook-mentioning-the-name")
                hooks_options = [({event: groups}, tags), ({**other, event: groups}, tags)]
                if n == 0:
                    hooks_options += [(None, tags), ({}, tags | {"empty-hooks-key"}), (other, tags), ({event: []}, tags | {empty_tag})]
                    hooks_options = hooks_options[2:]
                for hooks, t in hooks_options:
                    s = copy.deepcopy(base)
                    if hooks is not None:
                        s["hooks"] = copy.deepcopy(hooks)
                    cases.append((s, t))
    return cases


def toggle_malformed(event):
    slug = "session-start" if event == "SessionStart" else "pre-tool-use"
    return [
        ("invalid-json", "{ nope"), ("empty-file", ""), ("not-an-object", "[1, 2]"), ("json-null", "null"),
        ("hooks-is-a-list", '{"hooks": []}'), ("hooks-is-null", '{"hooks": null}'),
        (f"{slug}-is-an-object", json.dumps({"hooks": {event: {}}})),
        (f"{slug}-has-null", json.dumps({"hooks": {event: [None]}})),
        ("group-hooks-is-null", json.dumps({"hooks": {event: [{"hooks": None}]}})),
        ("command-is-a-number", json.dumps({"hooks": {event: [{"hooks": [{"command": 5}]}]}})),
        ("hook-is-a-string", json.dumps({"hooks": {event: [{"hooks": ["x"]}]}})),
    ]


SENTENCE = {
    "on-changes-more-than-its-entry": "on changed or removed something of yours other than its own entry",
    "on-twice-differs": "running on twice gave a different file than running it once",
    "off-after-on-does-not-restore": "on then off did not give back your original file",
    "off-removes-more-than-its-entry": "off removed something of yours besides its own entry",
    "off-changes-a-file-without-its-entry": "off changed a file that has no entry of its own",
    "status-wrong": "status said on or off wrongly",
    "changes-other-settings": "it changed or removed a setting of yours outside commit and pr attribution",
    "twice-differs": "running it twice changed the file again or did not say already set",
    "broke-symlink": "it replaced a symlinked settings.json with a regular file instead of writing through the symlink",
    "lost-file-mode": "it widened permissions on a 0600 settings.json file",
    "crash": "it crashed with a Python error instead of a clear message",
    "changed-an-unreadable-file": "it changed a file it could not understand",
    "accepted-a-bad-file": "it carried on with a file it should have refused",
}


def shorten(obj, canon):
    if canon is not None:
        if obj == canon:
            return "<OUR ENTRY>"
        if obj == canon["hooks"][0]:
            return "<OUR HOOK>"
    if isinstance(obj, dict):
        return {k: shorten(v, canon) for k, v in obj.items()}
    if isinstance(obj, list):
        return [shorten(v, canon) for v in obj]
    return obj


def record_hit(found, prefix, prop, tags, example, canon=None):
    example = shorten(example, canon)
    for tag in sorted(tags) or ["plain"]:
        key = f"{prefix}{prop}:{tag}"
        rec = found.setdefault(key, {"count": 0, "example": example, "prop": prop})
        rec["count"] += 1
        if len(json.dumps(example)) < len(json.dumps(rec["example"])):
            rec["example"] = example


def check_one_toggle(found, prefix, mod, event, other_event, mark):
    tmp = scratch_dir()
    n = [0]

    def fresh(text):
        n[0] += 1
        p = os.path.join(tmp, f"s{n[0]}.json")
        write(p, text)
        return p

    p0 = fresh("{}")
    run_toggle(mod, p0, "on")
    canon = read(p0)["hooks"][event][0]
    cases = build_toggle_cases(canon, event, other_event, mark)
    for s, tags in cases:
        def case_file(obj=s):
            return fresh(json.dumps(obj))
        has_ours = any(g == canon for g in s.get("hooks", {}).get(event, []))
        p = case_file()
        st, _ = run_toggle(mod, p, "on")
        after_on = read(p) if st == "ok" else None
        want = copy.deepcopy(s)
        keep = [g for g in want.get("hooks", {}).get(event, []) if g != canon]
        want.setdefault("hooks", {})[event] = keep + [canon]
        if st != "ok" or after_on != want:
            record_hit(found, prefix, "on-changes-more-than-its-entry", tags, {"start": s, "after_on": after_on}, canon)
        if st == "ok":
            run_toggle(mod, p, "on")
            if read(p) != after_on:
                record_hit(found, prefix, "on-twice-differs", tags, {"start": s}, canon)
            run_toggle(mod, p, "off")
            if not has_ours and read(p) != s:
                record_hit(found, prefix, "off-after-on-does-not-restore", tags, {"start": s, "after_on_then_off": read(p)}, canon)
        p = case_file()
        st, out = run_toggle(mod, p, "status")
        if st == "ok" and out.endswith(": on") != has_ours:
            record_hit(found, prefix, "status-wrong", tags, {"start": s, "status": out}, canon)
        p = case_file()
        st, _ = run_toggle(mod, p, "off")
        got = read(p) if st == "ok" else None
        if has_ours:
            expect = copy.deepcopy(s)
            expect["hooks"][event] = [g for g in expect["hooks"][event] if g != canon]
            if got is None or norm(got, event) != norm(expect, event):
                record_hit(found, prefix, "off-removes-more-than-its-entry", tags, {"start": s, "after_off": got}, canon)
        elif got != s:
            record_hit(found, prefix, "off-changes-a-file-without-its-entry", tags, {"start": s, "after_off": got}, canon)

    malformed = toggle_malformed(event)
    for label, text in malformed:
        for op in ("on", "off", "status"):
            p = fresh(text)
            st, out = run_toggle(mod, p, op)
            same = open(p, encoding="utf-8").read() == text
            tags = {label}
            if st == "crash":
                record_hit(found, prefix, "crash", tags, {"file": text, "op": op, "error": out}, canon)
            elif not same:
                record_hit(found, prefix, "changed-an-unreadable-file", tags, {"file": text, "op": op}, canon)
            elif st == "ok":
                record_hit(found, prefix, "accepted-a-bad-file", tags, {"file": text, "op": op}, canon)

    target = os.path.join(tmp, "real-settings.json")
    link = os.path.join(tmp, "link-settings.json")
    write(target, json.dumps({"model": "x"}))
    os.symlink(target, link)
    st, _ = run_toggle(mod, link, "on")
    if st != "ok" or not os.path.islink(link) or canon not in read(target).get("hooks", {}).get(event, []):
        record_hit(found, prefix, "broke-symlink", {"symlink"}, {"op": "on", "islink": os.path.islink(link), "target": read(target)}, canon)
    else:
        st2, _ = run_toggle(mod, link, "off")
        if st2 != "ok" or not os.path.islink(link) or read(target) != {"model": "x"}:
            record_hit(found, prefix, "broke-symlink", {"symlink"}, {"op": "off", "islink": os.path.islink(link), "target": read(target)}, canon)

    p_mode = fresh(json.dumps({"model": "x"}))
    os.chmod(p_mode, 0o600)
    run_toggle(mod, p_mode, "on")
    mode_on = stat.S_IMODE(os.stat(p_mode).st_mode)
    if mode_on != 0o600:
        record_hit(found, prefix, "lost-file-mode", {"mode-0600"}, {"op": "on", "mode": oct(mode_on)}, canon)
    else:
        run_toggle(mod, p_mode, "off")
        mode_off = stat.S_IMODE(os.stat(p_mode).st_mode)
        if mode_off != 0o600:
            record_hit(found, prefix, "lost-file-mode", {"mode-0600"}, {"op": "off", "mode": oct(mode_off)}, canon)

    return len(cases) + len(malformed) * 3 + 2


def check_no_coauthor(found, code):
    prefix = "no-coauthor:"
    tmp = scratch_dir()
    n = [0]

    def fresh(text):
        n[0] += 1
        p = os.path.join(tmp, f"c{n[0]}.json")
        write(p, text)
        return p

    bases = [
        {},
        {"model": "x", "env": {"K": "v"}},
        {"hooks": {"SessionStart": [], "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "true"}]}]}},
    ]
    attrs = [
        None,
        {},
        {"commit": "old"},
        {"commit": "", "pr": ""},
        {"other": "keep"},
        {"commit": "old", "pr": "old", "other": "keep"},
    ]
    cases = []
    for b in bases:
        for a in attrs:
            s = copy.deepcopy(b)
            if a is not None:
                s["attribution"] = copy.deepcopy(a)
            cases.append(s)

    want_attr = {"commit": "", "pr": ""}
    for s in cases:
        p = fresh(json.dumps(s))
        st, _ = run_script(code, p)
        got = read(p) if st == "ok" else None
        expect = copy.deepcopy(s)
        expect["attribution"] = {**s.get("attribution", {}), **want_attr}
        if st != "ok" or got != expect:
            record_hit(found, prefix, "changes-other-settings", set(), {"start": s, "after": got})
        if st == "ok":
            st2, out2 = run_script(code, p)
            if st2 != "ok" or read(p) != got or out2 != "already set":
                record_hit(found, prefix, "twice-differs", set(), {"start": s, "second_out": out2, "after_twice": read(p)})

    malformed = [
        ("invalid-json", "{ nope"), ("empty-file", ""), ("not-an-object", "[1, 2]"), ("json-null", "null"),
        ("attribution-is-null", '{"attribution": null}'),
        ("attribution-is-a-list", '{"attribution": ["x"]}'),
        ("attribution-is-a-string", '{"attribution": "custom"}'),
        ("attribution-is-a-number", '{"attribution": 5}'),
    ]
    for label, text in malformed:
        p = fresh(text)
        st, out = run_script(code, p)
        same = open(p, encoding="utf-8").read() == text
        tags = {label}
        if st == "crash":
            record_hit(found, prefix, "crash", tags, {"file": text, "error": out})
        elif not same:
            record_hit(found, prefix, "changed-an-unreadable-file", tags, {"file": text, "after": open(p, encoding="utf-8").read().strip()})
        elif st == "ok":
            record_hit(found, prefix, "accepted-a-bad-file", tags, {"file": text})

    target = os.path.join(tmp, "real-settings.json")
    link = os.path.join(tmp, "link-settings.json")
    write(target, json.dumps({"model": "x"}))
    os.symlink(target, link)
    st, _ = run_script(code, link)
    if st != "ok" or not os.path.islink(link) or read(target).get("attribution") != want_attr:
        record_hit(found, prefix, "broke-symlink", {"symlink"}, {"islink": os.path.islink(link), "target": read(target)})

    p_mode = fresh(json.dumps({"model": "x"}))
    os.chmod(p_mode, 0o600)
    run_script(code, p_mode)
    mode_after = stat.S_IMODE(os.stat(p_mode).st_mode)
    if mode_after != 0o600:
        record_hit(found, prefix, "lost-file-mode", {"mode-0600"}, {"mode": oct(mode_after)})

    return len(cases) + len(malformed) + 2


def main():
    a = sys.argv[1:]
    toggle = os.path.join(ROOT, "skills/auto-find-best-skill/scripts/toggle.py")
    hook_toggle = os.path.join(ROOT, "skills/check-commit-info/scripts/hook-toggle.py")
    no_coauthor = os.path.join(ROOT, "skills/conventional-commit/scripts/no-coauthor.py")
    known = os.path.join(HERE, "..", "known-findings.txt")
    i = 0
    while i < len(a):
        if a[i] == "--toggle":
            toggle = a[i + 1]
        elif a[i] == "--hook-toggle":
            hook_toggle = a[i + 1]
        elif a[i] == "--no-coauthor":
            no_coauthor = a[i + 1]
        elif a[i] == "--known":
            known = a[i + 1]
        else:
            sys.exit(__doc__)
        i += 2

    found = {}
    total = 0
    total += check_one_toggle(found, "", load_mod("toggle_under_test", toggle), "SessionStart", "PreToolUse", "auto-find-best-skill")
    total += check_one_toggle(found, "hook-toggle:", load_mod("hook_toggle_under_test", hook_toggle), "PreToolUse", "SessionStart", "check-commit-info/scripts/hook.py")
    total += check_no_coauthor(found, load_script(no_coauthor))

    known_ids = set()
    if os.path.exists(known):
        known_ids = {l.split("|")[0].strip() for l in open(known, encoding="utf-8") if l.strip() and not l.startswith("#")}
    new = {k: v for k, v in found.items() if k not in known_ids}
    gone = sorted(known_ids - set(found))
    print(f"{total} settings checks run across 3 writers; {len(found)} kinds of violation ({len(found) - len(new)} known, {len(new)} new)")
    for k in sorted(found):
        v = found[k]
        print(("KNOWN " if k in known_ids else "NEW   ") + f"{k} ({v['count']} files): {SENTENCE[v['prop']]}")
        print("      smallest example: " + json.dumps(v["example"]))
    for k in gone:
        print(f"FIXED {k} no longer occurs; remove it from known-findings.txt")
    sys.exit(1 if new or gone else 0)


if __name__ == "__main__":
    main()
