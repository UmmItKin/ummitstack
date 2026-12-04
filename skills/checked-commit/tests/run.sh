#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
skill=$here/../SKILL.md
other=$here/../../check-commit-info/scripts
[ -f "$other/hook.py" ] || { echo "skip: check-commit-info is not installed next to this skill"; exit 0; }
T=$(mktemp -d)
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

git init -q "$T/repo" && cd "$T/repo" || exit 1
git config user.name "Zed Tester"; git config user.email zed@example.com
mkdir src tests; echo a > src/search.py; echo b > tests/test_search.py

example=$(awk '/^## Example/{e=1} e && /^```sh/{b=1; next} b && /^```/{exit} b' "$skill")
stage=$(printf '%s\n' "$example" | grep '^git add ')
commit=$(printf '%s\n' "$example" | grep '^git commit ')
hooked() {
  python3 -c 'import json,sys; print(json.dumps({"tool_input":{"command":sys.argv[1]},"cwd":sys.argv[2]}))' "$1" "$PWD" | python3 -B "$other/hook.py"
}

[ -z "$(hooked "$stage")" ] && sh -c "$stage" && ok "the documented stage command passes the hook and stages" || bad "the stage step is stopped or fails"
out=$(sh "$other/check.sh" "feat: add search")
[ "$out" = ok ] && ok "the documented check passes on the staged files" || bad "check.sh said: $out"
hooked "$commit" | grep -q "check what you are doing" && ok "the documented commit is stopped once for a review" || bad "the hook did not ask for a review: $(hooked "$commit")"
[ -z "$(hooked "$commit")" ] && sh -c "$commit" && [ "$(git log -1 --format=%s)" = "feat: add search" ] && ok "the same command then commits" || bad "the retry did not commit"
hooked "$stage && $commit" | grep -q "separate call" && ok "joining the steps in one call is refused, so they stay separate" || bad "a joined call was accepted"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
