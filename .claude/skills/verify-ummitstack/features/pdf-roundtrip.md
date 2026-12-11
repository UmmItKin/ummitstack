# Reverse a PDF

A user turns a text PDF into an editable `<name>.md` (one line per run) and a layout that places every run of text where it was, rebuilds a PDF with a three-line `build.sh`, and the skill checks the result in five gates and writes `report/report.html`.

## Sub-features

- `pdf-recon` reads the text layer, fonts, links, form fields and unsupported shapes.
- `pdf-roundtrip` writes `<name>.md` in the root, `template/layout.json`, `template/adjust.json`, `template/doc.typ` and `build.sh`, and corrects every run against a trial rebuild.
- `pdf-verify` runs the fonts, structure, fidelity, identity and look gates and writes `check/gates.json`.
- `pdf-fonts` suggests a stand-in for each missing text font and records the user's choice.
- `pdf-report` writes `report/report.html` for a closed run.
- `pdf-refuse` stops on a scanned PDF (exit 2) and on a text font that is not installed (exit 3).

## How to get to it (user POV)

- Type `/pdf-roundtrip <file.pdf> [out-dir]` in an agent that has the skill installed.
- Or run its scripts from the skill folder.

## Driving it with the installed scripts

Preconditions:

- `sh skills/pdf-roundtrip/scripts/setup.sh` prints `all tools found` (typst, poppler tools, ImageMagick).
- Work in a scratch folder: `W=$(mktemp -d)`.

- **Make a fixture.** Run `python3 skills/pdf-roundtrip/tests/make_fixture.py $W/in.pdf`. A two-page generated PDF appears.
- **Recon.** Run `python3 skills/pdf-roundtrip/scripts/recon.py $W/in.pdf $W/out`. It prints `2 pages, 7 line shapes; not kept: nothing` and `font <name>: installed`, and exits 0.
- **Reverse and build.** Run `python3 skills/pdf-roundtrip/scripts/run.py init $W/out --input in.pdf`, then `python3 skills/pdf-roundtrip/scripts/reverse.py $W/in.pdf $W/out`, then `sh $W/out/build.sh`. `$W/out/in.pdf` exists, and the root of `$W/out` holds only `in.md` and `in.pdf`.
- **Verify.** Run `python3 skills/pdf-roundtrip/scripts/verify.py $W/in.pdf $W/out`. Five lines print: fonts ok, structure pass, fidelity pass with `0 differences`, identity pass with `verdict    IDENTICAL`, look pass with equal page counts. Exit code 0.
- **Refusals.** Run `python3 skills/pdf-roundtrip/tests/make_fixture.py $W/scan.pdf --scan` then `reverse.py $W/scan.pdf $W/scan-out`. It exits 2 and says the pages are pictures.
- **Proof.** Keep the transcript, `$W/out/check/gates.json` and `$W/out/check/verify-1/`. The five gate results in `gates.json` are the second view. After `sh $W/out/build.sh`, edit one line of `$W/out/in.md`, run `build.sh` again, and `pdftotext $W/out/in.pdf -` shows the new text; deleting a line makes `build.sh` stop with a line-count message.

## Gotchas

- The fixture uses the system serif font, so run counts can differ a little between machines. Check that all five gates pass, not the exact numbers.
- Look scores are informational. A font that is replaced by a stand-in makes the fonts gate say `missing` (until the user's decision is recorded with `fonts.py apply`) and the look gate say so too.
- `verify.py` fails on links, form fields, curves and pictures in the original unless `--accept-unsupported` is given. Never pass it on your own.
- `run.py report` closes a run only when every phase, gate and finding allows it; a failed gate needs an accepted finding or `run.py stop`.
