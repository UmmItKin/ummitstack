#!/bin/sh
# Usage: sh scripts/check.sh
set -u
cd "$(dirname "$0")/.."
case "$(uname -s)" in
  Linux) grep -qi '^ID=arch' /etc/os-release 2>/dev/null || echo "note: these scripts are tested on Arch Linux only; this Linux may behave differently" ;;
  *) echo "warning: these scripts and tests are written and tested on Arch Linux only; on $(uname -s) they may fail or behave differently" ;;
esac
fail=0
for t in skills/*/tests/run.sh lsp/tests/run.sh; do
  [ -e "$t" ] || continue
  echo "== $t"
  sh "$t" || fail=1
done
echo "== TLA+ model check"
sh scripts/tla-check.sh || fail=1
echo "== settings toggle verification"
python3 .claude/skills/verify-settings-toggle/scripts/check.py | head -1 && python3 .claude/skills/verify-settings-toggle/scripts/prove-catches.py >/dev/null && echo "PASS settings toggle: check passes and all breaks are caught" || { python3 .claude/skills/verify-settings-toggle/scripts/check.py | grep -E '^(NEW|FIXED)'; echo "FAIL settings toggle verification"; fail=1; }
sh .claude/skills/verify-settings-toggle/scripts/sync.sh || echo "note: the verified code moved, see .claude/skills/verify-settings-toggle/coverage.md"
echo "== shared files must be identical"
for f in run.py pagescore.py; do
  cmp -s skills/docx-reverse-pandoc/scripts/$f skills/pdf-reverse-pandoc/scripts/$f || { echo "FAIL $f differs between docx-reverse-pandoc and pdf-reverse-pandoc"; fail=1; }
done
cmp -s skills/use-proton-cli/scripts/redact_urls.py skills/manage-proton-mail/scripts/redact_urls.py || { echo "FAIL redact_urls.py differs between use-proton-cli and manage-proton-mail"; fail=1; }
echo "== unslop scan"
if [ -f skills/unslop-writing/scripts/scan.py ]; then
  python3 skills/unslop-writing/scripts/scan.py skills/docx-reverse-pandoc/SKILL.md skills/docx-reverse-pandoc/references/*.md >/dev/null 2>&1 || echo "scan reported hits (review by hand)"
fi
exit $fail
