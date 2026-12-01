#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/scan.py
T=$(mktemp -d)
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
printf 'The report describes the build.\n' > "$T/clean.txt"
python3 "$s" "$T/clean.txt" >/dev/null 2>&1
[ $? -eq 0 ] && ok "clean text exits 0" || bad "clean text did not exit 0"
printf "It's not a bug, it's a feature.\n" > "$T/tell.txt"
python3 "$s" "$T/tell.txt" >/dev/null 2>&1
[ $? -eq 1 ] && ok "a strong tell exits 1" || bad "a strong tell did not exit 1"
cat > "$T/fenced.txt" <<'EOF'
The report describes the build.

```
It's not a bug, it's a feature.
```
EOF
python3 "$s" "$T/fenced.txt" >/dev/null 2>&1
[ $? -eq 0 ] && ok "a fenced code block is masked" || bad "a fenced code block was scanned"
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
