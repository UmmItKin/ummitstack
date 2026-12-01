---
name: open-ag
description: Open a URL in a visible Chromium, Chrome or Brave window through agent-browser, reusing a saved profile, and ask which browser to use when more than one is installed. Use when the user types /open-ag, asks to open a page in the browser, or asks to use agent-browser for them.
---

# Open agent-browser

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

Usage: `/open-ag <url> [--browser chromium|chrome|brave|testing]`. Quote the URL. Accept a bare host too (`example.com`). If the URL is empty, ask for it instead of opening a blank window.

## Check first

Run this before opening, every time, even if an earlier session said it passed:

```sh
command -v agent-browser
```

If it fails, tell the user in one line that it installs with `npm i -g agent-browser`, and stop.

## Choose the browser
1. Run `sh <skill-dir>/scripts/detect.sh`. Each line is `key`, label, path and profile, separated by tabs.
2. If it exits 1 or prints nothing, no Chromium, Chrome, Brave or agent-browser browser is usable: tell the user to install one of them, or run `agent-browser install` for Chrome for Testing, and stop.
3. If `--browser <key>` was given, use that key. If it is not in the list, say which keys are available and stop.
4. If the list has one line, use it without asking.
5. If it has two or more, ask once with a single-select menu (AskUserQuestion) that lists the labels in the order printed, and no other question. If the user already chose a browser earlier in this session, use that one without asking again, unless they ask to change.

## Open
`sh <skill-dir>/scripts/open.sh <key> "<url>"`. It opens a visible window with that browser's saved profile and prints the page that opened. Reply with that URL on one line. If it exits 2, say which keys `detect.sh` lists now and stop.

Brave has its own profile folder (`~/.agent-browser-profile-brave`), so it never shares a profile with Chromium or Chrome. The others keep using `~/.agent-browser-profile`.
