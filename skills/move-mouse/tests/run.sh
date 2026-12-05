#!/bin/sh
# Usage: sh tests/run.sh
# Uses a fake hyprctl, so the real cursor never moves.
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/move.py
command -v python3 >/dev/null 2>&1 || { echo "skip: python3 is not installed"; exit 0; }
T=$(mktemp -d)
mkdir "$T/bin" "$T/none"
cat > "$T/bin/hyprctl" <<'SH'
#!/usr/bin/env python3
import os, re, sys
a = sys.argv[1:]
d = os.environ["FAKE_DIR"]
pos = d + "/pos"
open(d + "/log", "a").write(" ".join(a) + "\n")
if a[0] == "cursorpos":
    n = int(open(d + "/reads").read() or 0) + 1 if os.path.exists(d + "/reads") else 1
    open(d + "/reads", "w").write(str(n))
    if os.environ.get("FAKE_GRAB") and n == int(os.environ["FAKE_GRAB"]):
        open(pos, "w").write("5, 5")
    print(open(pos).read())
elif a[0] == "monitors":
    print('[{"x":0,"y":0,"width":1920,"height":1200,"scale":1,"transform":0}]')
else:
    mode = os.environ.get("FAKE_MODE", "lua")
    m = re.search(r"x = (\d+), y = (\d+)", a[1]) if mode == "lua" else (re.match(r"(\d+) (\d+)", " ".join(a[2:])) if mode == "old" and a[1] == "movecursor" else None)
    if m:
        open(pos, "w").write(f"{m.group(1)}, {m.group(2)}")
SH
chmod +x "$T/bin/hyprctl"
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
run() { rm -f "$T/log" "$T/reads"; echo "100, 100" > "$T/pos"; env PATH="$T/bin:$PATH" FAKE_DIR="$T" python3 -B "$s" "$@" >"$T/out" 2>&1; }
at() { [ "$(tr -d '\n' < "$T/pos")" = "$1" ]; }
moves() { if [ -f "$T/log" ]; then grep -c '^dispatch' "$T/log"; else echo 0; fi; }

run 900 600 --seconds 0.1; code=$?
[ "$code" -eq 0 ] && at "900, 600" && [ "$(moves)" -ge 8 ] && ok "it glides in many steps and arrives exactly" || bad "glide (exit $code, $(moves) moves): $(cat "$T/out")"
! grep -qiE 'click|sendshortcut|keyword' "$T/log" && ok "it only moves" || bad "it did more than move"
FAKE_MODE=old run 900 600 --seconds 0.1; code=$?
[ "$code" -eq 0 ] && at "900, 600" && ok "the older dispatch syntax is detected" || bad "old syntax (exit $code): $(cat "$T/out")"
FAKE_MODE=none run 900 600 --seconds 0.1; code=$?
[ "$code" -eq 1 ] && at "100, 100" && ok "a cursor that does not move is an error" || bad "no movement (exit $code)"
FAKE_GRAB=10 run 900 600 --seconds 0.1; code=$?
[ "$code" -eq 3 ] && at "5, 5" && ok "it stops when someone else moves the cursor" || bad "grab (exit $code): $(cat "$T/out")"
run 5000 10; code=$?
[ "$code" -eq 2 ] && [ "$(moves)" -eq 0 ] && ok "a point off every screen is refused before any move" || bad "off screen (exit $code)"
run 900 600 --seconds 30; code=$?
[ "$code" -eq 2 ] && ok "a long duration is refused" || bad "duration (exit $code)"
run 900 600 --loop; code=$?
[ "$code" -eq 2 ] && ok "there is no loop option" || bad "loop accepted (exit $code)"
run 900 600 --dry-run; code=$?
[ "$code" -eq 0 ] && [ "$(moves)" -eq 0 ] && at "100, 100" && ok "a dry run does not move" || bad "dry run (exit $code)"
secs() { sed -n 's/.* in \([0-9.]*\) s,.*/\1/p' "$T/out"; }
run 130 110 --dry-run; near=$(secs); run 1800 1100 --dry-run; far=$(secs)
awk -v n="$near" -v f="$far" 'BEGIN { exit !(n > 0 && n < f && f <= 0.6) }' && ok "a near target is quicker than a far one, and none takes over 0.6 s" || bad "durations near=$near far=$far"
env PATH="$T/none" FAKE_DIR="$T" "$(command -v python3)" -B "$s" 1 1 >/dev/null 2>&1; [ $? -eq 1 ] && ok "a missing hyprctl is exit 1" || bad "missing hyprctl"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
