---
name: pdf-roundtrip-help
description: Print a short message on how to use the pdf-roundtrip skill, and nothing else. Use when the user asks how to use pdf-roundtrip, what it makes, or types /pdf-roundtrip-help.
---

# pdf-roundtrip help

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

Reply with the message below and stop. Do not run a command, read a file or start a run, whatever the arguments say. If the user then asks to run it, point them to `/pdf-roundtrip <file.pdf>`.

## Message

**pdf-roundtrip** turns a text PDF into an editable text file and rebuilds a PDF that puts every line back where it was.

**Start:** `/pdf-roundtrip <file.pdf>`. Add `--profile standard` or `deep` for a visual check by a subagent. It asks before it starts, and it never changes your original.

**What you get**, in `~/.pdf-roundtrip/runs/<name>` (a `-2` folder when that name is taken):
- `<name>.md` in the root: the text to edit, one line per run, in reading order, with `<!-- page N -->` before each page. Change the words and keep the number of lines; `<!-- empty -->` blanks a line.
- `<name>.pdf` in the root: the rebuilt file.
- `build.sh` in the root, the third and last file there: three lines. Run it to rebuild `<name>.pdf` after editing `<name>.md`. It refuses a page whose line count changed.
- `template/`: the original PDF, `layout.json` and `adjust.json` (where every run sits and what was measured to put it back). `check/` holds the evidence. Leave both alone.
- `report/report.html` and `report/REPORT.md`: the result. The HTML page has the gates, the numbers, the original and rebuilt pages side by side, the font choices and a list of every file.

**Fonts:** if the text uses a font that is not installed, you get a menu. Use the closest stand-in that Typst can find (it names one), install or copy the real font, or carry on with the automatic stand-in. A run cannot close until you choose.

**How "the same" is decided:** `identity.py` counts every difference (pages, text, fonts, sizes, colours, positions, widths, shapes) and gives each category and the whole a percentage, such as "99.87% the same". A percentage reads 100.00% only when its count is 0. The rebuild is identical only when every count is 0. Positions and line shapes are checked to 0.02 pt. `pixels.py` adds a look percentage: of the pixels that carry ink in either version, how many are the same. It is lower than the structure figure, because the rebuild draws with the installed copy of each font, so the edges of letters differ.

**Not kept:** scanned pages (no text layer), pictures, curves, links and form fields. It stops and asks before it drops any of them.

**Longer text:** a run keeps its position and size, so a longer line does not wrap or push anything down.

**Shared engine:** `typ_build.py` lives once in `~/.pdf-roundtrip/engine`. Set `PDF_ROUNDTRIP_HOME` to use another folder.

More: `skills/pdf-roundtrip/SKILL.md` and `references/phases.md`.
