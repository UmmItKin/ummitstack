#!/bin/sh
# Usage: sh conflict.sh status|check   (run inside the repository; reads only, changes nothing)
# status: the stopped operation, which commit "ours" and "theirs" are, and each conflicted path.
# check:  exit 1 while a path is unmerged or a staged or unstaged change adds a conflict marker.
# Exit 0 fine, 1 problem found or not a git repository, 2 wrong usage.
set -u
cmd=${1:-}
case $cmd in status|check) ;; *) echo "usage: sh conflict.sh status|check" >&2; exit 2 ;; esac
top=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "not a git repository" >&2; exit 1; }
cd "$top" || exit 1

has() { [ -e "$(git rev-parse --git-path "$1")" ]; }
subject() { git log -1 --format='%h %s' "$1" 2>/dev/null || echo unknown; }
unmerged() { git -c core.quotePath=false diff --name-only --diff-filter=U; }

if [ "$cmd" = check ]; then
  bad=0
  if [ -n "$(unmerged)" ]; then unmerged | sed 's/^/unmerged: /'; bad=1; fi
  marked=$( { git -c core.quotePath=false diff -U0 --no-color --no-ext-diff --src-prefix=a/ --dst-prefix=b/; git -c core.quotePath=false diff --cached -U0 --no-color --no-ext-diff --src-prefix=a/ --dst-prefix=b/; } |
    awk '/^\+\+\+ /{f=substr($0,7); sub(/\t$/,"",f); next} /^\+(<<<<<<<|>>>>>>>|\|\|\|\|\|\|\|)( |$)/{print f}' | sort -u)
  if [ -n "$marked" ]; then printf '%s\n' "$marked" | sed 's/^/conflict markers: /'; bad=1; fi
  [ "$bad" -eq 0 ] && echo "clean: nothing unmerged and no added conflict markers"
  exit "$bad"
fi

theirs=
if has rebase-merge; then
  op=rebase; theirs="$(subject REBASE_HEAD) (your commit being replayed)"; next="git rebase --continue"; stop="git rebase --abort"
  ours="$(subject HEAD) (the branch you are rebasing onto, plus commits already replayed)"
elif has rebase-apply/applying; then
  op="am"; theirs="the patch being applied"; next="git am --continue"; stop="git am --abort"
elif has rebase-apply; then
  op=rebase; theirs="$(subject REBASE_HEAD) (your commit being replayed)"; next="git rebase --continue"; stop="git rebase --abort"
  ours="$(subject HEAD) (the branch you are rebasing onto, plus commits already replayed)"
elif has MERGE_HEAD; then
  op=merge; theirs="$(subject MERGE_HEAD) (the branch being merged in)"; next="git merge --continue"; stop="git merge --abort"
elif has CHERRY_PICK_HEAD; then
  op=cherry-pick; theirs="$(subject CHERRY_PICK_HEAD) (the commit being picked)"; next="git cherry-pick --continue"; stop="git cherry-pick --abort"
elif has REVERT_HEAD; then
  op=revert; theirs="the state before $(subject REVERT_HEAD) (the undo)"; next="git revert --continue"; stop="git revert --abort"
elif [ -n "$(unmerged)" ]; then
  if has SQUASH_MSG; then op="squash merge"; theirs="the branch being squashed in"; next="git commit"; stop="ask before undoing: git reset --merge"
  else op="stash apply or checkout"; theirs="the stashed or checked out changes"; next="nothing to continue; drop the stash only after check passes"; stop="ask before undoing: git reset --merge"; fi
else
  echo "operation: none (no stopped merge, rebase, cherry-pick or revert, and nothing unmerged)"
  exit 0
fi
echo "operation: $op"
echo "ours:   ${ours:-$(subject HEAD) (your current branch)}"
echo "theirs: $theirs"
echo "conflicts:"
git status --porcelain -z | tr '\0' '\n' | while IFS= read -r line; do
  code=$(printf '%s' "$line" | cut -c1-2); path=$(printf '%s' "$line" | cut -c4-)
  case $code in
    UU) why="both changed: edit the file" ;;
    AA) why="both added: decide the content" ;;
    DU) why="deleted in ours, changed in theirs: keep or git rm" ;;
    UD) why="changed in ours, deleted in theirs: keep or git rm" ;;
    DD) why="both deleted or renamed away: git rm, then check the new names" ;;
    AU) why="added in ours only, usually a rename conflict: pick the name" ;;
    UA) why="added in theirs only, usually a rename conflict: pick the name" ;;
    *) continue ;;
  esac
  echo "  $code $path  ($why)"
done
[ -n "$(unmerged)" ] || echo "  none left; run check, then continue"
echo "continue: $next"
echo "back out: $stop"
