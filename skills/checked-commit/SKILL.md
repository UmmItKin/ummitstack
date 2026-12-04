---
name: checked-commit
description: Commit only after check-commit-info has passed on the staged files and the exact message, in steps the commit check hook accepts. Use whenever the user says commit, commit it or commit this, asks for a safe or checked commit, or types /checked-commit.
---

# Checked commit

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

An argument, when given, says what to commit or is the message. Each step is its own call. Do not put them in one script: a commit inside a script is invisible to the commit check hook.

## Rules
- Commit only when the user asked for it. Never push, amend, rebase, force, or pass `--author` or `--no-verify`.
- No commit without a passing check on exactly what is staged and exactly that message. If either changes, check again.
- This skill needs `check-commit-info`. If it is not installed, stop and print `npx skills add UmmItKin/ummitstack --skill check-commit-info`.

## Steps
1. Look: `git status --short` and `git diff`. Stop if a merge or rebase is in progress. If the index already holds files you did not stage, ask before going on.
2. Stage only the files of this change, by name, in one call: `git add -- <paths>`. Unrelated changes are a separate commit, or stay unstaged.
3. Write the message with the `conventional-commit` skill when installed: one line, plain words.
4. Run the `check-commit-info` skill on the staged files and that message. Exit 0: go on. Exit 1: do not commit; fix what it names, stage again and rerun. Exit 2: ask the user the question it reports and wait.
5. Run any other commit gate the project's `CLAUDE.md` or `AGENTS.md` names, such as tests or a leak scan. A failure stops the commit.
6. Read `git diff --cached` for what a scan cannot find: phone numbers, private hostnames, and names of a school, an employer or a private project. Confirm the files and message are what the user asked to commit.
7. Commit in its own call, with the message written literally: `git commit -m "feat: add search"`. No `-a`, no paths, no variables, no `$(...)`.
8. If the commit check hook stops it once for review, do the review it asks for, then run the same command again.
9. Reply with one line: `committed <short hash> <message>`. For more than one commit, repeat from step 2 for each.

## Example
```sh
git add -- src/search.py tests/test_search.py
sh <check-commit-info-dir>/scripts/check.sh "feat: add search"
git commit -m "feat: add search"
git log -1 --format='%h %s'
```

## Limits
Without the hook, nothing stops a commit made outside these steps. Turn it on with `/check-commit-info hook on`.
