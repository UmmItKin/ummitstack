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

- **Status.** `sh skills/fix-git-conflict/scripts/conflict.sh status` prints `operation: rebase`, ours as the base branch and theirs as your commit.
- **Check.** `check` exits 1 while unmerged, and 0 after the file is resolved and added.
- **Proof.** Keep both outputs and exit codes.

## Gotchas

- Set `GIT_CONFIG_GLOBAL=/dev/null` so the user's git settings do not apply.
