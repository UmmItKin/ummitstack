---
name: score-skill
description: Score a skill against the Anthropic skill-building guide with one reproducible number, covering frontmatter, naming, trigger wording, progressive disclosure, instructions and evidence from the static check and the skill's own tests. Use when asked to score, audit, benchmark, compare or quantify a skill, such as score this skill or audit all skills, and before improving one.
---

# Score a skill

A score is a number with evidence behind it, not an opinion. One script reads a skill folder, prints a weighted score out of 100 with every check that passed or failed, and can run the skill's own tests for the evidence part.

## Run it
```sh
python3 <skill-dir>/scripts/score.py SKILL_DIR
python3 <skill-dir>/scripts/score.py SKILL_DIR --tests
python3 <skill-dir>/scripts/score.py SKILL_DIR --json OUT
python3 <skill-dir>/scripts/score.py skills
```

`SKILL_DIR` is a folder with a `SKILL.md`. A folder without one is read as a parent, and every child with a `SKILL.md` is scored. `--tests` runs each skill's `tests/run.sh` and counts the pass rate. `--json` writes the full result.

## What the number means
Hard gates: frontmatter, valid YAML, a kebab-case name matching the folder, a reserved-name check, a description of 1 to 1024 characters without XML tags, no `README.md` inside the skill, and a static check for banned glyphs, home paths and email addresses. A hard failure caps the score at 59 and exits 1.

The rest is weighted: trigger wording (25), progressive disclosure (15), instructions (25) and evidence (35). The exact items, weights and the guide pages behind them are in `references/rubric.md`.

The trigger item is a lint of the description. It rewards a "Use when" cue and concrete trigger phrases, and it does not measure the real selection. `references/trigger-tests.md` has the honest test with fresh subagents; report that rate separately and never fold it into the score without saying so.

## Read the result
- 90 to 100: ship.
- 75 to 89: fix the named items before publishing.
- 60 to 74: real gaps, read the skill with fresh eyes.
- Below 60: a hard gate failed, do not publish.

The failed items name the exact check. A static error also names the file and the kind, never the secret itself.

## Improve in this order
1. Hard gates first. A skill with invalid frontmatter is not improved by better prose.
2. Evidence next. A skill without tests loses the functional check; add a test only when the behavior can fail in a way a test can see.
3. Trigger wording next. Put the user phrases in the description, not only in the body.
4. Progressive disclosure last. Move detail to references and link it.

After a change, run `score.py` and the skill's tests again. A score that rises while a test fails is not an improvement.

## Limits
The instruction, example and error items are heuristics. A skill can pass them with weak prose, so read the skill before trusting a high score. The score does not decide whether the skill should exist, and it does not measure task success. The trigger rate is not measured here; `references/trigger-tests.md` is the way to do it.

Run `sh tests/run.sh` after changing the script.
