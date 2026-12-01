#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
script=$here/../scripts/no-coauthor.py
T=$(mktemp -d)
trap 'rm -rf "$T"' 0
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

printf '{ not json\n' > "$T/bad.json"
cp "$T/bad.json" "$T/bad.copy"
python3 "$script" "$T/bad.json" >/dev/null 2>&1
code=$?
[ "$code" -ne 0 ] && cmp -s "$T/bad.json" "$T/bad.copy" && ok "invalid JSON fails and is left byte-identical" || bad "invalid JSON was changed or accepted"

printf '{"model": "x"}\n' > "$T/settings.json"
out1=$(python3 "$script" "$T/settings.json")
code1=$?
out2=$(python3 "$script" "$T/settings.json")
code2=$?
[ "$code1" -eq 0 ] && [ "$out1" = "set" ] && [ "$code2" -eq 0 ] && [ "$out2" = "already set" ] && ok "the first run sets and the second says already set" || bad "the set or already set output is wrong"

python3 - "$T/settings.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["model"] == "x", d
assert d["attribution"] == {"commit": "", "pr": ""}, d
PY
[ $? -eq 0 ] && ok "unrelated keys survive" || bad "an unrelated key was lost"

printf '{"model": "x", "attribution": {"keep": "yes"}}\n' > "$T/merge.json"
python3 "$script" "$T/merge.json" >/dev/null
python3 - "$T/merge.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["attribution"] == {"keep": "yes", "commit": "", "pr": ""}, d
PY
[ $? -eq 0 ] && ok "an existing attribution key survives" || bad "an existing attribution key was lost"

printf '{"model": "x"}\n' > "$T/mode.json"
chmod 600 "$T/mode.json"
python3 "$script" "$T/mode.json" >/dev/null
[ "$(stat -c %a "$T/mode.json")" = 600 ] && ok "the settings file keeps mode 600" || bad "the settings file mode changed"

printf '{"model": "x"}\n' > "$T/target.json"
ln -s target.json "$T/link.json"
python3 "$script" "$T/link.json" >/dev/null
[ -L "$T/link.json" ] && python3 - "$T/target.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["attribution"] == {"commit": "", "pr": ""}, d
PY
[ $? -eq 0 ] && ok "a symlinked settings file is preserved" || bad "a symlinked settings file was replaced"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
