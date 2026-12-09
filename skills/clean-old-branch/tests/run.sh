#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/branches.sh
command -v git >/dev/null 2>&1 || { echo "skip: git is not installed"; exit 0; }
T=$(mktemp -d)
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
pass=0; fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
has() { grep -qxF -- "$1" "$T/out"; }

cd "$T" && git init -q -b main r && cd r || exit 1
echo a > f; git add f; git commit -qm base
git branch done1; git branch done2
git switch -qc open1; echo b > f; git commit -qam open; git switch -q main
git worktree add -q ../wt -b wtbranch
git switch -qc cur; 

sh "$s" list >"$T/out" 2>&1
has "base: main" && has "merged done1" && has "merged done2" && ok "list names merged branches" || bad "list wrong: $(cat "$T/out")"
! has "merged open1" && ! has "merged main" && ! has "merged cur" && ! has "merged wtbranch" && ok "list skips unmerged, base, current and worktree branches" || bad "list leaked a protected branch: $(cat "$T/out")"

sh "$s" delete done1 open1 main cur wtbranch >"$T/out" 2>&1; code=$?
has "deleted done1" && has "kept open1 (not merged or not found)" && has "refused main (base, current or checked out)" && has "refused cur (base, current or checked out)" && has "refused wtbranch (base, current or checked out)" && [ "$code" -eq 1 ] && ok "delete removes merged only and refuses protected" || bad "delete wrong (exit $code): $(cat "$T/out")"
git show-ref -q --verify refs/heads/open1 && git show-ref -q --verify refs/heads/done2 && ! git show-ref -q --verify refs/heads/done1 && ok "only the named merged branch is gone" || bad "wrong branches remain"

sh "$s" delete >"$T/out" 2>&1; code=$?
[ "$code" -eq 2 ] && ok "delete with no name fails" || bad "no-name delete exit $code"

git remote add origin "$T/r"; git branch -f gone1 open1; git config branch.gone1.remote origin; git config branch.gone1.merge refs/heads/gone1
git update-ref refs/remotes/origin/gone1 open1; git update-ref -d refs/remotes/origin/gone1
sh "$s" list >"$T/out" 2>&1
has "gone gone1" && ok "a branch whose upstream is gone is listed as gone" || bad "gone missing: $(cat "$T/out")"

cd "$T" && mkdir plain && cd plain && sh "$s" list >"$T/out" 2>&1; code=$?
[ "$code" -eq 1 ] && ok "outside a repository exits 1" || bad "non-repo exit $code"
rm -rf "$T"
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
