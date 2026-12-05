# Move the mouse

A user glides the Hyprland cursor once along a curve to a target point without clicking, stopping if someone else moves the mouse.

## Sub-features

- `glide` moves the cursor in steps along a curve with distance-scaled duration (up to 0.6 s by default), detecting both Lua and legacy `hyprctl` dispatch syntax.
- `guards` refuses off-screen targets or bad flags (exit 2), missing `hyprctl` or no cursor movement (exit 1), stops on user grab (exit 3), and supports `--dry-run`.

## How to get to it (user POV)

- Type `/move-mouse` or ask to move the cursor to a point on Hyprland.

## Driving it with a fake hyprctl

Preconditions:

- `python3` is installed. Do not move the real cursor during automated verification.

- **Suite.** Run `sh skills/move-mouse/tests/run.sh`. It runs `scripts/move.py` against a fake `hyprctl` in a temporary directory, checking multi-step arrival, no clicks, both dispatch syntaxes, grab abort (exit 3), off-screen and bad-argument refusal (exit 2), `--dry-run`, distance-scaled duration, and missing `hyprctl` (exit 1).
- **Proof.** Keep the test output (`passed 11, failed 0`) and exit code 0.

## Gotchas

- The test uses a fake `hyprctl` on a single 1920x1200 scale-1 monitor; real multi-monitor, scaled, or rotated Hyprland layouts are not proven by the fake.
- On a real Hyprland session, screenshot coordinates need the monitor's `x` and `y` origin added (after dividing by scale) to match global `hyprctl` coordinates.
