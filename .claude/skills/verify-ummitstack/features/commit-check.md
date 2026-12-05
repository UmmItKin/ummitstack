# Commit check

A user's commits are checked for personal details. With the hook on, an agent's `git commit` is stopped on a finding, and stopped once for review when clean.

## Sub-features

- `check` scans staged files and the message (`check-commit-info/scripts/check.sh`), including `gitleaks git --staged --redact` when `gitleaks` is installed.
- `hook` gates the agent's Bash commits (`scripts/hook.py`).
- `hook-toggle` turns it on or off (`scripts/hook-toggle.py`).
- `checked-commit` is the order of steps (`skills/checked-commit/SKILL.md`).

## How to get to it (user POV)

- Say "commit", or type `/check-commit-info hook on|off|status`.

## Driving it in a temporary repository

Preconditions:

- Put the drive in a script file. With the hook on, a command that holds a test commit is itself checked.
- Never toggle the real settings: pass `--settings <file>`.

- **First commit.** Feed `hook.py` the JSON `{"tool_input": {"command": "git commit -m \"add a\""}, "cwd": "<repo>"}` with a file staged. The decision is `deny`.
- **Retry.** The same input prints nothing.
- **Joined.** `git add a && git commit -m x` is `deny`. `git status` prints nothing.
- **Finding block.** With a staged personal email or secret (or a broken `gitleaks` shim on `PATH`), `check.sh` exits 1 with `stop <kind> <file:line>` (or `stop gitleaks failed-to-run`) without printing the secret, and `hook.py` stays `deny` on retry.
- **Toggle.** `on`, `status`, `off` with `--settings` print `commit check hook: on`, `commit check hook: on`, `commit check hook: off`.
- **Proof.** Keep the decisions and the settings file after `off`.

## Gotchas

- The live hook is the installed copy, not the repo copy. A fix reaches it only after a reinstall.
- A real firing in Claude Code needs `claude -p --settings <file>`; the JSON drive does not prove that.
- When `gitleaks` is not installed, `check.sh` falls back to its built-in patterns without failing; when installed, a repo's `.gitleaks.toml` and `gitleaks:allow` comments apply, and a `gitleaks` crash blocks the commit.
