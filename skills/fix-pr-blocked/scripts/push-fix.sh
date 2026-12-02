#!/bin/sh
# Usage: sh push-fix.sh PR [--dry-run]   (run inside the clone, after gh pr checkout PR)
# The only push of this skill: HEAD to the PR's own head branch, never forced.
# Exit 0 pushed, already there, or previewed. Exit 1 refused or the push failed. Exit 2 wrong usage.
set -u
pr=${1:-}; dry=${2:-}
[ -n "$pr" ] && { [ -z "$dry" ] || [ "$dry" = --dry-run ]; } && [ $# -le 2 ] || { echo "usage: sh push-fix.sh PR [--dry-run]" >&2; exit 2; }
refuse() { echo "refused: $1" >&2; exit 1; }
for t in git gh python3; do command -v "$t" >/dev/null 2>&1 || refuse "$t is not installed"; done
json=$(gh pr view "$pr" --json state,isCrossRepository,maintainerCanModify,headRefName,baseRefName,headRefOid,headRepositoryOwner) || refuse "gh could not read the pull request"
fields=$(printf '%s' "$json" | python3 -c '
import json, sys
d = json.load(sys.stdin)
print(d["state"], int(d["isCrossRepository"]), int(d["maintainerCanModify"]), d["headRefName"], d["baseRefName"], d["headRefOid"], (d.get("headRepositoryOwner") or {}).get("login") or "-")
') || refuse "the pull request data is incomplete"
read -r state cross canmod head base oid owner <<FIELDS
$fields
FIELDS
[ "$state" = OPEN ] || refuse "the pull request is $state"
case $head in "$base"|main|master) [ "$cross" = 1 ] || refuse "the head branch is $head, which is not a feature branch" ;; esac
if [ "$cross" = 1 ] && [ "$canmod" != 1 ]; then
  me=$(gh api user --jq .login 2>/dev/null)
  [ -n "$me" ] && [ "$me" = "$owner" ] || refuse "the branch is in a fork you cannot push to; send the findings to the author"
fi
branch=$(git symbolic-ref --quiet --short HEAD) || refuse "HEAD is detached; run gh pr checkout $pr"
remote=$(git config "branch.$branch.pushRemote" || git config "branch.$branch.remote") || refuse "this branch has no remote; run gh pr checkout $pr"
[ "$cross" = 1 ] && [ "$remote" = origin ] && refuse "origin is the base repository, not the fork"
[ "$(git config "branch.$branch.merge")" = "refs/heads/$head" ] || refuse "the checked out branch does not track $head; run gh pr checkout $pr"
[ -z "$(git status --porcelain --untracked-files=no)" ] || refuse "commit the fix first; tracked files have changes"
[ "$(git rev-parse HEAD)" = "$oid" ] && { echo "already pushed: $head is at $oid"; exit 0; }
git merge-base --is-ancestor "$oid" HEAD 2>/dev/null || refuse "$head moved or the history was rewritten; fetch it and apply the fix on top"
echo "push to: $remote $head"
git log --oneline "$oid..HEAD"
git diff --stat "$oid" HEAD
[ "$dry" = --dry-run ] && exit 0
git push "$remote" "HEAD:refs/heads/$head" || refuse "git rejected the push"
echo "pushed: $head is at $(git rev-parse HEAD)"
