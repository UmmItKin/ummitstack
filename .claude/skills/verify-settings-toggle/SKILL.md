---
name: verify-settings-toggle
description: Check that every script in this repo that writes the user's Claude Code settings (toggle.py, hook-toggle.py, and no-coauthor.py) never loses or damages ~/.claude/settings.json, by running the real scripts on every settings file in a stated space. Use when changing skills/auto-find-best-skill/scripts/toggle.py, skills/check-commit-info/scripts/hook-toggle.py, or skills/conventional-commit/scripts/no-coauthor.py, when a new script writes settings.json, or before trusting a claim that a settings writer is safe.
metadata:
  internal: true
---

# Verify the settings writers

## What is promised, and the harm if it breaks
Three scripts edit the user's real `~/.claude/settings.json`, which holds their model choice, environment variables, hooks, attribution and plugins: `skills/auto-find-best-skill/scripts/toggle.py`, `skills/check-commit-info/scripts/hook-toggle.py`, and `skills/conventional-commit/scripts/no-coauthor.py`. Each promises to change only its own entry, preserve symlinks and restrictive permissions, and leave a file it cannot read alone. If that breaks, a user silently loses a hook or setting they wrote, breaks their dotfiles symlink, exposes a `0600` settings file as world-readable, or ends up with a broken settings file.

The checked promises, in plain words:
1. `on` (or `no-coauthor.py`) changes nothing of yours except adding or setting its own entry.
2. `off` removes only its own entry, and changes nothing when its own entry is absent.
3. `on` then `off` gives back your original file.
4. Running `on` (or `no-coauthor.py`) twice gives the same file as running it once.
5. `status` says on exactly when its own entry is there.
6. Writing through a symlink keeps the symlink intact and updates its target, and a `0600` file stays `0600`.
7. A file with invalid JSON or a malformed shape in the touched section is not changed, and you get a clear message, not a Python traceback.

Its own entry means the group exactly as `on` writes it (or `"commit": ""` and `"pr": ""` inside `attribution` for `no-coauthor.py`). A hook of yours that only mentions the name, or shares a group with it, is yours.

## Tool and why
The real Python scripts are run in-process on every settings file in a bounded space. There is no hand model, so nothing can drift from the code. A model checker such as TLA+ would not help: this is about whether data, symlinks and permissions come out intact, not about the order of events. Python has no verifier that runs on the code here, so the check enumerates the inputs. It needs only `python3`.

## Scope
1,354 checks across the three writers:
- For each hook toggle (`toggle.py` on `SessionStart` and `hook-toggle.py` on `PreToolUse`), 663 checks: two bases (empty, and one with `model` and `env`), a `hooks` object that is missing, empty or has the other hook event, and every sequence of up to three groups chosen from five kinds (a plain other hook, an empty group, its own entry, a group shared with its own hook, and a hook that mentions its marker), plus 11 malformed files tried with `on`, `off` and `status`, plus a symlink case and a `0600` permission case.
- For `no-coauthor.py`, 28 checks: three bases crossed with six `attribution` shapes, eight malformed files (including non-dict `attribution` values), plus a symlink case and a `0600` permission case.

A pass covers that space, not every possible settings file, and not a disk that fails while writing. When a known finding is fixed, a violation that it was hiding can appear, so rerun and read the new lines.

## Run it
```sh
python3 .claude/skills/verify-settings-toggle/scripts/check.py            # about two seconds
python3 .claude/skills/verify-settings-toggle/scripts/prove-catches.py    # can the check fail?
sh .claude/skills/verify-settings-toggle/scripts/sync.sh                  # has the code moved?
```
`check.py` exits 0 when every violation is a known finding, and 1 on a new violation or on a known finding that no longer occurs. Pass `--toggle`, `--hook-toggle` or `--no-coauthor` to test an alternate copy of one script.

## Is a change in scope
Read `coverage.md`. If `sync.sh` says the code moved, or your change touches any of the three scripts in `coverage.md`, or adds another writer of `settings.json`, run the three commands above.

## Read a result
- **A NEW line** is a real bug unless the example shows something this scope should not contain. Look at the smallest example, then at the branch it hits.
- **A line with `:plain`** means no unusual shape was needed. That is the most serious kind: ordinary files break.
- **A modeling error** shows up as a violation whose example is a file the tool is allowed to treat differently. Then change the promise in this file and `check.py` together, and say why.
- **FIXED** means a known finding no longer occurs. Remove its line from `known-findings.txt`.
- **MISSED** in `prove-catches.py` means the check is blind to a break it used to catch. Treat that as a failure of the verification, not of the code. **STALE** means a covered script changed where a break was applied; update `mutants.json`.

## Known findings
`known-findings.txt` lists the 20 previously accepted violation kinds on `toggle.py` (F1, F2, F3). Do not change product code to fix findings unless the user asks, and do not add newly discovered bugs to `known-findings.txt` without the user's decision.

## When a change is intended
Change the code, run `check.py`, and decide each difference: a regression to fix, or a promise to change on purpose. Update `known-findings.txt` and `mutants.json` to match, run `prove-catches.py`, and only then set `Sync commit` in `coverage.md` to the new commit.
