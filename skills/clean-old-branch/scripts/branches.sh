#!/bin/sh
# Usage: sh branches.sh list [base] | sh branches.sh delete <branch>...
set -u
git rev-parse --git-dir >/dev/null 2>&1 || { echo "not a git repository" >&2; exit 1; }
cur=$(git symbolic-ref -q --short HEAD || true)

base_of() {
  if [ -n "${1:-}" ]; then echo "$1"; return; fi
  b=$(git symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')
  for c in $b main master; do
    [ -n "$c" ] && git show-ref -q --verify "refs/heads/$c" && { echo "$c"; return; }
  done
  echo "$cur"
}

# branches that must never be deleted: base, current, checked out in a worktree
protected() {
  { echo "$1"; echo "$cur"; git worktree list --porcelain | sed -n 's|^branch refs/heads/||p'; } | sort -u
}

case "${1:-}" in
  list)
    base=$(base_of "${2:-}")
    git show-ref -q --verify "refs/heads/$base" || { echo "base branch not found: $base" >&2; exit 1; }
    prot=$(protected "$base")
    echo "base: $base"
    git for-each-ref --merged="$base" --format='%(refname:short)' refs/heads | while IFS= read -r b; do
      printf '%s\n' "$prot" | grep -qxF -- "$b" || echo "merged $b"
    done
    git for-each-ref --no-merged="$base" --format='%(refname:short) %(upstream:track)' refs/heads | while IFS= read -r l; do
      b=${l% \[gone\]}
      [ "$b" != "$l" ] && ! printf '%s\n' "$prot" | grep -qxF -- "$b" && echo "gone $b"
    done
    ;;
  delete)
    shift
    [ "$#" -gt 0 ] || { echo "no branch given" >&2; exit 2; }
    prot=$(protected "$(base_of "")")
    rc=0
    for b in "$@"; do
      if printf '%s\n' "$prot" | grep -qxF -- "$b"; then echo "refused $b (base, current or checked out)"; rc=1; continue; fi
      # -d refuses a branch that is not merged, so unmerged work is never lost
      if git branch -d -- "$b" >/dev/null 2>&1; then echo "deleted $b"; else echo "kept $b (not merged or not found)"; rc=1; fi
    done
    exit $rc
    ;;
  *) echo "usage: branches.sh list [base] | delete <branch>..." >&2; exit 2 ;;
esac
