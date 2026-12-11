---
name: docx-roundtrip-help
description: Print a short message on how to use the docx-roundtrip skill, and nothing else. Use when the user asks how to use docx-roundtrip, what it makes, or types /docx-roundtrip-help.
---

# docx-roundtrip help

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

Reply with the message below and stop. Do not run a command, read a file or start a run, whatever the arguments say. If the user then asks to run it, point them to `/docx-roundtrip <file.docx>`.

## Message

**docx-roundtrip** turns a DOCX into editable text and rebuilds a DOCX that matches it.

**Start:** `/docx-roundtrip <file.docx>`. Add `--profile standard` or `deep` for a visual check by a subagent. It asks before it starts, and it never changes your original.

**What you get**, in `~/.docx-roundtrip/runs/<name>` (a `-2` folder when that name is taken):
- `<name>.md` in the root: the text to edit. Keep the `<!-- ... -->` markers and the `{=openxml}` bits; they carry page breaks, tabs, bookmarks and caption numbers.
- `<name>.docx` in the root: the rebuilt file.
- `build.sh` in the root, the third and last file there: three lines. Run it to rebuild `<name>.docx` after editing `<name>.md`.
- `template/`: the template (`reference.docx` with the original's styles, page setup, headers and footers) and the pictures. `data/` holds what Pandoc cannot carry. `check/` holds the evidence. Leave all three alone.
- `report/report.html` and `report/REPORT.md`: the result. The HTML page has the gates, the numbers, the original and rebuilt pages side by side, the font choices and a list of every file.

**Fonts:** if the text uses a font that is not installed, you get a menu. Use the closest installed stand-in (it names one), install or copy the real font, or carry on with the default. A run cannot close until you choose.

**How "the same" is decided:** `identity.py` counts every difference (text, formatting, tables, pictures, fields, bookmarks, links, properties) and gives each category and the whole a percentage, such as "99.87% the same". A percentage reads 100.00% only when its count is 0. The rebuild is identical only when every count is 0, every rendered page matches, and no font is missing. With stand-in fonts it says "identical under stand-in fonts". `pixels.py` adds a look percentage: of the pixels that carry ink in either version, how many are the same.

**Not kept:** VML-only text boxes, shapes inside a text box, comments, and content controls other than the contents page. It stops and asks.

**Shared engine:** `build.lua` and `postprocess.py` live once in `~/.docx-roundtrip/engine`. Set `DOCX_ROUNDTRIP_HOME` to use another folder.

More: `skills/docx-roundtrip/SKILL.md` and `references/phases.md`.
