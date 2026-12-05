# Google Workspace CLI (gws)

A user lists, searches, downloads, or exports Google Drive files with `gws`, read only by default and never exporting credentials.

## Sub-features

- `gws-commands` documents Drive list, search, download, and export commands accepted by the installed `gws`.
- `gws-guards` enforces `--readonly` login, refuses `--output` paths outside the current directory, and never runs `gws auth export`.

## How to get to it (user POV)

- Type `/gws-cli` or ask to list, search, or download Google Drive files with `gws`.

## Driving it without touching an account

Preconditions:

- `gws` is installed and the network is reachable so `gws --dry-run` can load the Drive API description.
- Every command runs in an empty temporary `HOME` with `GOOGLE_WORKSPACE_CLI_TOKEN` and `GOOGLE_WORKSPACE_CLI_CREDENTIALS_FILE` unset.

- **Dry-run suite.** Run `sh skills/gws-cli/tests/run.sh`. It extracts every `gws drive` command from `SKILL.md` and runs it with `--dry-run`, verifies `--output ../x` is refused (`outside the current directory`), and checks that `gws auth login --help` lists `--readonly`.
- **Proof.** Keep the test output and exit code 0, and confirm there is no `skip:` line.

## Gotchas

- Without network access, `tests/run.sh` prints `skip: gws cannot load the Drive API description (no network)` and exits 0; treat that as skipped, not passed.
- Dry runs prove `gws` accepts the documented syntax and flags, not a live Google Drive listing or download.
