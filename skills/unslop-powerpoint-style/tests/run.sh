#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/sequence.py
T=$(mktemp -d)
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
cat > "$T/spec.json" <<'EOF'
{"x":612,"y":198,"w":604,"lifelines":["Customer","Server"],"sections":[{"name":"Order","messages":[[0,1,"POST /orders"],[1,0,"302 /receipt"]]}]}
EOF
python3 "$s" "$T/spec.json" > "$T/out.svg" 2>"$T/err"
[ $? -eq 0 ] && ok "sequence.py runs on the documented spec" || bad "sequence.py failed on the documented spec: $(cat "$T/err")"
grep -q '<g id="sequence"' "$T/out.svg" && ok "the output has the sequence group" || bad "the sequence group is missing"
python3 - "$T/out.svg" <<'PY'
import re, sys
svg = open(sys.argv[1], encoding="utf-8").read()
if not re.search(r'<path d="M [^"Z]* L [^"Z]* L [^"Z]*" fill="none"', svg):
    sys.exit("no open chevron head path")
points = [0x2014, 0x2013] + list(range(0x2190, 0x2200)) + list(range(0x27F0, 0x2800)) + list(range(0x2B00, 0x2C00))
hit = next((c for c in points if chr(c) in svg), None)
if hit is not None:
    sys.exit(f"banned glyph U+{hit:04X}")
PY
[ $? -eq 0 ] && ok "the output draws chevron heads with paths and no banned glyph" || bad "the output has a glyph or no chevron head"
python3 - "$here/../templates" <<'PY'
import glob, os, sys, xml.etree.ElementTree as ET
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*.svg"))):
    ET.parse(p)
PY
[ $? -eq 0 ] && ok "every template parses as XML" || bad "a template does not parse as XML"
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
