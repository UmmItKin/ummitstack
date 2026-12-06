# Coverage

The verification runs all three scripts in this repository that write `~/.claude/settings.json` directly in-process. There is no separate hand model.

Covers:
- skills/auto-find-best-skill/scripts/toggle.py
- skills/check-commit-info/scripts/hook-toggle.py
- skills/conventional-commit/scripts/no-coauthor.py

What in each file the check reaches:
- `toggle.py` (`SessionStart` hook): `ours()`, `groups()`, `load()`, `save()` (including symlink and `0600` permission preservation), and `main()` (`on`, `off`, `status`). Known findings F1, F2 and F3 are listed in `known-findings.txt`.
- `hook-toggle.py` (`PreToolUse` hook): `ours()`, `load()`, `save()` (including symlink and `0600` permission preservation), and `main()` (`on`, `off`, `status`).
- `no-coauthor.py` (`attribution` setting): JSON loading and object check, `attribution` merge and idempotence (`already set`), and atomic write (including symlink and `0600` permission preservation).

Sync commit: 1dedfa4

The sync commit is the last commit at which someone confirmed that this verification describes the covered files. Run `sh scripts/sync.sh`. If any covered file changed after that commit, or another script starts writing `~/.claude/settings.json`, read the change, update the check if needed, re-run the checks, and move the sync commit forward only when the checks and `mutants.json` still describe the code.

Not covered: disk write failures halfway through `save()`, concurrent writers racing on the same settings file, and the default `~/.claude/settings.json` path (every case passes a temporary file).
