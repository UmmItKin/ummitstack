# Notes

Marked "tested" were run with Pandoc 3.11 and LibreOffice while writing this skill. The rest comes from the Pandoc manual and was not tested here.

## The reference document

- `--reference-doc=original.docx` takes the styles, page size, margins, headers and footers from the original and ignores its body text. Tested.
- `pandoc input.docx -o reference.docx` does not extract a reference. It writes a new file with Pandoc's own styles and loses the custom ones. Tested. For the default reference, run `pandoc -o reference.docx --print-default-data-file reference.docx`.
- Pandoc copies the media files from the reference document into its output even when the text no longer uses them. Tested. This is why the compare counts images used in the document, not media files in the package.
- If the original lacks styles Pandoc writes, LibreOffice can lay out the result wrongly. Tested: a Word document without the `Compact` style rendered every Pandoc table with its cell text pushed out of the table, while the XML and the compare looked correct. Adding the missing definition fixed it. `add_pandoc_styles.py` copies every style Pandoc defines that the original lacks into `reference.docx`. Existing styles are never changed.
- Pandoc does not write the page background colour. `postprocess.py` copies `w:background` from the reference. Tested.

## Custom styles

- Read with `-f docx+styles`. The extension is off by default; without it every custom style is flattened. Tested.
- Write a style with `::: {custom-style="My Style"}` or `[text]{custom-style="My Style"}`. A class such as `{.MyStyle}` produced no style at all. Tested.
- `reverse.lua` removes the wrappers for styles Pandoc assigns by itself (Body Text, First Paragraph, Compact, captions, footnote text), so the Markdown stays readable. It also strips the style from figures, because Markdown cannot carry it and Pandoc would otherwise write raw HTML, which rebuilds without the caption. Tested.
- A paragraph style named `TOC Heading` is read as a level 1 heading. `reverse.lua` turns it back into a `custom-style` block so the heading count stays right.

## Page breaks

Pandoc drops page breaks when it reads a DOCX. Tested: 9 in the original, 0 in the rebuild. `extract_parts.py` makes a reading copy where each break is the text `PGBRMK1PGBRMK` (no spaces around it, so no space leaks into the text), and `reverse.lua` turns that into a raw `<w:br w:type="page"/>` run in `doc.md`. The rebuild then has the same number. Tested.

## Table of contents

A table of contents is a content control holding a field. Pandoc reads its entries as plain paragraphs and the rebuild loses the field. `extract_parts.py` saves the original block to `toc.xml`, with the namespace declarations it uses. Without them the rebuilt `document.xml` is not valid XML and Word will not open it. Tested. `reverse.lua` replaces the entries with `<!-- TOC -->` and `build.lua` puts `toc.xml` back. The page numbers are the cached ones until the field is updated in Word.

## Tables

- Column widths follow the number of dashes in the separator line of a multiline or grid table, not the original widths. Tested.
- Mixed table markup (grid and multiline) makes editing the dashes by hand impractical. `extract_parts.py` saves the original widths to `data/table-widths.txt`, `build.lua` sets the relative widths from it, and `postprocess.py` writes the exact table, column and cell widths. Both apply by table order, and both refuse to apply if the number of tables changed.
- Pandoc writes table cells without a width. The exact widths fix the proportions; the compare checks only the proportions.

## Empty paragraphs, tabs and direct formatting

- Pandoc drops empty paragraphs, tab characters, text colours, sizes, fonts, paragraph alignment and spacing. Tested: the first rebuild had 4 of 115 empty paragraphs, no colours, and a different page count.
- Empty body paragraphs are saved verbatim in `empty-paragraphs.txt`. The reading copy replaces each with a marker, `reverse.lua` turns the marker into a `<!-- P12 -->` line, and `build.lua` puts the saved XML back. Tested: 20 pages against 20.
- Tabs are marked `TABMK1TABMK` with no spaces around it and come back as raw `<w:tab/>` runs. Tested: the older ` TABMARK ` marker left a real space on each side of the tab (`Label one:  ____`).
- Direct formatting of a run (colour, size, font, shading, highlight, character spacing) and of a body paragraph (alignment, indent, spacing, tab stops, borders, keep-with-next) becomes a named style, `DF1`, `DP1` and so on, added to the reading copy and to `reference.docx`. Pandoc reads a named style as `custom-style`, so it survives. Tested: the red, orange and green severity labels came back.
- Paragraphs in tables are not given `DP` styles. Their alignment, shading, row heights and look flags come from `table-cells.txt` and `table-props.json` in `postprocess.py`.
- Pandoc follows the `basedOn` chain when it looks for captions, so a style based on `Caption` is still a caption. The caption `DP` style copies the caption formatting instead of inheriting it. Tested.
- A caption next to a table is turned into the table's title by Pandoc and moved above it, and the table style is attached to that title. Without the title the table loses its style, so `table-styles.txt` keeps each table's style and `build.lua` sets it. Tested.
- `SEQ` fields are replaced by their current number, so captions read "Table 2: ..." as plain text and do not renumber.
- Empty rows in a table are dropped by Pandoc. `table-cells.txt` marks each original row `R` or `E` and `postprocess.py` puts the empty ones back when the counts allow it. Tested: it brought back the blank page the original had.

## Floating shapes and text boxes

- A floating shape (`mc:AlternateContent`) leaves as raw XML in `template/shapes/N.xml`, with `<w:r><!--SHAPE N--></w:r>` in the `.md`, and `postprocess.py` puts it back with fresh drawing ids.
- A text box inside such a shape keeps its text editable. `extract_parts.py` moves the paragraphs of the `mc:Choice` copy to just after the anchoring paragraph, between `<!-- TEXTBOX N -->` and `<!-- /TEXTBOX N -->` in the `.md`. `postprocess.py` cuts them out again and fills every `w:txbxContent` copy of the shape (Choice and the VML Fallback) with them, giving each copy its own picture ids. Tested on a document with 18 text boxes: 36 copies back, text, `textDirection` and pictures added in `doc.md` inside both.
- Edit only between the markers. A picture added there sits inside the box; give it `{width=...}`, because the box has a fixed size and clips what does not fit.
- `data/original-flat.xml` is the original with the boxes moved the same way, so the format transfer can match box paragraphs, and an anchoring paragraph matches by its `SHPMKnSHPMK` text.
- A shape inside another shape's text box, and a VML-only text box with no `mc:AlternateContent`, are still unhandled.

## Math

- Pandoc reads Word equations (OMML) as LaTeX and writes LaTeX back as native Word math.
- Complex equations (matrices, equation arrays, unusual accents) can degrade. Compare the rendered equations by eye.
- A formula stored as an image is not converted. Do not guess it.
- Macros: Pandoc expands `\newcommand` definitions it finds in the Markdown (the `latex_macros` extension). A separate `.tex` file is not read unless it is passed as an input file.

## Will not round trip

- VML-only text boxes, shapes nested in a text box, charts, SmartArt.
- Content controls other than the table of contents, and form fields.
- Fields other than the table of contents, such as cross-references and `SEQ` numbers.
- Comments and tracked changes. By default Pandoc accepts tracked changes; `--track-changes=all` keeps them as spans.
- Custom list numbering definitions, merged or nested table cells, multi-column and multi-section layouts.
- Macros, embedded fonts and anything that runs code.

## Fonts

- `inventory.py` lists the fonts named in styles, in body runs (including the fonts of the `DF` styles the text uses), in headers and footers, and the theme fonts, and checks each with `fc-match`. Tested on a document whose theme font was not installed: that font and others were reported missing.
- The rebuild names the same fonts, because the styles and the theme come from the original. Nothing is embedded.
- LibreOffice does not resolve theme font references. Tested: text that only had the theme font fell back to a CJK font, while text with an explicit font name fell back to a different one, so cell headers and line spacing looked different in the render although the XML was the same. Judge the look with the real fonts installed.

## Where things live

- `~/.docx-roundtrip/engine/` holds `build.lua` and `postprocess.py`, copied there by `reverse.sh` whenever they differ from the skill's. `build.sh` calls them, so updating the skill updates every run folder's next build.
- `~/.docx-roundtrip/runs/<name>/` holds one run. Its root has only `<name>.md`, `build.sh` and `<name>.docx`; the rest is in `template/` (reference.docx, toc.xml, extra-styles.xml, media, shapes), `data/` (the files the helpers read: `table-*.txt`, `empty-paragraphs.txt`, `raw-inlines.json`, `breaks.txt`, `original-flat.xml`), `check/` (gates, coverage, inventory, font decision, run state) and `report/` (`REPORT.md`, `report.html`). `scripts/layout.py` is the one table of these paths.
- `DOCX_ROUNDTRIP_HOME` replaces `~/.docx-roundtrip`; the tests use it so they never touch the real one.

## What the identity count found that the other gates missed

Found by running `identity.py` on a real report and then the render. Each was invisible to the structure and fidelity gates, and each is now fixed and covered in `tests/run.sh`.

- Pandoc's smart typography turned a space after an abbreviation into a non-breaking space. Both directions use `markdown-smart` now.
- A single space at the end of a paragraph or before a line break was dropped, and a space at the edge of a styled run lost the run's formatting when Pandoc moved it out of the span. `edge_spaces` marks them as `SPMK1SPMK`.
- A line break is written as a bare run, so a code block lost its font on every newline. `breaks.txt` keeps the run properties of each break in order, and `build.lua` writes them back when the number of breaks is unchanged. Otherwise a break takes the style of the span beside it.
- Pandoc rewrote every picture and left out `distL` and `distR`. The renderer then used its default of 114300 EMU (0.125 inch) and the picture moved right. A picture with the same bytes and size gets its original element back.
- Empty paragraphs inside a table cell were dropped, and cells took the grid widths instead of their own.
- Live `SEQ` caption numbers became plain text, and 39 of 65 bookmarks were lost. Both are cut out as raw XML and put back after the build. A bookmark Pandoc invents for a heading stays only when a link points at it.
- Custom XML parts and the endnotes part were not written, and the document properties were replaced.
- A paragraph holding only a page break did not get its original properties back, because the format transfer skipped paragraphs without text.

## Why the compare is not enough

`inventory.py` checks structure from the XML. It cannot see layout. Tested: a rebuild passed the compare while LibreOffice drew every table wrongly. Always render and look (`render.sh`) when a renderer is available.

## Paths

Keep `--reference-doc` and image paths relative to the run folder, and run `build.sh`, which changes into the run folder first, so the build works from anywhere. Pictures extracted from the original sit in `template/media`, so the `.md` points at `template/media/...`.

## Paragraph format transfer and fidelity

`postprocess.py` `transfer_paragraph_formats` aligns the original and rebuilt paragraphs by text and copies the original paragraph properties (style, direct formatting, paragraph-mark run properties), keeping the rebuilt numbering. `fidelity.py` resolves the effective formatting of every paragraph (docDefaults, style chain, direct) in both files and prints each difference. `coverage.py` is the property ledger, `verify.py` runs all gates, `run.py` holds the phase state. See `phases.md`.
