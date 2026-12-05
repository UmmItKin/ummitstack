# Fix a git conflict

A user whose merge or rebase stopped gets the sides named correctly and a done check.

## Sub-features

- `status` names the operation, ours, theirs, each path, and how to continue or back out.
- `check` fails on unmerged paths and added conflict markers.

## How to get to it (user POV)

- Type `/fix-git-conflict`, or say there is a merge conflict.

## Driving it in a temporary repository

Preconditions:

- Make a repository with one file changed on two branches, then rebase so it stops.

- **Status.** From inside the temporary repository, run `sh <repo>/skills/fix-git-conflict/scripts/conflict.sh status` (use the absolute path to `conflict.sh`). It prints `operation: rebase`, ours as the base branch and theirs as your commit.
- **Check.** `check` exits 1 while unmerged, still exits 1 after `git add` if conflict markers remain in the file, and exits 0 after the markers are removed and the resolved file is added.
- **Proof.** Keep both outputs and exit codes.

## Gotchas

- Set `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1` along with `GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME`, and `GIT_COMMITTER_EMAIL` so the user's git settings do not apply and commits in the temporary repository still succeed.
