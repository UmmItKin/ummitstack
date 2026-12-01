---
name: prompt-how
description: Turn a rough request into a ready-to-paste prompt, and when the work splits into independent pieces, into a fan-out prompt with one assignment per subagent. Use when the user types /prompt-how, asks how to phrase or structure a task, or says they want to open subagents and fan out the work, such as /prompt-how I want to fan out these checks.
---

# Prompt how

Arguments: $ARGUMENTS
(Claude Code fills these in. In Codex, or if the line above still shows a placeholder, read them from the user's message.)

The user has a goal but not the words. You write the prompt they can paste. You do not do the work unless they say to run it.

## 1. Read the goal
The argument is the rough request. If it is empty, ask for the goal in one line. Do not write a prompt before you know what the deliverable is.

## 2. Ask only what changes the prompt
Ask at most three questions, in one message, with a recommended answer for each:
- What is the deliverable, and where should it go?
- What inputs and constraints must the agent respect?
- Can the work split into independent pieces? If yes, how many, and what does each own?

Skip any question the request already answers. If the user says "just give me the prompt", use the defaults you have and mark the assumptions.

## 3. Choose single or fan-out
Fan out only when the pieces are independent, the work is large enough to be worth the coordination, and the outputs can merge. Do not fan out when the pieces depend on each other, share files, or one agent is cheaper.

A fan-out prompt has four parts:
1. One shared brief: goal, inputs, rules and the output contract.
2. One block per subagent: a name, the files or folders it owns, its scope, its output path and a done check.
3. A merge step: who collects the outputs, what to compare, and what to do with conflicts.
4. The literal instruction "fan out these subagents", so the orchestrator starts them in parallel.

Never give two subagents the same file. If two pieces would touch the same file, serialize them or give both to one agent. If a done check fails, the subagent fixes it or reports it; the merge step does not paper over it.

## 4. Write the prompt
Use `references/fan-out-template.md` for the fan-out shape. Put the finished prompt in one fenced block, ready to paste. Add no commentary inside the block. Write it in the user's language. Under it, name each assumption in one line.

## 5. Offer to run it
Ask once: "Run it now?" If yes, execute the fan-out with the named assignments, keep the merge step and report. If no, stop with the prompt.

## Example
Input: `/prompt-how I want to fan out the checks for three assignments`

Output:
```text
Fan out these subagents for one job. You are the lead.

## Shared brief
Goal: check three assignments against the same rubric.
Inputs: the three folders and the rubric.
Rules: no edits outside your own folder; report every failure with file and line.
Output contract: one report per folder at /tmp/check-<name>.md.

## Subagent 1: assignment-a
Owns: /path/to/assignment-a
Scope: check folder a against the rubric.
Output: /tmp/check-a.md
Done when: every rubric item has a pass or fail line.

## Subagent 2: assignment-b
Owns: /path/to/assignment-b
Scope: check folder b against the rubric.
Output: /tmp/check-b.md
Done when: every rubric item has a pass or fail line.

## Merge
Collect: /tmp/check-a.md and /tmp/check-b.md
Compare: the same rubric item must use the same rule.
Conflicts: if two reports disagree, quote both and ask me.
```

## Limits
- The prompt is only as good as the goal. Ask instead of inventing facts, paths or acceptance checks.
- A fan-out is not free. If two agents would do the same reading or edit the same file, say so and propose one agent.
- You write the prompt, not the result. Do not start the work before the user confirms.
