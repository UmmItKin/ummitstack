#!/bin/sh
# Usage: sh tests/run.sh
# The message must name only things that exist, and the skill must stay a message (no scripts, no tools).
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
main=$here/../docx-reverse-pandoc
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

msg=$(sed -n '/^## Message/,$p' "$here/SKILL.md")
for f in identity.py fonts.py; do
  [ -f "$main/scripts/$f" ] && printf '%s' "$msg" | grep -q "${f%.py}" && ok "the message names ${f%.py}, which exists" || bad "${f%.py} is missing from the message or from docx-reverse-pandoc"
done
for f in reference.docx build.sh doc.md REPORT.md report.html; do
  printf '%s' "$msg" | grep -q "$f" && ok "the message explains $f" || bad "the message does not mention $f"
done
grep -q 'sh "\$e/build.lua"\|build.lua' "$main/scripts/reverse.sh" && [ "$(sed -n '/cat > "\$out\/build.sh"/,/^EOF/p' "$main/scripts/reverse.sh" | grep -vc '^cat\|^EOF\|^#!')" -le 3 ] && printf '%s' "$msg" | grep -q "three lines" && ok "build.sh is still three lines, as the message says" || bad "build.sh no longer matches 'three lines'"
printf '%s' "$msg" | grep -q "DOCX_REVERSE_HOME" && grep -q "DOCX_REVERSE_HOME" "$main/scripts/reverse.sh" && ok "DOCX_REVERSE_HOME is real" || bad "DOCX_REVERSE_HOME is not in reverse.sh"
[ ! -d "$here/scripts" ] && ok "the skill has no scripts, so it can only print" || bad "the skill grew a scripts folder"
python3 - "$here/SKILL.md" <<'PY' && ok "no em dash, arrow or emoji" || bad "a banned glyph is in SKILL.md"
import re, sys
text = open(sys.argv[1], encoding="utf-8").read()
bad = re.findall("[\u2014\u2190-\u21ff\u2600-\u27bf\U0001f300-\U0001faff]", text)
sys.exit(1 if bad else 0)
PY
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
