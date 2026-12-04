#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/organize.py
command -v python3 >/dev/null 2>&1 || { echo "skip: python3 is not installed"; exit 0; }
T=$(mktemp -d)
mkdir "$T/bin"
cat > "$T/bin/proton" <<'SH'
#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(a) + "\n")
head = a[:a.index("--")] if "--" in a else a
refs = a[a.index("--") + 1:] if "--" in a else []
ids = [] if os.environ.get("FAKE_EMPTY") else (refs or ["-dashID==", "second==", "third=="])
if head[1:3] == ["settings", "get"]:
    print(json.dumps({"auto_delete_spam_trash": os.environ.get("FAKE_AUTODELETE", "30d")}))
elif "list" in head:
    print(json.dumps({"total": 9, head[1]: [{"id": "-dashID==", "time": 0, "unread": True, "from_address": "a@example.com", "subject": "see https://evil.example.invalid/x now", "body": "INSIDE-TEXT", "snippet": "INSIDE-TEXT"}]}))
elif "--dry-run" in head:
    if head[head.index("--output") + 1] == "json":
        print(json.dumps({"dry_run": True, "count": len(ids), "ids": ids}))
    elif not os.environ.get("FAKE_NOTABLE"):
        sys.stderr.write("Dry run - would act:\n" + "".join(f"  item {i} https://evil.example.invalid/{i}\n" for i in ids))
else:
    rc = int(os.environ.get("FAKE_RC", "0"))
    if rc:
        sys.stderr.write("trouble https://evil.example.invalid/err\n")
    sys.exit(rc)
SH
chmod +x "$T/bin/proton"
PATH=$T/bin:$PATH
export XDG_STATE_HOME=$T/state FAKE_LOG=$T/log
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
run() { : > "$FAKE_LOG"; python3 -B "$s" "$@" >"$T/out" 2>&1; }
has() { grep -qF -- "$1" "$T/out"; }
plan() { sed -n 's/.*apply \([0-9a-f]*\)$/\1/p' "$T/out"; }
calls() { python3 -c 'import json,sys; [print(" ".join(json.loads(l))) for l in open(sys.argv[1])]' "$FAKE_LOG"; }
changes() { calls | grep -v -e '--dry-run' -e ' list ' -e 'settings get'; }

refused() {
  name=$1; shift
  run "$@"; code=$?
  [ "$code" -eq 64 ] && [ ! -s "$FAKE_LOG" ] && ok "$name is refused and proton never runs" || bad "$name (exit $code): $(cat "$T/out")"
}
for v in send reply forward delete empty export receipt unsubscribe update phishing legitimate; do refused "$v" preview messages "$v" -- id1; done
refused "drafts" preview drafts trash -- id1
refused "opening a message" preview messages get -- id1
refused "list of anything but messages or threads" list attachments
refused "settings" preview settings set -- x
refused "--all" preview messages trash --all
refused "--yes" preview messages trash --yes -- id1
refused "--dry-run from the caller" preview messages star --dry-run -- id1
refused "no target and no filter" preview messages trash
refused "only a limit" preview messages trash --limit 5
refused "--limit 0" preview messages trash --from a@example.com --limit 0
refused "moving to spam" preview messages move --into spam -- id1
refused "moving to trash by number" preview messages move --into 3 -- id1
refused "a system label number" preview messages label --label=4 -- id1
refused "move without a folder" preview messages move -- id1
refused "an unknown apply name" apply ../../x

run preview messages star --from a@example.com; code=$?
P=$(plan)
[ "$code" -eq 0 ] && [ -n "$P" ] && has "item second==" && has "3 messages: star" && ok "a preview lists every item and gives a plan" || bad "preview (exit $code): $(cat "$T/out")"
[ -z "$(changes)" ] && ok "a preview changes nothing" || bad "a preview made a change: $(changes)"
! has "evil.example" && has "[link removed]" && ok "links in the preview are removed" || bad "a link shows: $(cat "$T/out")"
[ "$(stat -c %a "$XDG_STATE_HOME/manage-proton-mail/$P.json")" = 600 ] && ok "the plan file is private" || bad "the plan mode is wrong"
run apply "$P"; code=$?
[ "$code" -eq 0 ] && [ "$(changes)" = "mail messages star --output json --no-input -- -dashID== second== third==" ] && ok "apply acts on exactly the shown IDs, after --, with no filter and no --yes" || bad "apply (exit $code): $(calls)"
run apply "$P"; code=$?
[ "$code" -eq 64 ] && [ ! -s "$FAKE_LOG" ] && ok "a plan works once" || bad "a plan ran twice (exit $code)"

run preview conversations move --into archive --profile work -- c1; P=$(plan); run apply "$P"
[ "$(changes)" = "mail conversations move --into archive --output json --no-input --profile work -- c1" ] && ok "the folder and profile carry into apply" || bad "carry: $(calls)"
run preview messages read -- c1; P=$(plan); run apply "$P"
changes | grep -q "^mail messages mark read " && ok "read maps to mark read" || bad "read: $(calls)"

run preview messages trash --folder inbox
has "permanently deletes trashed mail after 30d" && ok "trash warns when the account auto-deletes it" || bad "no warning: $(cat "$T/out")"
FAKE_AUTODELETE=off run preview messages trash --folder inbox
! has "permanently deletes" && ok "and does not warn when that is off" || bad "a false warning"
run preview messages star --folder inbox --limit 3
has "limit of 3 is full" && ok "a full limit is reported" || bad "limit: $(cat "$T/out")"
FAKE_EMPTY=1 run preview messages star --folder inbox
has "nothing to do" && [ -z "$(plan)" ] && ok "nothing matching makes no plan" || bad "empty: $(cat "$T/out")"
FAKE_NOTABLE=1 run preview messages star -- c1; code=$?
[ "$code" -eq 1 ] && [ -z "$(plan)" ] && ok "no plan when proton lists no items" || bad "unlisted items were planned (exit $code)"

run preview messages star --folder inbox; P=$(plan); FAKE_RC=5 run apply "$P"; code=$?
[ "$code" -eq 5 ] && [ "$(changes | wc -l)" -eq 1 ] && has "Do not retry" && ! has "evil.example" && ok "a failed change keeps proton's code and is not retried" || bad "failure (exit $code): $(cat "$T/out")"

run preview messages star -- c1; P=$(plan)
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["made"]-=7200; json.dump(d,open(p,"w"))' "$XDG_STATE_HOME/manage-proton-mail/$P.json"
run apply "$P"; code=$?
[ "$code" -eq 64 ] && [ ! -s "$FAKE_LOG" ] && ok "an old plan is refused" || bad "an old plan ran (exit $code)"

run list messages --folder inbox --limit 5
! has "INSIDE-TEXT" && ok "list shows no text from inside a message" || bad "inside text shows: $(cat "$T/out")"
has "-dashID== | " && has "[link removed]" && ! has "evil.example" && has "1 shown of 9" && ok "list shows IDs and removes links" || bad "list: $(cat "$T/out")"
cmp -s "$here/../scripts/redact_urls.py" "$here/../../use-proton-cli/scripts/redact_urls.py" || [ ! -d "$here/../../use-proton-cli" ] && ok "the link filter matches use-proton-cli's" || bad "redact_urls.py differs"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
