---
name: docx-reverse-pandoc-help
description: Print a short message on how to use the docx-reverse-pandoc skill, and nothing else. Use when the user asks how to use docx-reverse-pandoc, what it makes, or types /docx-reverse-pandoc-help.
---

# docx-reverse-pandoc help

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

Reply with the message below and stop. Do not run a command, read a file or start a run, whatever the arguments say. If the user then asks to run it, point them to `/docx-reverse-pandoc <file.docx>`.

## Message

**docx-reverse-pandoc** turns a DOCX into editable text and rebuilds a DOCX that matches it.

**Start:** `/docx-reverse-pandoc <file.docx>`. Add `--profile standard` or `deep` for a visual check by a subagent. It asks before it starts, and it never changes your original.

**What you get**, in `~/.docx-reverse/runs/<name>` (a `-2` folder when that name is taken):
- `doc.md`: the text to edit. Keep the `<!-- ... -->` markers and the `{=openxml}` bits; they carry page breaks, tabs, bookmarks and caption numbers.
- `reference.docx`: the template, with the original's styles, page setup, headers and footers.
- `build.sh`: three lines. Run `sh build.sh` in the folder to rebuild `rebuilt.docx` after editing `doc.md`.
- `REPORT.md` and `report.html`: the result. The HTML page has the gates, the numbers, the original and rebuilt pages side by side, and the font choices.

**Fonts:** if the text uses a font that is not installed, you get a menu. Use the closest installed stand-in (it names one), install or copy the real font, or carry on with the default. A run cannot close until you choose.

**How "the same" is decided:** `identity.py` counts every difference (text, formatting, tables, pictures, fields, bookmarks, links, properties). The rebuild is identical only when every count is 0, every rendered page matches, and no font is missing. With stand-in fonts it says "identical under stand-in fonts".

**Not kept:** VML-only text boxes, shapes inside a text box, comments, and content controls other than the contents page. It stops and asks.

**Shared engine:** `build.lua` and `postprocess.py` live once in `~/.docx-reverse/engine`. Set `DOCX_REVERSE_HOME` to use another folder.

More: `skills/docx-reverse-pandoc/SKILL.md` and `references/phases.md`.
