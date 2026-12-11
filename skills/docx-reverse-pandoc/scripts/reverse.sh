#!/bin/sh
# Usage: reverse.sh input.docx [out-dir] [--allow-missing-fonts]
# Without out-dir the run goes in ~/.docx-reverse/runs/<name> (a new -2, -3 folder when that one is taken). The shared helpers build.lua and
# postprocess.py are installed in ~/.docx-reverse/engine, so a run folder holds only its own data and a short build.sh.
# DOCX_REVERSE_HOME replaces ~/.docx-reverse. Exit 3: a text font is not installed and --allow-missing-fonts was not given.
set -eu
allow=no
n=$#
while [ "$n" -gt 0 ]; do
  a=$1; shift; n=$((n - 1))
  if [ "$a" = "--allow-missing-fonts" ]; then allow=yes; else set -- "$@" "$a"; fi
done
in=${1:?usage: reverse.sh input.docx [out-dir] [--allow-missing-fonts]}
command -v pandoc >/dev/null 2>&1 || { echo "pandoc not found" >&2; exit 1; }
[ -f "$in" ] || { echo "no such file: $in" >&2; exit 1; }
home=${DOCX_REVERSE_HOME:-$HOME/.docx-reverse}
if [ -n "${2:-}" ]; then
  out=$2
else
  name=$(basename "$in" .docx)
  out=$home/runs/$name
  n=1
  while [ -e "$out" ]; do n=$((n + 1)); out=$home/runs/$name-$n; done
fi
if [ -e "$out" ] && [ -n "$(ls "$out" | grep -v -e '^run.json$' -e '^findings.json$' -e '^inventory-original.txt$' -e '^coverage.json$' -e '^fonts.json$' -e '^fonts.conf$')" ]; then
  echo "$out already holds files from an earlier run; choose a new directory" >&2
  exit 1
fi
here=$(cd "$(dirname "$0")" && pwd)
if missing=$(python3 "$here/inventory.py" --missing-fonts "$in"); then :; else
  echo "the text uses fonts that are not installed:" >&2
  echo "$missing" | sed 's/^/  /' >&2
  [ "$allow" = yes ] || { echo "stopping: install them, or run again with --allow-missing-fonts" >&2; exit 3; }
  echo "continuing with --allow-missing-fonts; renders here use substitutes" >&2
fi
mkdir -p "$out" "$home/engine"
for f in build.lua postprocess.py; do cmp -s "$here/$f" "$home/engine/$f" || cp "$here/$f" "$home/engine/$f"; done
cp "$in" "$out/reference.docx"
python3 "$here/inventory.py" "$in" > "$out/inventory-original.txt"
python3 "$here/extract_parts.py" "$in" "$out" >/dev/null
python3 "$here/add_pandoc_styles.py" "$out/reference.docx" "$out/extra-styles.xml" >/dev/null
(cd "$out" && pandoc -f docx+styles --lua-filter="$here/reverse.lua" --extract-media=. --wrap=none source.docx -t markdown-smart -o doc.md && rm source.docx)
cat > "$out/build.sh" <<'EOF'
#!/bin/sh
cd "$(dirname "$0")" && e=${DOCX_REVERSE_HOME:-$HOME/.docx-reverse}/engine &&
pandoc doc.md -f markdown-smart -o rebuilt.docx --reference-doc=reference.docx --lua-filter="$e/build.lua" && python3 "$e/postprocess.py" reference.docx rebuilt.docx table-widths.txt
EOF
echo "$out"
