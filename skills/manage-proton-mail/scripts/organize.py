#!/usr/bin/env python3
"""Usage:
  organize.py list    messages|conversations [FILTERS] [--profile NAME]
  organize.py preview messages|conversations VERB [--into FOLDER | --label NAME] [FILTERS] [--profile NAME] [-- ID...]
  organize.py apply PLAN
VERB is one of move trash read unread label unlabel star unstar. Nothing else reaches proton.
preview changes nothing and prints a PLAN name. apply acts on exactly the items that preview showed.
Exit 64: refused, proton was not run for a change. Exit 1: proton is not installed or its answer is unusable.
Otherwise proton's own exit code.
"""
import json, os, secrets, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from redact_urls import clean

KINDS = ("messages", "conversations")
VERBS = {"move": ["move"], "trash": ["trash"], "read": ["mark", "read"], "unread": ["mark", "unread"],
         "label": ["label"], "unlabel": ["unlabel"], "star": ["star"], "unstar": ["unstar"]}
VALUE = {"--after", "--before", "--folder", "--from", "--keyword", "--limit", "--newer-than", "--older-than",
         "--subject", "--to", "--via"}
SWITCH = {"--has-attachments", "--read", "--starred", "--unread"}
TARGET = {"move": "--into", "label": "--label", "unlabel": "--label"}
CHUNK = 50
MAX_AGE = 3600


def refuse(why):
    print("refused: " + why, file=sys.stderr)
    sys.exit(64)


def proton(args, profile, output="json"):
    binary = shutil.which("proton") or shutil.which("proton-cli")
    if not binary:
        sys.exit("proton is not installed")
    head, refs = (args[:args.index("--")], args[args.index("--"):]) if "--" in args else (args, [])
    command = [binary, "mail", *head, "--output", output, "--no-input", *(["--profile", profile] if profile else []), *refs]
    r = subprocess.run(command, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(clean(r.stderr))
        sys.exit(r.returncode)
    return r.stdout if output == "json" else r.stderr + r.stdout


def parse(args, verb):
    filters, refs, target, profile, limit = [], [], None, None, 150
    while args:
        a = args.pop(0)
        if a == "--":
            refs += args
            break
        name, has, value = a.partition("=")
        if name in VALUE or name == "--profile" or name == TARGET.get(verb):
            if not has:
                if not args:
                    refuse(f"{name} needs a value")
                value = args.pop(0)
            if name == "--profile":
                profile = value
            elif name == TARGET.get(verb):
                if value.strip().lower() in ("spam", "trash") or value.strip().isdigit():
                    refuse(f"{name} {value}: name a folder or label of your own, inbox or archive. Use the trash verb for trash; spam is not offered")
                target = [name, value]
            else:
                if name == "--limit":
                    if not value.isdigit() or not 0 < int(value) <= 150:
                        refuse("--limit must be from 1 to 150")
                    limit = int(value)
                filters.append(f"{name}={value}")
        elif a in SWITCH:
            filters.append(a)
        elif a.startswith("-"):
            refuse(f"{a} is not a flag this skill passes on (put IDs after --)")
        else:
            refs.append(a)
    return filters, refs, target, profile, limit


def plan_dir():
    return os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "manage-proton-mail")


def preview(kind, verb, args):
    filters, refs, target, profile, limit = parse(args, verb)
    if verb in TARGET and not target:
        refuse(f"{verb} needs {TARGET[verb]}")
    if not refs and not [f for f in filters if not f.startswith("--limit")]:
        refuse("name the items or give a filter")
    base = [kind, *VERBS[verb], *(target or [])]
    answer = proton([*base, *filters, "--dry-run", *(["--", *refs] if refs else [])], profile)
    try:
        data = json.loads(answer)
        ids = data.get("ids") or []
        assert data["dry_run"] is True and data["count"] == len(ids) and all(isinstance(i, str) for i in ids)
    except (ValueError, KeyError, AssertionError):
        sys.exit("proton's preview could not be read, so nothing was planned")
    if not ids:
        print("nothing matches, so there is nothing to do")
        return
    shown = []
    for k in range(0, len(ids), CHUNK):
        text = clean(proton([*base, "--dry-run", "--", *ids[k:k + CHUNK]], profile, "text")).rstrip()
        if len(text.splitlines()) <= len(ids[k:k + CHUNK]):
            sys.exit("proton did not list the items, so nothing was planned")
        shown.append(text)
    print("\n".join(shown))
    print(f"\n{len(ids)} {kind}: {verb}" + (f" {target[0]} {clean(target[1])}" if target else ""))
    if not refs and len(ids) >= limit:
        print(f"the limit of {limit} is full, so more may match; run preview again after apply")
    if verb == "trash":
        days = json.loads(proton(["settings", "get"], profile)).get("auto_delete_spam_trash")
        if days != "off":
            print(f"WARNING: this account permanently deletes trashed mail after {days or 'a set time'}")
    os.makedirs(plan_dir(), mode=0o700, exist_ok=True)
    name = secrets.token_hex(6)
    fd = os.open(os.path.join(plan_dir(), name + ".json"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"base": base, "ids": ids, "profile": profile, "made": time.time()}, f)
    print(f"nothing was changed. After the user's yes: apply {name}")


def apply(name):
    if not name.isalnum():
        refuse("that is not a plan name")
    path = os.path.join(plan_dir(), name + ".json")
    try:
        with open(path, encoding="utf-8") as f:
            plan = json.load(f)
    except (OSError, ValueError):
        refuse("no such plan; it was already used or never made. Run preview again")
    os.remove(path)
    if time.time() - plan["made"] > MAX_AGE:
        refuse("the plan is more than an hour old. Run preview again")
    base, ids = plan["base"], plan["ids"]
    for k in range(0, len(ids), CHUNK):
        batch = ids[k:k + CHUNK]
        try:
            proton([*base, "--", *batch], plan["profile"])
        except SystemExit:
            print(f"stopped: {k} of {len(ids)} done, and the next {len(batch)} may or may not have changed. "
                  "Do not retry; check with list", file=sys.stderr)
            raise
    print(f"done: {' '.join(base[:-2] if base[-2] in ('--into', '--label') else base)} on {len(ids)}")


def listing(kind, args):
    filters, refs, _, profile, _ = parse(args, None)
    if refs:
        refuse("list takes filters only")
    data = json.loads(proton([kind, "list", *filters], profile))
    for row in data.get(kind, []):
        who = row.get("from_address") or ", ".join(str(s.get("address", s)) if isinstance(s, dict) else str(s) for s in row.get("senders") or [])
        when = time.strftime("%Y-%m-%d", time.localtime(row.get("time", 0)))
        unread = "unread" if row.get("unread") or row.get("num_unread") else "read"
        print(" | ".join([row["id"], when, unread, clean(who), clean(str(row.get("subject", "")).replace("\n", " "))]))
    print(f"{len(data.get(kind, []))} shown of {data.get('total', 'unknown')}")


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "apply":
        apply(a[1])
    elif len(a) >= 2 and a[0] == "list" and a[1] in KINDS:
        listing(a[1], a[2:])
    elif len(a) >= 3 and a[0] == "preview" and a[1] in KINDS and a[2] in VERBS:
        preview(a[1], a[2], a[3:])
    else:
        refuse("only list, preview and apply, on messages or conversations, with " + " ".join(VERBS))


if __name__ == "__main__":
    main()
