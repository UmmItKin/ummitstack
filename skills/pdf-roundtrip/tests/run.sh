#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts
for t in typst pdftohtml pdftocairo pdftoppm magick; do
  command -v "$t" >/dev/null 2>&1 || { echo "skip: $t is not installed (run sh scripts/setup.sh)"; exit 0; }
done
T=$(mktemp -d)
export PDF_ROUNDTRIP_HOME=$T/home  # runs and the shared engine go here, never in the real ~/.pdf-roundtrip
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
expect() {
  name=$1
  want=$2
  shift 2
  "$@" >/dev/null 2>&1
  got=$?
  if [ "$want" = nonzero ]; then
    [ "$got" -ne 0 ] && ok "$name" || bad "$name (exit $got, wanted a failure)"
  else
    [ "$got" -eq "$want" ] && ok "$name" || bad "$name (exit $got, wanted $want)"
  fi
}

python3 "$here/make_fixture.py" "$T/f.pdf"
python3 "$here/make_fixture.py" "$T/scan.pdf" --scan
python3 "$here/make_fixture.py" "$T/curve.pdf" --curve
python3 "$here/make_fixture.py" "$T/link.pdf" --link

echo "== the good path =="
expect "reverse accepts a text PDF whose fonts are installed" 0 python3 "$s/reverse.py" "$T/f.pdf" "$T/out"
expect "build.sh rebuilds it" 0 sh "$T/out/build.sh"
expect "verify passes all gates" 0 python3 "$s/verify.py" "$T/f.pdf" "$T/out"

echo "== mistake: calling it the same from the text alone =="
for kind in size word move shape spacing; do
  python3 "$here/mutate.py" "$T/out/template/doc.typ" "$T/m-$kind.typ" "$kind"
  typst compile "$T/m-$kind.typ" "$T/m-$kind.pdf" >/dev/null 2>&1
  expect "fidelity fails when $kind is wrong" nonzero python3 "$s/fidelity.py" "$T/f.pdf" "$T/m-$kind.pdf"
  expect "identity fails when $kind is wrong" nonzero python3 "$s/identity.py" "$T/f.pdf" "$T/m-$kind.pdf"
done
pct() { python3 "$s/identity.py" "$@" | sed -n 's/^overall  *\([0-9.]*\)%.*/\1/p'; }
[ "$(pct "$T/f.pdf" "$T/f.pdf")" = "100.00" ] && ok "a PDF compared with itself is 100.00% the same" || bad "self-compare is not 100.00%"
for kind in size word move shape spacing; do
  p=$(pct "$T/f.pdf" "$T/m-$kind.pdf")
  python3 -c "import sys;v=float(sys.argv[1]);sys.exit(not 0 < v < 100)" "$p" && ok "mutation $kind reads $p% the same, below 100 and above 0" || bad "mutation $kind reads '$p%'"
done
python3 "$s/pixels.py" "$T/f.pdf" "$T/f.pdf" > "$T/px-same.json"
python3 "$s/pixels.py" "$T/f.pdf" "$T/m-move.pdf" > "$T/px-move.json"
python3 -c "import json,sys;a=json.load(open(sys.argv[1]));b=json.load(open(sys.argv[2]));sys.exit(not (a['visible_pct']==100.0 and a['strict_pct']==100.0 and b['visible_pct']<100.0 and b['ink_pixels']>0 and b['all_pixels_pct']>b['visible_pct']))" "$T/px-same.json" "$T/px-move.json" && ok "pixels.py: the same pages read 100.00%, a moved line reads below it, and white paper is left out of the figure" || bad "pixels.py numbers are wrong: $(cat "$T/px-same.json" "$T/px-move.json")"
expect "identity: a PDF compared with itself is IDENTICAL" 0 python3 "$s/identity.py" "$T/f.pdf" "$T/f.pdf"
expect "identity: the rebuilt fixture is IDENTICAL (exact edges, shapes drawn through the probe map)" 0 python3 "$s/identity.py" "$T/f.pdf" "$T/out/f.pdf"
python3 "$s/verify.py" "$T/f.pdf" "$T/out" >/dev/null 2>&1
python3 -c "import json,sys;g=json.load(open(sys.argv[1]));sys.exit(g['identity']['result']!='pass')" "$T/out/check/gates.json" && ok "verify.py records the identity gate" || bad "verify.py did not record a passing identity gate"
python3 -c "import json,sys;g=json.load(open(sys.argv[1]));sys.exit(not (g['identity']['detail'].startswith('100.00% the same') and 'inked pixels the same' in g['look']['detail'] and 'pixels' in g['look']))" "$T/out/check/gates.json" && ok "and the gates carry the percentages (structure and look)" || bad "the gate details have no percentages: $(python3 -c "import json,sys;g=json.load(open(sys.argv[1]));print(g['identity']['detail'],'|',g['look']['detail'])" "$T/out/check/gates.json")"

echo "== mistake: a plain rebuild with no layout (text only) =="
pdftotext "$T/f.pdf" "$T/plain.txt"
printf '#set page(paper: "a4")\n#raw(read("plain.txt"))\n' > "$T/plain.typ"
typst compile "$T/plain.typ" "$T/plain.pdf" >/dev/null 2>&1
expect "fidelity fails on a text-only rebuild" nonzero python3 "$s/fidelity.py" "$T/f.pdf" "$T/plain.pdf"

echo "== mistake: starting before checking the input =="
expect "recon writes recon.json for a text PDF" 0 python3 "$s/recon.py" "$T/f.pdf" "$T/recon-ok"
expect "recon stops on a PDF with no text layer" 2 python3 "$s/recon.py" "$T/scan.pdf" "$T/recon-scan"
expect "reverse refuses a PDF with no text layer" 2 python3 "$s/reverse.py" "$T/scan.pdf" "$T/scan-out"
mkdir "$T/bin" && printf '#!/bin/sh\necho "Fake Stand In"\n' > "$T/bin/fc-match" && chmod +x "$T/bin/fc-match"
expect "reverse refuses a font that is not installed" 3 env PATH="$T/bin:$PATH" python3 "$s/reverse.py" "$T/f.pdf" "$T/font-out"
expect "and goes on with --allow-substitute-fonts" 0 env PATH="$T/bin:$PATH" python3 "$s/reverse.py" "$T/f.pdf" "$T/font-out2" --allow-substitute-fonts
expect "and verify reports the stand-in font in the fonts gate" 0 sh -c "env PATH=\"$T/bin:\$PATH\" python3 $s/verify.py $T/f.pdf $T/font-out2 --no-render | grep -q stand-in"

echo "== mistake: ignoring what is not redrawn (curves, pictures) =="
expect "reverse notes the curve and verify fails" nonzero python3 "$s/verify.py" "$T/curve.pdf" "$T/out" --no-render
python3 "$s/reverse.py" "$T/curve.pdf" "$T/curve-out" >/dev/null 2>&1
expect "and verify passes the structure gate when it is accepted" 0 python3 "$s/verify.py" "$T/curve.pdf" "$T/curve-out" --no-render --accept-unsupported

echo "== mistake: losing links without saying so =="
python3 "$s/reverse.py" "$T/link.pdf" "$T/link-out" >/dev/null 2>&1
expect "verify fails when the original has a link" nonzero python3 "$s/verify.py" "$T/link.pdf" "$T/link-out" --no-render
expect "and passes when the loss is accepted" 0 python3 "$s/verify.py" "$T/link.pdf" "$T/link-out" --no-render --accept-unsupported

echo "== doc.md is the edit surface =="
cp "$T/out/template/doc.typ" "$T/doc.typ.first"
cp "$T/out/f.md" "$T/doc.md.orig"
expect "an unedited doc.md rebuilds the same doc.typ" 0 sh -c "sh '$T/out/build.sh' && cmp '$T/out/template/doc.typ' '$T/doc.typ.first'"
grep -q "^Second page text, plain and short\.$" "$T/out/f.md" && ok "doc.md holds one line per run, such as the second page's sentence" || bad "the sentence is not a line of doc.md"
sed -i 's/^Second page text, plain and short\.$/Second page text, now edited./' "$T/out/f.md"
expect "an edited line rebuilds" 0 sh "$T/out/build.sh"
pdftotext "$T/out/f.pdf" - | grep -q "now edited" && ok "and the new text is in the PDF" || bad "the edit did not reach the PDF"
expect "identity reports the edit as a difference" nonzero python3 "$s/identity.py" "$T/f.pdf" "$T/out/f.pdf"
cp "$T/doc.md.orig" "$T/out/f.md"
sed -i '3d' "$T/out/f.md"
expect "a deleted line is refused, so no line lands on the wrong run" nonzero sh "$T/out/build.sh"
cp "$T/doc.md.orig" "$T/out/f.md"
expect "restoring doc.md restores the build" 0 sh "$T/out/build.sh"
expect "and the result is identical again" 0 python3 "$s/identity.py" "$T/f.pdf" "$T/out/f.pdf"

echo "== the shared engine in the home folder =="
expect "reverse with no out-dir puts the run in the shared home" 0 python3 "$s/reverse.py" "$T/f.pdf"
[ -d "$PDF_ROUNDTRIP_HOME/runs/f" ] && ok "the run is in <home>/runs/<name>" || bad "no <home>/runs/f"
expect "a second run of the same file goes in a new folder" 0 python3 "$s/reverse.py" "$T/f.pdf"
[ -d "$PDF_ROUNDTRIP_HOME/runs/f-2" ] && ok "named <name>-2, so nothing is overwritten" || bad "no <home>/runs/f-2"
[ -f "$PDF_ROUNDTRIP_HOME/engine/typ_build.py" ] && ok "typ_build.py is installed once in <home>/engine" || bad "the engine is missing"
[ ! -e "$PDF_ROUNDTRIP_HOME/runs/f/typ_build.py" ] && ok "a run folder holds no copy of the helper" || bad "a run folder carries the helper"
[ "$(wc -l < "$PDF_ROUNDTRIP_HOME/runs/f/build.sh")" -le 4 ] && ok "build.sh is a few lines" || bad "build.sh is longer than four lines"
expect "reverse refuses a folder that already holds a run" nonzero python3 "$s/reverse.py" "$T/f.pdf" "$PDF_ROUNDTRIP_HOME/runs/f"
expect "the short build.sh builds the run" 0 sh "$PDF_ROUNDTRIP_HOME/runs/f/build.sh"
[ -x "$PDF_ROUNDTRIP_HOME/runs/f/build.sh" ] && ok "build.sh is executable, so ./build.sh works" || bad "build.sh is not executable"
expect "build.sh finds the engine without the environment variable (the home is baked in)" 0 env -u PDF_ROUNDTRIP_HOME sh "$PDF_ROUNDTRIP_HOME/runs/f/build.sh"
env PDF_ROUNDTRIP_HOME="$T/nowhere" sh "$PDF_ROUNDTRIP_HOME/runs/f/build.sh" >"$T/noeng.out" 2>&1; code=$?
[ "$code" -ne 0 ] && grep -q "shared engine is not in" "$T/noeng.out" && ok "a missing engine gives a clear message" || bad "missing engine message is wrong (exit $code): $(cat "$T/noeng.out")"
expect "and the result is identical" 0 python3 "$s/identity.py" "$T/f.pdf" "$PDF_ROUNDTRIP_HOME/runs/f/f.pdf"

echo "== the folder structure: two files at the root, everything else in a named folder =="
roots() { find "$1" -maxdepth 1 -type f -printf '%f\n' | sort | tr '\n' ' '; }
dirs() { find "$1" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort | tr '\n' ' '; }
[ "$(roots "$PDF_ROUNDTRIP_HOME/runs/f")" = "build.sh f.md f.pdf " ] && ok "the root of a run holds only f.md (edit), build.sh and f.pdf (the rebuilt file)" || bad "root files are: $(roots "$PDF_ROUNDTRIP_HOME/runs/f")"
[ "$(dirs "$PDF_ROUNDTRIP_HOME/runs/f")" = "check report template " ] && ok "and only the folders check, report and template" || bad "folders are: $(dirs "$PDF_ROUNDTRIP_HOME/runs/f")"
python3 - "$s" "$PDF_ROUNDTRIP_HOME/runs/f" <<'PY' && ok "build.sh uses the same paths as layout.py (template/layout.json, template/adjust.json, template/doc.typ)" || bad "build.sh and layout.py disagree"
import os, sys
sys.path.insert(0, sys.argv[1])
import layout
run = sys.argv[2]
script = open(os.path.join(run, "build.sh")).read()
for name in ("layout.json", "adjust.json", "doc.typ"):
    rel = layout.FILES[name]
    assert rel in script, (name, rel)
    assert os.path.exists(os.path.join(run, rel)), rel
PY
mkdir "$T/own" && cp "$T/f.pdf" "$T/own/f.pdf"
expect "reverse refuses an out-dir where the rebuilt f.pdf would overwrite the input" nonzero python3 "$s/reverse.py" "$T/own/f.pdf" "$T/own"
cmp -s "$T/f.pdf" "$T/own/f.pdf" && ok "and the input is untouched" || bad "the input was changed"
cp "$T/f.pdf" "$T/a b.pdf"
expect "reverse handles a file name with a space" 0 python3 "$s/reverse.py" "$T/a b.pdf" "$T/space-out"
[ "$(roots "$T/space-out")" = "a b.md a b.pdf build.sh " ] && ok "and names the two root files after it" || bad "space root files: $(roots "$T/space-out")"
expect "build.sh builds it from anywhere" 0 sh -c "cd / && sh '$T/space-out/build.sh'"
expect "reverse refuses a folder that already holds a run" nonzero python3 "$s/reverse.py" "$T/f.pdf" "$T/space-out"

echo "== the font decision =="
python3 "$s/run.py" init "$T/fo" --input f.pdf >/dev/null
PATH="$T/bin:$PATH" python3 "$s/fonts.py" suggest "$T/f.pdf" > "$T/suggest.json"
python3 -c "import json,sys;m=json.load(open(sys.argv[1]))['missing'];sys.exit(not (len(m)>=1 and all(x['stand_in'] for x in m)))" "$T/suggest.json" && ok "suggest names a stand-in that Typst can find for each missing font" || bad "suggest is wrong: $(cat "$T/suggest.json")"
pair=$(python3 -c "import json,sys;x=json.load(open(sys.argv[1]))['missing'][0];print(x['font']+'='+x['stand_in'])" "$T/suggest.json")  # one font in the fixture; kept as one argument because family names have spaces
expect "reverse stops on a missing font when no decision is recorded" 3 env PATH="$T/bin:$PATH" python3 "$s/reverse.py" "$T/f.pdf" "$T/fo-none"
expect "apply substitute records the choice" 0 env PATH="$T/bin:$PATH" python3 "$s/fonts.py" apply "$T/fo" substitute "$pair"
python3 -c "import json,sys;r=json.load(open(sys.argv[1]+'/check/run.json'));f=json.load(open(sys.argv[1]+'/check/fonts.json'));sys.exit(not (r['font_decision']['choice']=='substitute' and f['stand_ins']))" "$T/fo" && ok "the decision is in run.json and the stand-ins in fonts.json" || bad "decision or fonts.json is wrong"
expect "reverse goes on in a folder that already holds the font decision" 0 env PATH="$T/bin:$PATH" python3 "$s/reverse.py" "$T/f.pdf" "$T/fo"
python3 "$s/run.py" init "$T/fo2" --input f.pdf >/dev/null
expect "apply refuses a stand-in that Typst cannot find" nonzero python3 "$s/fonts.py" apply "$T/fo2" substitute "Some Font=Another Missing Font"
expect "apply continue records the choice" 0 python3 "$s/fonts.py" apply "$T/fo2" continue

echo "== the HTML report =="
R=$T/rep
python3 "$s/run.py" init "$R" --input f.pdf >/dev/null
python3 "$s/pdfinfo.py" "$T/f.pdf" --out "$R" >/dev/null
python3 "$s/recon.py" "$T/f.pdf" "$R" >/dev/null 2>&1
python3 "$s/reverse.py" "$T/f.pdf" "$R" >/dev/null 2>&1
python3 "$s/verify.py" "$T/f.pdf" "$R" --no-render >/dev/null 2>&1
python3 "$s/run.py" finding "$R" add verify-look low text "<script>alert(1)</script>" >/dev/null
python3 "$s/run.py" finding "$R" resolve F1 fixed >/dev/null
for ph in setup fonts recon extract rebuild verify-structure; do python3 "$s/run.py" phase "$R" $ph done >/dev/null; done
python3 "$s/run.py" phase "$R" verify-look skipped "no renderer in this test" >/dev/null
python3 "$s/run.py" phase "$R" fix skipped "nothing to fix" >/dev/null
python3 "$s/run.py" gates "$R" >/dev/null
expect "report_html refuses a run that is not closed" nonzero python3 "$s/report_html.py" "$R"
expect "run.py report closes the run" 0 python3 "$s/run.py" report "$R"
expect "a closed run without report.html does not validate" nonzero python3 "$s/run.py" validate "$R"
expect "report_html writes report.html for the closed run" 0 python3 "$s/report_html.py" "$R"
expect "and then the run validates" 0 python3 "$s/run.py" validate "$R"
grep -q "How much is the same" "$R/report/report.html" && grep -q "100.00%" "$R/report/report.html" && ok "the report opens with how much is the same, in percent" || bad "the report has no percentage section"
grep -q "Every count is 0, but the look gate did not pass" "$R/report/report.html" && ok "the report states the identity verdict and that the look was not checked" || bad "the report has the wrong verdict: $(grep -o 'class="banner[^<]*' "$R/report/report.html")"
grep -q "<th>Gate</th>" "$R/report/report.html" && grep -q "Identity counts" "$R/report/report.html" && grep -q "build.sh" "$R/report/report.html" && ok "it has the gate table, the identity counts and the build steps" || bad "a section is missing from report.html"
[ "$(roots "$R")" = "build.sh f.md f.pdf " ] && [ "$(dirs "$R")" = "check report template " ] && ok "after closing the run the root is still just f.md and f.pdf, and no stray file is left (no .identity.json)" || bad "the closed run root has: $(roots "$R") / $(dirs "$R")"
grep -q "Files" "$R/report/report.html" && grep -q "the text to edit" "$R/report/report.html" && ok "the report lists the folders and says which file to edit" || bad "the report has no file tree"
! grep -q "<script" "$R/report/report.html" && grep -q "&lt;script&gt;alert(1)&lt;/script&gt;" "$R/report/report.html" && ok "text from the run is escaped and the page has no script" || bad "report.html has a raw script tag"

echo "== mistake: calling a run complete without proof =="
python3 "$here/check_run.py" "$s" "$T" > "$T/run-results.txt" 2>"$T/run-errors.txt" || bad "check_run.py crashed: $(tail -1 "$T/run-errors.txt")"
python3 "$here/check_random.py" "$s" "$T" >> "$T/run-results.txt" 2>>"$T/run-errors.txt" || bad "check_random.py crashed: $(tail -1 "$T/run-errors.txt")"
cat "$T/run-results.txt"
pass=$((pass + $(grep -c '^PASS' "$T/run-results.txt")))
fail=$((fail + $(grep -c '^FAIL' "$T/run-results.txt")))

echo
echo "temporary folder: $T"
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
