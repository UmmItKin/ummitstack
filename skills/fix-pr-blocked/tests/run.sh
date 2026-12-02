#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/push-fix.sh
for t in git python3; do command -v "$t" >/dev/null 2>&1 || { echo "skip: $t is not installed"; exit 0; }; done
T=$(mktemp -d)
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
mkdir "$T/bin"
cat > "$T/bin/gh" <<'SH'
#!/bin/sh
case "$1 $2" in
  "pr view") printf '{"state":"%s","isCrossRepository":%s,"maintainerCanModify":%s,"headRefName":"%s","baseRefName":"main","headRefOid":"%s","headRepositoryOwner":{"login":"someone"}}\n' "${STATE:-OPEN}" "${CROSS:-false}" "${CANMOD:-false}" "${HEADREF:-feat}" "$OID" ;;
  "api user") echo "${ME:-nobody}" ;;
esac
SH
chmod +x "$T/bin/gh"
PATH=$T/bin:$PATH
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
run() { sh "$s" "$@" >"$T/out" 2>&1; }
has() { grep -qF -- "$1" "$T/out"; }
remote_head() { git -C "$T/remote.git" rev-parse "refs/heads/$1" 2>/dev/null; }

mk() {
  rm -rf "$T/remote.git" "$T/clone"
  git init -q --bare -b main "$T/remote.git"
  git init -q -b main "$T/clone" && cd "$T/clone" || exit 1
  git remote add origin "$T/remote.git"
  echo base > a; git add a; git commit -qm base; git push -q origin main
  git switch -qc feat; echo pr > a; git commit -qam pr; git push -q -u origin feat
  OID=$(git rev-parse HEAD); export OID
  echo fixed > a; git commit -qam fix
}

mk; run 7 --dry-run; code=$?
[ "$code" -eq 0 ] && [ "$(remote_head feat)" = "$OID" ] && has "push to: origin feat" && has "fix" && ok "a dry run shows the commits and pushes nothing" || bad "dry run (exit $code): $(cat "$T/out")"
run 7; code=$?
[ "$code" -eq 0 ] && [ "$(remote_head feat)" = "$(git rev-parse HEAD)" ] && ok "the fix lands on the head branch" || bad "push (exit $code): $(cat "$T/out")"
OID=$(git rev-parse HEAD) run 7; code=$?
[ "$code" -eq 0 ] && has "already pushed" && ok "running again changes nothing" || bad "second run (exit $code): $(cat "$T/out")"

refused() {
  name=$1; want=$2; shift 2
  before=$(git -C "$T/remote.git" for-each-ref)
  env "$@" sh "$s" 7 >"$T/out" 2>&1; code=$?
  [ "$code" -eq 1 ] && has "$want" && [ "$(git -C "$T/remote.git" for-each-ref)" = "$before" ] && ok "$name is refused and nothing is pushed" || bad "$name (exit $code): $(cat "$T/out")"
}
mk
refused "a closed pull request" "is CLOSED" STATE=CLOSED
refused "a fork without permission" "cannot push to" CROSS=true
refused "a fork push that would go to the base repository" "origin is the base repository" CROSS=true CANMOD=true
refused "a head branch named main" "not a feature branch" HEADREF=main
refused "a branch that tracks something else" "does not track" HEADREF=other
echo dirty > a; refused "an uncommitted change" "commit the fix first" X=1; git checkout -q a

mk
git -C "$T/remote.git" update-ref refs/heads/feat "$(git -C "$T/remote.git" commit-tree -p "$OID" -m theirs "$OID^{tree}")"
refused "a branch someone else moved" "moved or the history was rewritten" OID="$(remote_head feat)"
refused "a push git rejects" "git rejected the push" X=1
mk; git reset -q --hard HEAD~2; echo rewritten > a; git commit -qam rewritten
refused "a rewritten history" "history was rewritten" X=1

mk; git remote add fork "$T/remote.git"; git config branch.feat.remote fork
CROSS=true ME=someone run 7; code=$?
[ "$code" -eq 0 ] && [ "$(remote_head feat)" = "$(git rev-parse HEAD)" ] && ok "your own fork is allowed" || bad "own fork (exit $code): $(cat "$T/out")"

run; [ $? -eq 2 ] && run 7 --force; [ $? -eq 2 ] && ok "no argument and an unknown flag are exit 2" || bad "usage handling is wrong"
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
