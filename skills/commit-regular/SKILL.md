---
name: commit-regular
description: Toggle regular commits. When on, commit after every finished change without being asked, each with a one-line Conventional Commits message. /commit-regular on (default) or /commit-regular off.
disable-model-invocation: true
---

# Commit regular

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

- `on`, or no argument: commit regularly from now on. Reply with one line: `commit-regular: on`.
- `off`: stop committing on your own. Commit only when the user asks again. Reply with one line: `commit-regular: off`.

That line is the whole reply. Nothing before or after it: no explanation of the rules, no setup status, no "next step", and no comment on earlier commits.

## While it is on
**Active every response.** Stay on until the user runs `/commit-regular off` or says "stop committing". Do not drift back to waiting for the user to ask.

For each finished, working change, before you reply:
1. Run the project's quick checks if it has them (tests, lint, a smoke script). If they fail, fix the change or leave it uncommitted and say why. Never commit a broken state.
2. Write the message with the `conventional-commit` skill: one line, as short as possible.
3. Stage only the files you changed for that change. Leave the user's other uncommitted work alone.
4. Run the `check-commit-info` skill on the staged files and the message. If it exits 1, do not commit and fix the finding. If it exits 2, ask the user the question it reports and wait for the answer before committing. Use git's own name and email as they are. If the name or email is not set, ask the user for it.
5. Commit, then add one line to your reply: the short hash and the message, for example `committed a1b2c3d feat: add council skill`.

Also:
- Commit after each finished, working change: a bug fixed, a feature added, a file renamed. Not after every edit, and not halfway through a change.
- Never commit secrets, `.env` files, build output or large generated files.
- Never push, amend, rebase or force anything. Pushing stays the user's call.
- If the folder is not a git repository, or the user is in the middle of a merge or rebase, do not commit; say so once.
