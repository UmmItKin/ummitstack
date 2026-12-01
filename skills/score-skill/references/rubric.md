# Scoring rubric

The score has hard gates, a weighted checklist and an optional test run. The guide's Reference A checklist is the source; the repo's static check adds the public-repo rules. Page numbers are from The Complete Guide to Building Skills for Claude, 33 pages.

## Hard gates

Each gate must pass. A failure caps the score at 59 and exits 1.

| Gate | Passes when | Guide |
|---|---|---|
| frontmatter | `SKILL.md` starts with `---` and the closing `---` | p. 10 |
| yaml | the frontmatter parses as YAML, or the fallback finds no unquoted `: ` or ` #` | p. 10 |
| name_kebab | `name` matches `[a-z0-9]+(-[a-z0-9]+)*` | p. 10 |
| name_folder | `name` equals the folder name | p. 10 |
| name_reserved | the name does not start with `claude` or `anthropic` | p. 11 |
| desc_len | the description is 1 to 1024 characters | p. 10 |
| no_xml | the frontmatter has no `<` or `>` | p. 11 |
| no_readme | no `README.md` inside the skill folder | p. 10 |
| static_ok | no em dash, arrow glyph, emoji, home path or non-example email in the skill's text files | p. 11, p. 30 |

The static check reads `.md`, `.py`, `.sh`, `.lua`, `.json`, `.txt`, `.typ`, `.tla` and `.cfg` files. It skips `__pycache__`.

## Weighted items

The score is `round(100 * earned / possible)`, where an item that is not applicable is left out of `possible`.

| Item | Weight | Passes when | Guide |
|---|---|---|---|
| trigger_when | 15 | the description has a "Use when", "Use for" or "when the user" cue. Not applicable when `disable-model-invocation: true` | p. 10, p. 11 |
| trigger_concrete | 10 | the description names real triggers with "such as", "for example", "when the user" or a quoted phrase | p. 11 |
| word_5000 | 10 | `SKILL.md` is at most 5,000 words | p. 27 |
| refs_linked | 5 | when a `references/` folder exists, `SKILL.md` mentions `references/` | p. 13 |
| scripts_linked | 5 | when a `scripts/` folder exists, `SKILL.md` mentions `scripts/` | p. 13 |
| actionable | 10 | the instructions have numbered steps or a command block | p. 13 |
| error_cue | 8 | the skill mentions an error, failure, exit code or refusal | p. 13 |
| examples | 7 | the skill has an example or a command block | p. 13 |
| static_ok | 15 | the same static check as the hard gate | p. 30 |
| tests_present | 10 | `tests/run.sh` exists | p. 15, p. 30 |
| tests_pass | 15 | with `--tests`, the test script exits 0 and reports no failures. Not applicable without `--tests`, when the tests are missing, or when they skip | p. 15, p. 16 |

A skip is not a pass. Without `--tests` the pass item is not applicable, so the score measures structure only and the output says so.

## Reading the number

| Score | Meaning |
|---|---|
| 90 to 100 | ship |
| 75 to 89 | fix the named items |
| 60 to 74 | real gaps |
| below 60 | a hard gate failed |

## What the score does not measure

- Whether the skill should exist, or whether its task matters.
- The real trigger rate. The description lint is a proxy; use `references/trigger-tests.md` for the test with fresh subagents.
- Task success. The test suite is the skill's own evidence; a task benchmark with and without the skill is a separate, heavier run.
- Prose quality. The instruction, example and error items are cues; read the skill before trusting a high score.
