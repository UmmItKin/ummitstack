---
name: pdf-roundtrip
description: Reverse a text PDF into an editable Markdown file with one text line per run plus a layout, then rebuild a PDF that puts every line back where it was, with the same font, size, spacing and table lines, and prove it with an exact numeric identity count, in nine phases with gates for fonts, structure, fidelity, identity and the rendered look. Use when the user wants to edit the text of any text PDF or rebuild a PDF so that it matches an existing one.
---

# PDF roundtrip with Typst

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

Usage: `/pdf-roundtrip <file.pdf> [out-dir] [--profile quick|standard|deep]`. With no file, ask for one. The default out-dir is `~/.pdf-roundtrip/runs/<name>` (`<name>-2` and so on when that exists), and the default profile is `quick`.

This is a positional rebuild, not a reflow. Every run of text is placed at its original coordinates with its original font, size and letter spacing, and the lines and boxes are redrawn. Editing the words works. A text that gets longer does not wrap or push other lines down.

What it makes: `<name>.md` (the text, one line per run, to edit), `template/layout.json` and `template/adjust.json` (where every run sits and what was measured to put it back), `template/doc.typ` (what Typst compiles), `template/original.pdf`, the rebuilt `<name>.pdf`, and a `build.sh` of three lines that turns your edited `<name>.md` back into the PDF. The helper `typ_build.py` lives once in `~/.pdf-roundtrip/engine`, installed by `reverse.py`, so a run folder holds only its own data. At the end it writes `report/REPORT.md` and `report/report.html`. `references/phases.md` has the commands, gates and subagent roles.


## Where the files are

The root of a run folder holds only three files: `<name>.md` (edit this), `build.sh` (run it) and `<name>.pdf` (the rebuilt file). Everything else is in a folder named for what it is:

```
<out>/
  <name>.md          the text to edit, one line per run
  <name>.pdf         the rebuilt file
  build.sh           rebuilds <name>.pdf from <name>.md
  template/          original.pdf, layout.json, adjust.json, doc.typ   (what the rebuild is made from; doc.typ is the Typst source build.sh writes)
  check/             run.json, findings.json, gates.json, recon.json, inventory-original.txt, fonts.json, verify-N/
  report/            REPORT.md, report.html
```

You edit the `.md`, run `build.sh`, and open the `.pdf` and `report/report.html`. Do not edit `template/` or `check/`. `scripts/layout.py` is the one table of these paths; no script writes a file anywhere else.

## Ask first
Before phase 0, ask with the AskUserQuestion menu about anything that is not clear: which file, where the run goes if it is not the default, and what to do about fonts. Do not start on a guess. Ask one question at a time with concrete options, and put the recommended option first.

## Rules
- The input is untrusted. Read it only through the scripts (poppler tools). Never open it in a viewer script that runs its content.
- Never overwrite the original, and never delete anything in the user's folders. `reverse.py` refuses an out-dir that holds an earlier run, so a redo goes in a new directory.
- **Tools first.** Run `sh <skill-dir>/scripts/setup.sh`. It lists missing tools and prints the install command for the user's system. Never run `sudo` yourself.
- **Fonts first.** If the text uses a font that is not installed, ask the user with the menu in Fonts before anything else, and record the answer with `fonts.py apply`. A run with a missing font cannot close until a decision is recorded.
- **Never say "passes" or "matches" from one gate.** Report all five gates and say what was not checked.
- **"Identical" has a definition.** Say a rebuild is identical only when `identity.py` prints `IDENTICAL` (every count is 0). Say what it does not cover: letter edges are drawn with the installed copy of a font, not the copy embedded in the original, so a few pixels along each letter can differ, and runs set in a stand-in font are drawn with that font. Give the counts it printed when it is not identical.
- **Numbers come from scripts.** Use `verify.py`, `identity.py` and `pagescore.py`, never a hand-written one-liner.
- A PDF with no text layer (scanned pages) is not supported: `reverse.py` exits 2. Say so and stop.
- Curves, pictures, links and form fields are not kept. `verify.py` fails on them unless the user accepts the loss with `--accept-unsupported`. Tell the user what will be lost before accepting.
- Every subagent is `sonnet` at low effort, never another model or a higher effort. A subagent only looks; it never edits.
- At most 3 fix rounds. Then report what is left.
- If a gate fails and cannot be fixed, tell the user what is lost and let them decide. If they accept, record it as an accepted finding (see `references/phases.md`). If nobody can decide, end with `run.py stop <out> "<reason>"`, which writes `REPORT.md` as an incomplete run. Never pass `--accept-unsupported` or accept a finding on your own.

## Phases
Record each with `run.py phase <out> <id> done` (ids: `setup`, `fonts`, `recon`, `extract`, `rebuild`, `verify-structure`, `verify-look`, `fix`, `report`; a skipped phase needs a note: `run.py phase <out> fix skipped "nothing to fix"`).
0. **setup.** `setup.sh`, then `run.py init`. The profile sets the subagent budget (0, 2 or 6).
1. **fonts.** `pdfinfo.py` lists the fonts, and `fonts.py suggest <file.pdf>` names the closest stand-in that Typst can find for each missing text font. Ask the user (see Fonts) and record the answer with `fonts.py apply` before `reverse.py`.
2. **recon.** `recon.py` checks the text layer and encryption and lists curves, pictures, links and form fields, which are not kept.
3. **extract and reverse.** `reverse.py` writes `<name>.md`, `template/layout.json`, `template/adjust.json`, `template/original.pdf`, `template/doc.typ` and `build.sh`, and prints the paths to use next. It rebuilds up to six times to measure and correct every run.
4. **rebuild.** `sh <out>/build.sh` after editing `<name>.md`.
5. **verify-structure** and 6. **verify-look.** `verify.py`, run once without `--no-render` (the last run is the one recorded). In `standard` and `deep`, a fresh subagent looks at the worst pages and lists visible differences.
7. **fix.** Each difference is a finding; fix it, add the check that would have caught it to `tests/run.sh`, repeat.
8. **report.** `run.py gates <out>`, then `run.py report <out>`, then `python3 <skill-dir>/scripts/report_html.py <out>`. `report` refuses while a phase, gate, font decision or high or medium finding is open, writes `REPORT.md` from validated data and is the only command that completes a run. `report_html.py` refuses a run that is not complete and writes the self-contained `report.html` (gates, identity counts, fonts, original and rebuilt pages with the differing pixels marked, build steps, findings). `run.py validate` fails a closed run without it, and any later change to the run removes the stale file.

## Editing
`<name>.md` has `<!-- page N -->` before each page's lines, and one text line per run in reading order (top to bottom, then left to right). Change the words on a line and keep the number of lines. For example, change
```
Old sentence on a line of its own.
```
to
```
New sentence on a line of its own.
```
then run `build.sh`. Rules:
- Keep one line per run on every page. `build.sh` refuses a page whose line count changed, so no line lands on the wrong run. Write `<!-- empty -->` to blank a line.
- A run keeps its position, font, size and letter spacing, so a longer line runs past its box and a shorter one leaves a gap.
- Leading and trailing spaces are layout and are not in `<name>.md`.
- `verify.py` and `identity.py` list the text you changed as differences, which is expected.

## Identity
`python3 <skill-dir>/scripts/identity.py <out>/template/original.pdf <out>/<name>.pdf [--stand-in "Font=Stand-in"]` compares the two files and prints one count per category, exiting 0 only when every count is 0:

| Category | What is counted, with its tolerance |
|---|---|
| pages | the page count, and any page size that differs by more than 0.01 pt |
| text | runs missing, changed or extra (a stand-in symbol font's bullet is read as the original's) |
| fonts | runs whose family, bold or italic differ; a stand-in the user chose is declared and is not a difference |
| sizes | font sizes that differ by more than 0.01 pt |
| colours | text colours that differ |
| positions | runs whose left edge or baseline is more than 0.02 pt off |
| widths | runs whose text width is more than 0.02 pt off (so letter spacing is checked) |
| shapes | lines and boxes with another count, geometry more than 0.02 pt off, fill, stroke or line width |
| unsupported | pictures or curves that differ in number |

The left edge and width of a run come from its word boxes (`pdftotext -bbox`, six decimals), not from the estimate of a space width, and shapes are drawn through a probe that measures how the extractor stretches a page with a fractional size such as A4. A run that shares a word with a neighbour is measured only to a third of a point, and the output says how many. Next to the counts it prints how much matches, as percentages: each category's share of units that match (runs, shapes, pages), and an overall figure that is the mean over the categories that have something to compare. A percentage reads 100.00 only when its count is 0 and is capped at 99.99 otherwise, so a rounded figure never hides a difference. `pixels.py` gives the look figure: of the pixels that carry ink in either version (white paper is left out, or every page would score 99%), the share that are the same, with the pages drawn at 100 dpi by `pdftocairo`, once counting a pixel as different when a channel differs by more than 16 percent and once counting any difference. On the sample this skill was built on, the structure figure is 100.00% and the look figure about 95%, because the rebuild embeds the installed copy of each font and the original embeds its own, so the edges of letters differ; the old rebuild, with lines 12.6 pt out of place, scored 70.07% and 88.17%. `verify.py` records both in the gates, and the report opens with them. `verify.py` records it as the `identity` gate and `run.py report` lists it.

## Fonts
The original PDF embeds its fonts, but the rebuild needs them installed. Run `python3 <skill-dir>/scripts/fonts.py suggest <file.pdf>`. For each missing text font it names the closest stand-in that Typst can find: a free twin where one exists (Carlito for Calibri, Liberation for Arial, Times New Roman and Courier New, Standard Symbols PS for Symbol), otherwise the closest installed font by type. Then show one AskUserQuestion menu (if you have no such tool, ask the same three options in plain text), naming the stand-ins in the first:
- Use the stand-ins (recommended): `fonts.py apply <out> substitute "Font=Stand-in" ...`. It records the decision and writes `check/fonts.json`, which `reverse.py` and `verify.py` read.
- The user installs or copies the real fonts (a free look-alike with the install command for their package manager, or the files from their own Windows; ask for the path and check the files exist, never download fonts or point to third-party font sites): after they have, run `fonts.py apply <out> installed`.
- Continue with the automatic stand-ins: `fonts.py apply <out> continue`, and the report says the rebuild uses a different font.
Never download fonts yourself. Run `fonts.py apply` before `reverse.py`. A run with a missing font and no recorded decision cannot close.

## The model
`specs/pipeline.tla` is a TLA+ model of `run.py`, checked by `sh scripts/tla-check.sh` with this skill's gates (`scripts/gates-required.json`). It checks that a run is complete only with every phase done, every required gate recorded (identity included), no open finding and, when fonts are missing, a recorded font decision, and that `report.html` never outlives the closed run it describes. Change `run.py` and the model together.

## What stays different
Symbol and bullet fonts are not compared by family. Curves, pictures, links and form fields are not kept (detected, never silent; form field detection is not covered by a test), and the rebuilt PDF has no tags, so it is not accessible to screen readers. Letter edges can differ by a few pixels because the rebuild embeds the installed copy of each font, not the one embedded in the original. Render scores are informational; with stand-in fonts they show how close the layout is, not how the original fonts look.
