#!/bin/sh
# Usage: sh tests/run.sh
# The message must name only things that exist, and the skill must stay a message (no scripts, no tools).
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
main=$here/../pdf-roundtrip
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

msg=$(sed -n '/^## Message/,$p' "$here/SKILL.md")
for f in identity.py typ_build.py; do
  [ -f "$main/scripts/$f" ] && printf '%s' "$msg" | grep -q "${f%.py}" && ok "the message names ${f%.py}, which exists" || bad "${f%.py} is missing from the message or from pdf-roundtrip"
done
for f in "<name>.md" "<name>.pdf" build.sh template/ check/ layout.json adjust.json report/report.html report/REPORT.md; do
  printf '%s' "$msg" | grep -q "$f" && ok "the message explains $f" || bad "the message does not mention $f"
done
printf '%s' "$msg" | grep -q "pixels" && printf '%s' "$msg" | grep -q "% the same" && [ -f "$main/scripts/pixels.py" ] && ok "the message names the percentages and pixels.py, which exists" || bad "the message does not explain the percentages"
printf '%s' "$msg" | grep -q "PDF_ROUNDTRIP_HOME" && grep -q "PDF_ROUNDTRIP_HOME" "$main/scripts/reverse.py" && ok "PDF_ROUNDTRIP_HOME is real" || bad "PDF_ROUNDTRIP_HOME is not in reverse.py"
printf '%s' "$msg" | grep -q "empty" && grep -q "EMPTY" "$main/scripts/typ_build.py" && ok "the empty-line marker is real" || bad "the empty-line marker is not in typ_build.py"
if command -v typst >/dev/null 2>&1 && command -v pdftohtml >/dev/null 2>&1; then
  T=$(mktemp -d)
  python3 "$main/tests/make_fixture.py" "$T/f.pdf" >/dev/null 2>&1 && PDF_ROUNDTRIP_HOME="$T/home" python3 "$main/scripts/reverse.py" "$T/f.pdf" "$T/out" >/dev/null 2>&1
  [ -f "$T/out/build.sh" ] && [ "$(wc -l < "$T/out/build.sh")" -le 4 ] && printf '%s' "$msg" | grep -q "three lines" && ok "a real build.sh is still three lines, as the message says" || bad "build.sh no longer matches 'three lines'"
  [ -f "$T/out/f.md" ] && grep -q "^<!-- page 1 -->$" "$T/out/f.md" && ok "a real <name>.md has the page marker the message names" || bad "the .md has no page marker"
  [ "$(find "$T/out" -maxdepth 1 -type f -printf '%f\n' | sort | tr '\n' ' ')" = "build.sh f.md f.pdf " ] && [ -f "$T/out/template/layout.json" ] && [ -f "$T/out/template/adjust.json" ] && [ -f "$T/out/template/original.pdf" ] && ok "a real run has the two root files and the template files the message names" || bad "the generated run does not match the message"
  rm -rf "$T"
else
  echo "skip: typst or pdftohtml is not installed, so the generated files were not checked"
fi
[ ! -d "$here/scripts" ] && ok "the skill has no scripts, so it can only print" || bad "the skill grew a scripts folder"
python3 - "$here/SKILL.md" <<'PY' && ok "no em dash, arrow or emoji" || bad "a banned glyph is in SKILL.md"
import re, sys
text = open(sys.argv[1], encoding="utf-8").read()
bad = re.findall("[\u2014\u2190-\u21ff\u2600-\u27bf\U0001f300-\U0001faff]", text)
sys.exit(1 if bad else 0)
PY
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
