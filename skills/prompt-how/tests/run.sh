#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/..
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

grep -q "^name: prompt-how$" "$s/SKILL.md" && ok "the name matches the folder" || bad "the name does not match"
grep -q "Use when" "$s/SKILL.md" && ok "the description says when to use it" || bad "no use-when cue"
grep -q "fan out these subagents" "$s/SKILL.md" && ok "the skill names the fan-out instruction" || bad "no fan-out instruction"
grep -q "Never give two subagents the same file" "$s/SKILL.md" && ok "disjoint files are required" || bad "no disjoint-file rule"
grep -q "Run it now" "$s/SKILL.md" && ok "the skill asks before running" || bad "no run confirmation"
t=$s/references/fan-out-template.md
[ -f "$t" ] && ok "the template exists" || bad "no template"
for part in "Fan out these subagents" "Shared brief" "Owns:" "Done when:" "Merge"; do
  grep -q "$part" "$t" && ok "the template has $part" || bad "the template is missing $part"
done
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
