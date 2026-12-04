# Organize Proton mail

A user sorts mail with a preview first. Only subjects and metadata are read.

## Sub-features

- `list` and `preview` read metadata and change nothing.
- `apply` changes exactly the previewed items. It is not driven here.
- `read-guard` refuses opening a message (`use-proton-cli/scripts/mail-read.sh`).

## How to get to it (user POV)

- Type `/manage-proton-mail`.

## Driving it on a signed-in account

Preconditions:

- `proton` is installed and signed in; otherwise report the feature unreachable and run the skill's tests.
- Never open a message. Never run `apply` without the user's yes. Print counts, not senders or subjects.

- **Refusals.** `mail-read.sh messages get x` and `organize.py preview messages delete -- x` exit 64.
- **List.** `organize.py list messages --limit 2` ends with `2 shown of N`.
- **Preview.** With `XDG_STATE_HOME` set to a scratch folder, `organize.py preview messages star --folder inbox --limit 2` says `2 messages: star` and that nothing was changed.
- **Proof.** Keep the exit codes and count lines only, then delete the scratch output.

## Gotchas

- The preview output holds real senders and subjects. Do not keep it as evidence.
