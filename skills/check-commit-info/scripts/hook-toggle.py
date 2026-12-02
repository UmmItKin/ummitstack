#!/usr/bin/env python3
"""Usage: hook-toggle.py on|off|status [--settings FILE]
Adds or removes only this skill's PreToolUse hook. Exit 1 when the settings file is not valid JSON.
"""
import json, os, shlex, shutil, stat, sys

MARK = "check-commit-info/scripts/hook.py"
HOOK = os.path.join(os.path.dirname(os.path.realpath(__file__)), "hook.py")


def ours(group):
    return any(MARK in h.get("command", "") for h in group.get("hooks", []))


def load(path):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
            raise ValueError("unexpected shape")
    except ValueError as e:
        sys.exit(f"error: {path} is not valid JSON ({e}); not changed")
    return data


def save(path, data):
    mode = None
    if os.path.exists(path):
        mode = stat.S_IMODE(os.stat(path).st_mode)
        if not os.path.exists(path + ".before-check-commit-info"):
            shutil.copy2(path, path + ".before-check-commit-info")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    if mode is not None:
        os.chmod(tmp, mode)
    os.replace(tmp, path)


def main():
    a = sys.argv[1:]
    path = os.path.expanduser("~/.claude/settings.json")
    if len(a) == 3 and a[1] == "--settings":
        path, a = a[2], a[:1]
    if len(a) != 1 or a[0] not in ("on", "off", "status"):
        sys.exit(__doc__)
    path = os.path.realpath(path)
    data = load(path)
    groups = data.get("hooks", {}).get("PreToolUse", [])
    on = any(ours(g) for g in groups)
    if a[0] == "status" or (a[0] == "off" and not on):
        print(f"commit check hook: {'on' if on else 'off'}")
        return
    rest = [g for g in groups if not ours(g)]
    if a[0] == "on":
        rest.append({"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 " + shlex.quote(HOOK)}]})
    hooks = data.setdefault("hooks", {})
    if rest:
        hooks["PreToolUse"] = rest
    else:
        hooks.pop("PreToolUse", None)
    if not hooks:
        data.pop("hooks")
    save(path, data)
    print(f"commit check hook: {a[0]}")


if __name__ == "__main__":
    main()
