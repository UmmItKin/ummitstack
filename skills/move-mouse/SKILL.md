---
name: move-mouse
description: Glide the mouse cursor once, smoothly, to a point on a Hyprland desktop, without clicking. Use when the user asks to move the mouse or cursor, such as move my mouse to the middle of the screen, or types /move-mouse.
---

# Move the mouse

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

## Rules
- No clicking and no typing.
- If it stops because the user is using the mouse, do not try again on your own.

## Steps
1. Hyprland only. `command -v hyprctl`; otherwise say it is not supported and stop.
2. Find the target. For a named place such as the middle of the screen, read `hyprctl monitors -j` and compute it. `hyprctl cursorpos` is where the cursor is now. Coordinates are Hyprland's global layout, not screenshot pixels: a monitor's origin can be above 0, so for a point seen in a screenshot add that monitor's `x` and `y` (and divide by its `scale` first).
3. Run it:
   ```sh
   python3 <skill-dir>/scripts/move.py 960 600
   ```
   Without `--seconds` the duration follows the distance, as a hand does: about 0.2 s nearby and up to 0.6 s across the screen. `--seconds` sets it, 0.1 to 3. `--dry-run` shows the move without moving.
4. Report the line it prints.

## Errors
- Exit 1: no hyprctl, or the cursor did not move.
- Exit 2: wrong arguments, or the point is on no screen.
- Exit 3: the cursor was moved by someone else during the glide.

## Limits
Tried by hand on one monitor at scale 1. Scaled, rotated and multi-monitor layouts are handled from `hyprctl monitors` but untested on real screens. The cursor is warped, so some applications may not treat it as mouse motion. Other compositors and X11 are not supported.
