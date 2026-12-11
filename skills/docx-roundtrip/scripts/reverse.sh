#!/bin/sh
# Usage: reverse.sh input.docx [out-dir] [--allow-missing-fonts]
# Without out-dir the run goes in ~/.docx-roundtrip/runs/<name> (a new -2, -3 folder when that one is taken). The shared helpers build.lua and
# postprocess.py are installed in ~/.docx-roundtrip/engine, so a run folder holds only its own data and a short build.sh.
# The root of the run folder gets only <name>.md (edit it) and, after build.sh, <name>.docx (the rebuilt file); layout.py lists where everything else goes.
# DOCX_ROUNDTRIP_HOME replaces ~/.docx-roundtrip. Exit 3: a text font is not installed and --allow-missing-fonts was not given.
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
home=${DOCX_ROUNDTRIP_HOME:-$HOME/.docx-roundtrip}
base=$(basename "$in")
name=${base%.*}
if [ -n "${2:-}" ]; then
  out=$2
else
  out=$home/runs/$name
  n=1
  while [ -e "$out" ]; do n=$((n + 1)); out=$home/runs/$name-$n; done
fi
# the rebuilt <name>.docx has the input's name, so it must never land on the input itself
if [ -e "$out/$name.docx" ] && [ "$out/$name.docx" -ef "$in" ]; then
  echo "$out is the folder of the input, and the rebuilt $name.docx would overwrite it; choose another directory" >&2
  exit 1
fi
# a folder from run.py init holds only the empty folders and the state files in check/; anything else is an earlier run
if [ -e "$out" ]; then
  stray=$(ls -A "$out" | grep -v -x -e template -e data -e check -e report || true)
  busy=$(find "$out/template" "$out/data" -type f 2>/dev/null | head -1)
  if [ -n "$stray" ] || [ -n "$busy" ]; then
    echo "$out already holds files from an earlier run; choose a new directory" >&2
    exit 1
  fi
fi
here=$(cd "$(dirname "$0")" && pwd)
if missing=$(python3 "$here/inventory.py" --missing-fonts "$in"); then :; else
  echo "the text uses fonts that are not installed:" >&2
  echo "$missing" | sed 's/^/  /' >&2
  [ "$allow" = yes ] || { echo "stopping: install them, or run again with --allow-missing-fonts" >&2; exit 3; }
  echo "continuing with --allow-missing-fonts; renders here use substitutes" >&2
fi
mkdir -p "$home/engine" "$out/template" "$out/data" "$out/check" "$out/report"
for f in build.lua postprocess.py; do cmp -s "$here/$f" "$home/engine/$f" || cp "$here/$f" "$home/engine/$f"; done
cp "$in" "$out/template/reference.docx"
python3 "$here/inventory.py" "$in" --out "$out" >/dev/null
python3 "$here/extract_parts.py" "$in" "$out" >/dev/null
python3 "$here/add_pandoc_styles.py" "$out/template/reference.docx" "$out/template/extra-styles.xml" >/dev/null
(cd "$out" && pandoc -f docx+styles --lua-filter="$here/reverse.lua" --extract-media=template --wrap=none data/source.docx -t markdown-smart -o "$name.md" && rm data/source.docx)
# the home used now is the default inside build.sh, so it runs from anywhere; DOCX_ROUNDTRIP_HOME still overrides it. build.sh sits in the root of the run folder and works from anywhere.
home_abs=$(cd "$home" && pwd)
sq() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }
md_q=$(sq "$name.md")
docx_q=$(sq "$name.docx")
cat > "$out/build.sh" <<EOF
#!/bin/sh
e=\${DOCX_ROUNDTRIP_HOME:-$home_abs}/engine; [ -f "\$e/build.lua" ] || { echo "build.sh: the shared engine is not in \$e; set DOCX_ROUNDTRIP_HOME to the folder that holds engine/" >&2; exit 1; }
cd "\$(dirname "\$0")" && pandoc $md_q -f markdown-smart -o $docx_q --reference-doc=template/reference.docx --lua-filter="\$e/build.lua" && python3 "\$e/postprocess.py" template/reference.docx $docx_q data/table-widths.txt
EOF
chmod +x "$out/build.sh"
echo "run folder: $out"
echo "  edit:    $out/$name.md"
echo "  rebuild: $out/build.sh"
echo "  open:    $out/$name.docx (written by build.sh)"
