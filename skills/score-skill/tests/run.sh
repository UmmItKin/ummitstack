#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/score.py
T=$(mktemp -d)
python3 "$here/make_fixtures.py" "$T" >/dev/null
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
run() { python3 "$s" "$@" >"$T/out" 2>"$T/err"; }

run "$T/good"; code=$?
[ "$code" -eq 0 ] && grep -q "score: 100/100" "$T/out" && ok "a clean skill scores 100" || bad "a clean skill failed (exit $code): $(cat "$T/out" "$T/err")"

run "$T/good" --tests; code=$?
[ "$code" -eq 0 ] && grep -q "score: 100/100" "$T/out" && grep -q "PASS tests_pass" "$T/out" && ok "with --tests a passing suite keeps 100" || bad "a passing suite did not keep 100 (exit $code): $(cat "$T/err")"

run "$T/nowhen"; code=$?
[ "$code" -eq 0 ] && grep -q "FAIL trigger_when" "$T/out" && grep -q "FAIL trigger_concrete" "$T/out" && ! grep -q "score: 100/100" "$T/out" && ok "a model-invoked skill without a use-when cue loses trigger points" || bad "the missing trigger cue was not scored (exit $code): $(cat "$T/out" "$T/err")"

run "$T/explicit"; code=$?
[ "$code" -eq 0 ] && grep -q "NA.*trigger_when" "$T/out" && ! grep -q "FAIL trigger_concrete" "$T/out" && ok "explicit invocation is exempt from the use-when cue and its slash command is a concrete trigger" || bad "explicit invocation was not exempted (exit $code): $(cat "$T/out" "$T/err")"

for case in badfront badname yamlbad xml readme glyph homedir email; do
  run "$T/$case"; code=$?
  [ "$code" -eq 1 ] && grep -q "hard gates: fail" "$T/out" && ok "$case hard-fails" || bad "$case did not hard-fail (exit $code): $(cat "$T/out" "$T/err")"
done

run "$T/badfront"; grep -q "FAIL hard:frontmatter" "$T/out" && ok "the missing frontmatter is named" || bad "the missing frontmatter was not named"
run "$T/badname"; grep -q "FAIL hard:name_folder" "$T/out" && ok "a name that does not match the folder is named" || bad "the name mismatch was not named"
run "$T/yamlbad"; grep -q "FAIL hard:yaml" "$T/out" && ok "invalid YAML is named" || bad "invalid YAML was not named"
run "$T/xml"; grep -q "FAIL hard:no_xml" "$T/out" && ok "XML in the frontmatter is named" || bad "XML in the frontmatter was not named"
run "$T/readme"; grep -q "FAIL hard:no_readme" "$T/out" && ok "a README inside the skill is named" || bad "the README was not named"
run "$T/glyph"; grep -q "banned glyph" "$T/out" && ok "a banned glyph is named by file and kind" || bad "the banned glyph was not named"
run "$T/homedir"; grep -q "home path" "$T/out" && ok "a home path is named by file and kind" || bad "the home path was not named"
run "$T/email"; grep -q "email" "$T/out" && ok "an email is named by file and kind" || bad "the email was not named"

run "$T/norefs"; code=$?
[ "$code" -eq 0 ] && grep -q "FAIL refs_linked" "$T/out" && ok "unlinked references cost points without a hard fail" || bad "unlinked references are wrong (exit $code): $(cat "$T/out" "$T/err")"

run "$T/long"; code=$?
[ "$code" -eq 0 ] && grep -q "FAIL word_5000" "$T/out" && ok "a long SKILL.md costs points" || bad "the word limit is wrong (exit $code): $(cat "$T/out" "$T/err")"

run "$T/badtests" --tests; code=$?
[ "$code" -eq 1 ] && grep -q "FAIL tests_pass" "$T/out" && ok "a failing suite fails the run" || bad "a failing suite did not fail (exit $code): $(cat "$T/out" "$T/err")"

run "$T/notests"; code=$?
[ "$code" -eq 0 ] && grep -q "FAIL tests_present" "$T/out" && ok "no tests costs points without a hard fail" || bad "missing tests are wrong (exit $code): $(cat "$T/out" "$T/err")"

run "$T/notests" --tests; code=$?
[ "$code" -eq 0 ] && grep -q "NA.*tests_pass" "$T/out" && ok "no tests run is not a failure" || bad "missing tests with --tests are wrong (exit $code): $(cat "$T/out" "$T/err")"

run "$T/good" --json "$T/g.json"; code=$?
[ "$code" -eq 0 ] && python3 -c "import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if len(d) == 1 and d[0]['score'] == 100 else 1)" "$T/g.json" && ok "the JSON result is written" || bad "the JSON result is wrong (exit $code)"

run "$T"; code=$?
[ "$code" -eq 1 ] && grep -q "^skills:" "$T/out" && grep -q "badfront" "$T/out" && ok "a parent folder scores every child and fails on a hard case" || bad "the parent mode is wrong (exit $code): $(cat "$T/err")"

run "$here/.."; code=$?
[ "$code" -eq 0 ] && grep -q "score: 100/100" "$T/out" && ok "the score skill passes its own structural score" || bad "the score skill does not pass its own score (exit $code): $(cat "$T/out" "$T/err")"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
