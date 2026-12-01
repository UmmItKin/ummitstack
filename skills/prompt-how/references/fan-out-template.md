# Fan-out prompt template

Fill this in and paste it. Delete any line that does not apply.

```text
Fan out these subagents for one job. You are the lead.

## Shared brief
Goal: <one sentence>
Inputs: <paths or links>
Rules: <constraints every subagent follows>
Output contract: <what each returns and where it goes>

## Subagent 1: <name>
Owns: <files or folders, disjoint from the others>
Scope: <what to do>
Output: <path>
Done when: <a check someone else can run>

## Subagent 2: <name>
Owns: <files or folders, disjoint from the others>
Scope: <what to do>
Output: <path>
Done when: <a check someone else can run>

## Merge
Collect: <paths>
Compare: <what must agree>
Conflicts: <how to resolve>

Do not let two subagents write the same file. If a piece depends on another, run it after the merge instead.
```
