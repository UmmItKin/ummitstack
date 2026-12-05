#!/bin/sh
# Usage: sh tests/run.sh
# Runs every gws drive command in SKILL.md with --dry-run in an empty HOME, so nothing is sent and no account is used.
set -u
here=$(cd "$(dirname "$0")" && pwd)
skill=$here/../SKILL.md
command -v gws >/dev/null 2>&1 || { echo "skip: gws is not installed"; exit 0; }
T=$(mktemp -d)
cache=$HOME
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
dry() { (cd "$T" && env -u GOOGLE_WORKSPACE_CLI_TOKEN -u GOOGLE_WORKSPACE_CLI_CREDENTIALS_FILE HOME="$T" sh -c "$1 --dry-run" 2>&1); }

if ! dry 'gws drive files list' | grep -q '"dry_run": true'; then
  echo "skip: gws cannot load the Drive API description (no network)"; exit 0
fi

awk '/^```sh/{b=1; next} /^```/{b=0} b && /^gws drive /' "$skill" | sed 's/ | jq .*$//' > "$T/commands"
n=0
while IFS= read -r line; do
  n=$((n + 1))
  case $line in *'$ID'*) line="ID=abc; $line" ;; esac
  out=$(dry "$line")
  printf '%s' "$out" | grep -q '"dry_run": true' && ok "command $n is accepted by gws" || bad "command $n is rejected: $line"
done < "$T/commands"
[ "$n" -ge 10 ] && ok "all $n documented drive commands were tried" || bad "only $n commands were found in SKILL.md"
dry "gws drive files get --params '{\"fileId\": \"x\", \"alt\": \"media\"}' --output ../x" | grep -q "outside the current directory" && ok "an output outside the current folder is refused, as documented" || bad "the output limit changed"
gws auth login --help 2>&1 | grep -q -- '--readonly' && ok "the documented --readonly flag exists" || bad "--readonly is gone"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
