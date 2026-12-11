# Phases

Artifact names in this table are logical; `scripts/layout.py` maps each to its folder (`check/`, `template/`, `report/`). The root of the run folder holds only `<name>.md` and `<name>.pdf`.

| # | Phase | Command | Artifact | Stop and ask when |
|---|---|---|---|---|
| 0 | setup | `sh scripts/setup.sh`, `python3 scripts/run.py init <out> --input <file> --profile quick` | `run.json` | a tool is missing |
| 1 | fonts | `python3 scripts/pdfinfo.py <file> --out <out>`, then `fonts.py suggest <file>` and, after the user answers the menu, `fonts.py apply <out> substitute\|installed\|continue` | `inventory-original.txt`, `fonts.json` when a font is missing | the text uses a font that is not installed: ask, never guess |
| 2 | recon | `python3 scripts/recon.py <file> <out>` | `recon.json` | exit 2 (no text layer), exit 1 (encrypted), or it lists curves, pictures, links or form fields |
| 3 | extract | `python3 scripts/reverse.py <file> [<out>]` | `template/layout.json`, `template/adjust.json`, `<name>.md`, `template/original.pdf` | exit 2 or 3, or the folder already holds a run |
| 4 | rebuild | `sh <out>/build.sh` | `template/doc.typ`, `<name>.pdf` (root) | Typst fails, or `<name>.md` has a page with another number of lines than runs |
| 5 and 6 | verify-structure and verify-look | `python3 scripts/verify.py <file> <out>` (once; `--no-render` only when there is no renderer, and the last run is the one that counts) | `check/gates.json`, `check/verify-N/` | structure or fidelity fails, or page counts differ |
| 7 | fix | edit `<name>.md` or the scripts, repeat 4 to 6 | `findings.json` | after 3 rounds |
| 8 | report | `run.py gates <out>`, then `run.py report <out>`, then `report_html.py <out>` | `report/REPORT.md`, `report/report.html` | `report` lists what stops it from closing |

`run.py` and `pagescore.py` are the same files as in `docx-roundtrip`; `scripts/check.sh` fails when they differ. Only `phases.json` and `gates-required.json` differ in how they are used.

Phase ids for `run.py phase`: `setup`, `fonts`, `recon`, `extract`, `rebuild`, `verify-structure`, `verify-look`, `fix`, `report`. Mark `fix` as `skipped` with a note when nothing needed fixing.

## When a gate fails
`report` will not close a run with a failed gate. Fix it and rerun `verify.py`. If it cannot be fixed (for example the PDF has a link that is not kept), tell the user what is lost and let them decide. If they accept, add a finding whose area is the gate name (`run.py finding <out> add <phase> med structure "<what is lost>"`) and resolve it as `accepted` with their reason; then `report` closes. If nobody can decide, end the run with `run.py stop <out> "<reason>"`; an incomplete run is a valid end state and is reported as such.

## Closing a run
In this order: `verify.py` writes `gates.json`; `run.py gates <out>` reads it into the run and prints each gate; mark each finished phase with `run.py phase <out> <phase> done` (refused until its artifact exists); then `run.py report <out>` checks everything, writes `REPORT.md`, marks the report phase done and completes the run. It is the only command that completes a run. `run.py validate <out>` can be run at any time.

## Gates
- **fonts.** Which fonts are installed exactly and which have a stand-in (`fc-match`). Substituted is not a failure, but it is always reported.
- **structure.** The text layer exists, nothing is encrypted, and there are no curves or pictures unless accepted.
- **fidelity.** Per run: text, family, size (0.3 pt), bold, italic, baseline (3 pt), left edge (3 pt), width (1.5 pt, which shows letter spacing), plus line shapes (count and position), page count and page size. The baseline comes from the glyph positions in a cairo SVG, because the line heights stored in a PDF differ between producers. These tolerances are wide on purpose; the identity gate is the tight one.
- **identity.** `identity.py` prints a percentage for each category and overall (never 100.00 while a count is above 0), and counts every difference by category (pages, text, fonts, sizes, colours, positions, widths, shapes, unsupported) at 0.01 to 0.02 pt and passes only when all are 0. Edges come from word boxes with six decimals, and shapes are drawn through a probe of the extractor's stretch on a page with a fractional size. It found two defects the fidelity gate let through: leading spaces measured by a 0.25 em guess (a Courier line sat 12.6 pt too far left) and shapes stretched twice on A4.
- **look.** `pagescore.py` renders and scores each page; the page counts must agree. `pixels.py` adds the percentage of inked pixels that are the same (see SKILL.md); it is informational and never makes the gate fail.

## How the rebuild lands on the original
`reverse.py` builds `doc.typ` once, extracts the rebuilt PDF with the same code, and for each run corrects the position by the left-edge and baseline difference and the letter spacing by the width difference (limited to 0.6 pt per letter), up to six rounds, until nothing moves by more than 0.004 pt. The visible left edge and width of a run come from its word boxes, so no space width is guessed (only a run with no word of its own falls back to 0.25 em). Shapes are not calibrated per shape: `shape_map` compiles a probe of two squares for the page size and fits how the extractor stretches that size, and shapes are written through the inverse. `adjust.json` keeps the corrections, the probe's maps and the order of the runs in `doc.md`; `typ_build.py` (in the shared engine) turns an edited `doc.md` back into `doc.typ` from them.

## Profiles and subagents
Quick uses no subagent. Standard (2) sends one fresh subagent the worst pages as an image and returns `{"pages": [{"page": N, "differences": [...]}]}`; it never suggests fixes. Deep (6) adds a subagent per worst page, up to 4. All are `sonnet` at low effort. `run.py agents <out> N` records the use and `validate` fails above the budget.

## Findings
Add with `run.py finding <out> add <phase> high|med|low <area> <evidence>`, resolve as `fixed` or `accepted` with a reason. A run is complete only when no high or medium finding is open.
