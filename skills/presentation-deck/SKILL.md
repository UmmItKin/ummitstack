---
name: presentation-deck
description: Build a PowerPoint deck with ppt-master, which converts one SVG per slide into native editable PPTX shapes, plus speaker notes and a PDF. Use when the user asks to build, rebuild, debug or re-export a deck from SVG sources with ppt-master, such as "build the deck" or "make the PPTX again".
---

# Build a deck with ppt-master

ppt-master converts one SVG per slide into native, editable PowerPoint shapes, not images. This skill covers building and re-exporting a deck that is already authored; planning, templates and slide authoring belong to the installed ppt-master skill.

## Build
1. Check that the project has `svg_output/` and that ppt-master is installed at `~/.claude/skills/ppt-master/scripts`. Set `PPT_MASTER_SCRIPTS` to use another scripts directory, and `PPT_MASTER_PYTHON` to pick the interpreter that has ppt-master's requirements installed.
2. Run the pipeline:
   ```sh
   sh <skill-dir>/scripts/build.sh <project-dir>
   ```
3. Read the last line. `ok: N slides, <path>.pptx` means the slide count, PPTX and PDF matched. A `build: ...` line means it exited nonzero before or at that step; fix the named input or tool and run it again. `skip: rsvg-convert not installed` means no PDF was made; install rsvg-convert and run it again.
4. Read `references/build.md` for the manual commands, export flags, the source layout and the known traps.

To draw or restyle slides and diagrams, use the `unslop-powerpoint-style` skill.
