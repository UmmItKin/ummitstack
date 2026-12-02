#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/conflict.sh
command -v git >/dev/null 2>&1 || { echo "skip: git is not installed"; exit 0; }
T=$(mktemp -d)
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_EDITOR=true
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
st() { sh "$s" status >"$T/out" 2>&1; }
ck() { sh "$s" check >"$T/out" 2>&1; }
has() { grep -qF -- "$1" "$T/out"; }

mk() {
  cd "$T" && git init -q -b main "$1" && cd "$1" || exit 1
  printf 'base\n' > a; printf 'keep\n' > 'd e'; git add .; git commit -qm base
  git switch -qc feat; printf 'feat\n' > a; printf 'feat-d\n' > 'd e'; git commit -qam "feat change"
  git switch -q main; printf 'main\n' > a; git rm -q 'd e'; git commit -qam "main change"
}

mk merge; git merge feat >/dev/null 2>&1
head_before=$(git rev-parse HEAD); porc_before=$(git status --porcelain)
st
has "operation: merge" && has "ours:" && grep -q "^ours: .*main change" "$T/out" && grep -q "^theirs: .*feat change" "$T/out" && ok "merge: ours is main, theirs is the merged branch" || bad "merge sides are wrong: $(cat "$T/out")"
has "UU a" && has "DU d e" && ok "each conflict has its code, including a path with a space" || bad "the conflict list is wrong: $(cat "$T/out")"
[ "$(git rev-parse HEAD)" = "$head_before" ] && [ "$(git status --porcelain)" = "$porc_before" ] && [ -e "$(git rev-parse --git-path MERGE_HEAD)" ] && ok "status changes nothing" || bad "status changed the repository"
ck; code=$?
[ "$code" -eq 1 ] && has "unmerged: a" && has "unmerged: d e" && ok "check fails while paths are unmerged" || bad "unmerged paths passed (exit $code): $(cat "$T/out")"
git add a; git rm -qf 'd e'
ck; code=$?
[ "$code" -eq 1 ] && has "conflict markers: a" && ok "check fails when markers were staged by git add" || bad "staged markers passed (exit $code): $(cat "$T/out")"
printf 'main and feat\n' > a; git add a
ck; code=$?
[ "$code" -eq 0 ] && ok "check passes after a real resolution" || bad "a good resolution failed (exit $code): $(cat "$T/out")"
printf 'x\n<<<<<<< HEAD\ny\n' >> a
ck; code=$?
[ "$code" -eq 1 ] && has "conflict markers: a" && ok "check fails on an unstaged marker" || bad "an unstaged marker passed (exit $code)"
printf 'main and feat\n' > a; printf 'Title\n=======\n' > R.md; git add a R.md
printf '>>>>>>> x\n' > 'n m'; git add 'n m'
git config diff.noprefix true
ck; has "conflict markers: n m" && ok "a marked path with a space is named whole, even with diff.noprefix" || bad "the path is wrong: $(cat "$T/out")"
git rm -qf 'n m'
ck; code=$?
[ "$code" -eq 0 ] && ok "a Markdown underline heading is not a marker" || bad "a heading was flagged: $(cat "$T/out")"

mk rebase; git switch -q feat; git rebase main >/dev/null 2>&1
st
has "operation: rebase" && grep -q "^ours: .*main change" "$T/out" && grep -q "^theirs: .*feat change.*your commit" "$T/out" && has "git rebase --continue" && ok "rebase: ours is the base branch, theirs is your commit" || bad "rebase sides are wrong: $(cat "$T/out")"

mk pick; git cherry-pick feat >/dev/null 2>&1
st
has "operation: cherry-pick" && grep -q "^theirs: .*feat change" "$T/out" && ok "cherry-pick is detected with the picked commit" || bad "cherry-pick is wrong: $(cat "$T/out")"

mk revert; printf 'again\n' > a; git commit -qam later; git revert --no-edit HEAD~1 >/dev/null 2>&1
st
has "operation: revert" && has "git revert --abort" && ok "revert is detected" || bad "revert is wrong: $(cat "$T/out")"

mk stash; printf 'stashed\n' > a; git stash -q; printf 'newer\n' > a; git commit -qam newer; git stash pop >/dev/null 2>&1
st
has "operation: stash apply or checkout" && has "drop the stash only after check passes" && ok "a stash pop conflict is detected" || bad "stash is wrong: $(cat "$T/out")"

mk wt; git switch -q --detach; git worktree add -q "$T/linked" main && cd "$T/linked" && git merge feat >/dev/null 2>&1
st
has "operation: merge" && ok "the operation is detected in a linked worktree" || bad "a linked worktree is wrong: $(cat "$T/out")"

mk clean
st; code=$?
[ "$code" -eq 0 ] && has "operation: none" && ok "a clean repository reports none" || bad "clean is wrong (exit $code): $(cat "$T/out")"
mkdir -p "$T/plain"; cd "$T/plain"
GIT_CEILING_DIRECTORIES="$T" sh "$s" status >/dev/null 2>&1; code=$?
[ "$code" -eq 1 ] && ok "outside a repository is exit 1" || bad "outside a repository gave exit $code"
sh "$s" resolve >/dev/null 2>&1; [ $? -eq 2 ] && ok "an unknown command is exit 2" || bad "an unknown command was accepted"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
