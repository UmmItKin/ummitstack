# Measuring trigger accuracy

The script's trigger item is a lint of the description. This is the honest measurement, and it is a proxy: it asks a fresh reader whether the description would select the skill for a prompt, not whether the harness does.

## Steps

1. From the skill's real use cases, write 10 to 20 prompts. Half should trigger the skill, half should not. Include paraphrases, a near-miss topic and a prompt that mentions the same tools but asks for something else.
2. For each prompt, start a fresh subagent at low effort. Give it only the skill's name and description, and the prompt. Do not give it the `SKILL.md` body, the expected answer or the other prompts.
3. Ask it: "Would this skill be selected for this task? Answer yes or no, then one line why." Keep the raw answers.
4. Report two rates, not one accuracy number:
   - trigger rate: yes answers on the should-trigger prompts
   - false-positive rate: yes answers on the should-not-trigger prompts
5. The guide's target is about 90 percent on should-trigger prompts. A lower rate means the description needs more concrete user phrases. A high false-positive rate means the description is too broad; add a negative trigger or narrow the scope.

## Limits

The subagent sees one description, not the full installed skill list, so this does not reproduce the harness's selection. It measures whether the description carries the right signal. Say that when reporting the rate, and keep it separate from the score the script prints.

Record the prompts, the raw answers and both rates next to the audit. A trigger run with fewer than 10 prompts establishes very little.
