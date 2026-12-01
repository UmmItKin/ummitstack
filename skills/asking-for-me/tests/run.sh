#!/bin/sh
# Usage: sh tests/run.sh
# Runs validate.py on a valid run and on bad runs and solvers it must reject.
set -u
here=$(cd "$(dirname "$0")" && pwd)
v=$here/../scripts/validate.py
T=$(mktemp -d)
trap 'rm -rf "$T"' 0
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

cat > "$T/valid.json" <<'EOF'
{
  "topic": "Inheritance",
  "course": "Java",
  "profile": "quick",
  "budget": 2,
  "agents_used": 1,
  "run_status": "complete",
  "incomplete_reason": null,
  "source": null,
  "units": [
    {"id": "inheritance::quiz", "concept": "Inheritance", "kind": "quiz", "state": "covered", "reason": null}
  ],
  "items": [
    {"id": "q01", "kind": "quiz", "concept": "Inheritance", "q": "Which keyword makes a class extend another?", "options": ["extends", "implements", "inherits", "super"], "answer": 0, "hint": "It is about a parent class.", "why": "A class uses extends for a parent class."}
  ]
}
EOF

cat > "$T/duplicate.json" <<'EOF'
{
  "topic": "Inheritance",
  "profile": "quick",
  "budget": 2,
  "agents_used": 1,
  "run_status": "complete",
  "units": [
    {"id": "inheritance::quiz", "concept": "Inheritance", "kind": "quiz", "state": "covered", "reason": null}
  ],
  "items": [
    {"id": "q01", "kind": "quiz", "concept": "Inheritance", "q": "Which keyword makes a class extend another?", "options": ["extends", "implements", "inherits", "super"], "answer": 0, "hint": "It is about a parent class.", "why": "A class uses extends for a parent class."},
    {"id": "q01", "kind": "quiz", "concept": "Inheritance", "q": "Which keyword makes a class use a parent class?", "options": ["extends", "implements", "inherits", "super"], "answer": 0, "hint": "It is about a parent class.", "why": "A class uses extends for a parent class."}
  ]
}
EOF

sed 's/"answer": 0/"answer": 9/' "$T/valid.json" > "$T/wrong-key.json"
sed 's/"agents_used": 1/"agents_used": 3/' "$T/valid.json" > "$T/over-budget.json"
printf '%s\n' '{"answers": {"q01": 0}}' > "$T/solver-ok.json"
printf '%s\n' '{"answers": {"q01": 1}}' > "$T/solver-wrong.json"
printf '%s\n' '{"answers": {"q01": 0}, "ambiguous": ["q01"]}' > "$T/solver-ambiguous.json"

python3 "$v" "$T/valid.json" > "$T/out.txt" 2>&1
[ $? -eq 0 ] && ok "a valid run exits 0" || bad "a valid run was rejected: $(cat "$T/out.txt")"
python3 "$v" "$T/valid.json" --solver "$T/solver-ok.json" > "$T/out.txt" 2>&1
[ $? -eq 0 ] && ok "a matching solver exits 0" || bad "a matching solver was rejected: $(cat "$T/out.txt")"
python3 "$v" "$T/wrong-key.json" > "$T/out.txt" 2>&1
[ $? -eq 1 ] && grep -q "q01: answer must be an index" "$T/out.txt" && ok "an answer outside the options exits 1" || bad "an answer outside the options was accepted"
python3 "$v" "$T/valid.json" --solver "$T/solver-wrong.json" > "$T/out.txt" 2>&1
[ $? -eq 1 ] && grep -q "q01: key 0, solver 1" "$T/out.txt" && ok "a solver disagreement exits 1 and names the item" || bad "a solver disagreement was accepted"
python3 "$v" "$T/valid.json" --solver "$T/solver-ambiguous.json" > "$T/out.txt" 2>&1
[ $? -eq 1 ] && grep -q "q01: solver called it ambiguous" "$T/out.txt" && ok "an ambiguous item exits 1" || bad "an ambiguous item was accepted"
python3 "$v" "$T/duplicate.json" > "$T/out.txt" 2>&1
[ $? -eq 1 ] && grep -q "q01: duplicate id" "$T/out.txt" && ok "a duplicate id exits 1" || bad "a duplicate id was accepted"
python3 "$v" "$T/over-budget.json" > "$T/out.txt" 2>&1
[ $? -eq 1 ] && grep -q "run: agents_used must be an integer from 0 to budget" "$T/out.txt" && ok "agents_used over budget exits 1" || bad "agents_used over budget was accepted"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
