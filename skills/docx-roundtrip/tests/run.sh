#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts
command -v pandoc >/dev/null 2>&1 || { echo "skip: pandoc is not installed"; exit 0; }
T=$(mktemp -d)
export DOCX_ROUNDTRIP_HOME=$T/home  # runs and the shared engine go here, never in the real ~/.docx-roundtrip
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

python3 "$here/make_fixture.py" "$T/f.docx"
python3 "$here/make_fixture.py" "$T/box.docx" --textbox
python3 "$here/make_fixture.py" "$T/font.docx" --missing-font
python3 "$here/make_fixture.py" "$T/shape.docx" --shape
python3 "$here/make_fixture.py" "$T/wps.docx" --wps-textbox

echo "== the good path =="
expect "reverse accepts a document whose text fonts are installed" 0 sh "$s/reverse.sh" "$T/f.docx" "$T/out"
expect "build runs" 0 sh "$T/out/build.sh"
expect "verify passes structure and fidelity" 0 python3 "$s/verify.py" "$T/f.docx" "$T/out" --no-render
expect "rebuilt XML parses and no cell has two tcPr" 0 python3 "$here/check_xml.py" "$T/out/f.docx"

python3 -c "import zipfile,sys;d=zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode();sys.exit('SPMK' in d or '>  <' not in d and 'with  two' not in d)" "$T/out/f.docx" && ok "a run of two spaces survives the round trip" || bad "a run of two spaces was folded into one"

python3 -c "import zipfile,sys,re;d=zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode();sys.exit(not re.search(r'<w:rStyle w:val=\"DF\d+\"\s*/><w:b/><w:bCs/></w:rPr><w:t xml:space=\"preserve\"> </w:t>', d))" "$T/out/f.docx" && ok "a space-only run keeps its run style and bold (its size sets the line height)" || bad "a space-only run lost its run style"

expect "the --missing-fonts flag works after the file name too (found by a cold-start test)" 0 python3 "$s/inventory.py" "$T/f.docx" --missing-fonts

echo "== the shared engine in the home folder =="
expect "reverse with no out-dir puts the run in the shared home" 0 sh "$s/reverse.sh" "$T/f.docx"
[ -d "$DOCX_ROUNDTRIP_HOME/runs/f" ] && ok "the run is in <home>/runs/<name>" || bad "no <home>/runs/f"
expect "a second run of the same file goes in a new folder" 0 sh "$s/reverse.sh" "$T/f.docx"
[ -d "$DOCX_ROUNDTRIP_HOME/runs/f-2" ] && ok "named <name>-2, so nothing is overwritten" || bad "no <home>/runs/f-2"
[ -f "$DOCX_ROUNDTRIP_HOME/engine/build.lua" ] && [ -f "$DOCX_ROUNDTRIP_HOME/engine/postprocess.py" ] && ok "build.lua and postprocess.py are installed once in <home>/engine" || bad "the engine is missing"
[ ! -e "$DOCX_ROUNDTRIP_HOME/runs/f/postprocess.py" ] && [ ! -e "$DOCX_ROUNDTRIP_HOME/runs/f/build.lua" ] && ok "a run folder holds no copy of the helpers" || bad "a run folder still carries the helpers"
[ "$(wc -l < "$DOCX_ROUNDTRIP_HOME/runs/f/build.sh")" -le 4 ] && ok "build.sh is a few lines" || bad "build.sh is longer than four lines"
expect "the short build.sh builds the run" 0 sh "$DOCX_ROUNDTRIP_HOME/runs/f/build.sh"
[ -x "$DOCX_ROUNDTRIP_HOME/runs/f/build.sh" ] && ok "build.sh is executable, so ./build.sh works" || bad "build.sh is not executable"
expect "build.sh finds the engine without the environment variable (the home is baked in)" 0 env -u DOCX_ROUNDTRIP_HOME sh "$DOCX_ROUNDTRIP_HOME/runs/f/build.sh"
env DOCX_ROUNDTRIP_HOME="$T/nowhere" sh "$DOCX_ROUNDTRIP_HOME/runs/f/build.sh" >"$T/noeng.out" 2>&1; code=$?
[ "$code" -ne 0 ] && grep -q "shared engine is not in" "$T/noeng.out" && ok "a missing engine gives a clear message, not a pandoc error" || bad "missing engine message is wrong (exit $code): $(cat "$T/noeng.out")"
expect "and the result is identical" 0 python3 "$s/identity.py" "$T/f.docx" "$DOCX_ROUNDTRIP_HOME/runs/f/f.docx"

echo "== the font decision =="
python3 "$s/fonts.py" suggest "$T/font.docx" > "$T/suggest.json"
python3 -c "import json,sys;m=json.load(open(sys.argv[1]))['missing'];sys.exit(not (len(m)==1 and m[0]['font']=='Zzz Missing Font' and m[0]['stand_in']))" "$T/suggest.json" && ok "suggest names the missing font and an installed stand-in" || bad "suggest is wrong: $(cat "$T/suggest.json")"
stand=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['missing'][0]['stand_in'])" "$T/suggest.json")
python3 "$s/run.py" init "$T/fo" --input font.docx >/dev/null
expect "apply substitute records the choice and writes the font config" 0 python3 "$s/fonts.py" apply "$T/fo" substitute "Zzz Missing Font=$stand"
python3 -c "import json,sys;r=json.load(open(sys.argv[1]+'/check/run.json'));f=open(sys.argv[1]+'/check/fonts.conf').read();sys.exit(not (r['font_decision']['choice']=='substitute' and 'Zzz Missing Font' in f and sys.argv[2] in f))" "$T/fo" "$stand" && ok "the decision is in run.json and the stand-in in fonts.conf" || bad "decision or fonts.conf is wrong"
expect "reverse goes on in a folder that already holds the font decision" 0 sh "$s/reverse.sh" "$T/font.docx" "$T/fo" --allow-missing-fonts
python3 "$s/run.py" init "$T/fo2" --input font.docx >/dev/null
expect "apply refuses a stand-in that is not installed" nonzero python3 "$s/fonts.py" apply "$T/fo2" substitute "Zzz Missing Font=Another Missing Font"
expect "apply continue records the choice without a font config" 0 python3 "$s/fonts.py" apply "$T/fo2" continue
[ ! -e "$T/fo2/check/fonts.conf" ] && ok "and writes no fonts.conf" || bad "continue wrote a fonts.conf"

echo "== the folder structure: two files at the root, everything else in a named folder =="
roots() { find "$1" -maxdepth 1 -type f -printf '%f\n' | sort | tr '\n' ' '; }
dirs() { find "$1" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort | tr '\n' ' '; }
[ "$(roots "$DOCX_ROUNDTRIP_HOME/runs/f")" = "build.sh f.docx f.md " ] && ok "the root of a run holds only f.md (edit), build.sh and f.docx (the rebuilt file)" || bad "root files are: $(roots "$DOCX_ROUNDTRIP_HOME/runs/f")"
[ "$(dirs "$DOCX_ROUNDTRIP_HOME/runs/f")" = "check data report template " ] && ok "and only the folders check, data, report and template" || bad "folders are: $(dirs "$DOCX_ROUNDTRIP_HOME/runs/f")"
python3 - "$s" "$DOCX_ROUNDTRIP_HOME/runs/f" <<'PY' && ok "build.sh, build.lua, reverse.lua and postprocess.py use the same paths as layout.py" || bad "a script and layout.py disagree about a path"
import os, re, sys
sys.path.insert(0, sys.argv[1])
import layout
run = sys.argv[2]
script = open(os.path.join(run, "build.sh")).read()
for name in ("reference.docx", "table-widths.txt"):
    assert layout.FILES[name] in script, (name, "build.sh")
src = {f: open(os.path.join(sys.argv[1], f)).read() for f in ("build.lua", "reverse.lua", "postprocess.py")}
for f in ("build.lua", "reverse.lua"):
    for p in re.findall(r'io\.open\("([^"]+)"\)', src[f]):
        assert p in layout.FILES.values(), (f, p)
for name, rel in (("table-cells.txt", "data/table-cells.txt"), ("table-props.json", "data/table-props.json"), ("original-flat.xml", "data/original-flat.xml"), ("raw-inlines.json", "data/raw-inlines.json")):
    assert layout.FILES[name] == rel, name
    assert os.path.basename(rel) in src["postprocess.py"] and '"data"' in src["postprocess.py"], name
assert 'template", "shapes"' in src["postprocess.py"] and layout.FILES["shapes"] == "template/shapes"
for name in ("reference.docx", "table-widths.txt", "table-cells.txt", "table-props.json", "empty-paragraphs.txt", "breaks.txt", "raw-inlines.json", "original-flat.xml", "extra-styles.xml"):
    assert os.path.exists(os.path.join(run, layout.FILES[name])), layout.FILES[name]
PY
mkdir "$T/own" && cp "$T/f.docx" "$T/own/f.docx"
expect "reverse refuses an out-dir where the rebuilt f.docx would overwrite the input" nonzero sh "$s/reverse.sh" "$T/own/f.docx" "$T/own"
cmp -s "$T/f.docx" "$T/own/f.docx" && ok "and the input is untouched" || bad "the input was changed"
cp "$T/f.docx" "$T/a b.docx"
expect "reverse handles a file name with a space" 0 sh "$s/reverse.sh" "$T/a b.docx" "$T/space-out"
[ "$(roots "$T/space-out")" = "a b.md build.sh " ] && ok "and names the root file after it" || bad "space root files: $(roots "$T/space-out")"
expect "build.sh builds it from anywhere" 0 sh -c "cd / && sh '$T/space-out/build.sh'"
[ "$(roots "$T/space-out")" = "a b.docx a b.md build.sh " ] && ok "and then the root is exactly a b.md and a b.docx" || bad "space root files: $(roots "$T/space-out")"
expect "reverse refuses a folder that already holds a run" nonzero sh "$s/reverse.sh" "$T/f.docx" "$T/space-out"

echo "== the HTML report =="
R=$T/rep
python3 "$s/run.py" init "$R" --input f.docx >/dev/null
python3 "$s/inventory.py" "$T/f.docx" --out "$R" >/dev/null
python3 "$s/coverage.py" "$T/f.docx" "$R" >/dev/null
sh "$s/reverse.sh" "$T/f.docx" "$R" >/dev/null 2>&1
sh "$R/build.sh" >/dev/null 2>&1
python3 "$s/verify.py" "$T/f.docx" "$R" --no-render >/dev/null 2>&1
python3 "$s/run.py" finding "$R" add verify-look low tables "<script>alert(1)</script>" >/dev/null
python3 "$s/run.py" finding "$R" resolve F1 fixed >/dev/null
for ph in setup fonts coverage reverse rebuild verify-structure; do python3 "$s/run.py" phase "$R" $ph done >/dev/null; done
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
grep -q "build.sh" "$R/report/report.html" && grep -q "<th>Gate</th>" "$R/report/report.html" && grep -q "Identity counts" "$R/report/report.html" && ok "it has the gate table, the identity counts and the build steps" || bad "a section is missing from report.html"
[ "$(roots "$R")" = "build.sh f.docx f.md " ] && [ "$(dirs "$R")" = "check data report template " ] && ok "after closing the run the root is still just f.md and f.docx, and no stray file is left (no .identity.json)" || bad "the closed run root has: $(roots "$R") / $(dirs "$R")"
grep -q "Files" "$R/report/report.html" && grep -q "the text to edit" "$R/report/report.html" && ok "the report lists the folders and says which file to edit" || bad "the report has no file tree"
! grep -q "<script" "$R/report/report.html" && grep -q "&lt;script&gt;alert(1)&lt;/script&gt;" "$R/report/report.html" && ok "text from the run is escaped and the page has no script" || bad "report.html has a raw script tag"

echo "== the identity gate: exact numbers, and a mutation must change them =="
python3 "$here/make_fixture.py" "$T/pic.docx" --picture
expect "reverse a document with a picture" 0 sh "$s/reverse.sh" "$T/pic.docx" "$T/pic-out"
expect "build the picture document" 0 sh "$T/pic-out/build.sh"
expect "identity: a document compared with itself is IDENTICAL" 0 python3 "$s/identity.py" "$T/f.docx" "$T/f.docx"
expect "identity: the rebuilt fixture is IDENTICAL (a space before a line break, a bookmark, a SEQ field, cell and run formats)" 0 python3 "$s/identity.py" "$T/f.docx" "$T/out/f.docx"
expect "identity: the rebuilt picture keeps its distances and alt text" 0 python3 "$s/identity.py" "$T/pic.docx" "$T/pic-out/pic.docx"
python3 "$s/verify.py" "$T/f.docx" "$T/out" --no-render >/dev/null 2>&1
python3 -c "import json,sys;g=json.load(open(sys.argv[1]));sys.exit(g['identity']['result']!='pass')" "$T/out/check/gates.json" && ok "verify.py records the identity gate" || bad "verify.py did not record a passing identity gate"
mutate() {  # mutate FILE OLD NEW OUT: replace OLD by NEW in document.xml of FILE, failing when OLD is not there
  python3 - "$@" <<'PY'
import sys, zipfile
src, old, new, out = sys.argv[1:5]
zin = zipfile.ZipFile(src)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename == "word/document.xml":
            text = data.decode("utf-8")
            if old not in text:
                sys.exit("not found: " + old)
            data = text.replace(old, new, 1).encode("utf-8")
        zout.writestr(item, data)
PY
}
mutate "$T/f.docx" "green end " "green end" "$T/m-space.docx" && expect "identity fails when a space before a line break is lost" nonzero python3 "$s/identity.py" "$T/m-space.docx" "$T/out/f.docx"
mutate "$T/f.docx" '<w:color w:val="00AA00"/>' '<w:color w:val="00AB00"/>' "$T/m-color.docx" && expect "identity fails on a one-step colour change" nonzero python3 "$s/identity.py" "$T/m-color.docx" "$T/out/f.docx"
mutate "$T/out/f.docx" 'SEQ Table' 'SEQ Figure' "$T/m-field.docx" && expect "identity fails when a field instruction changes" nonzero python3 "$s/identity.py" "$T/f.docx" "$T/m-field.docx"
mutate "$T/out/f.docx" 'w:name="mark_one"' 'w:name="mark_two"' "$T/m-mark.docx" && expect "identity fails when a bookmark is renamed" nonzero python3 "$s/identity.py" "$T/f.docx" "$T/m-mark.docx"
mutate "$T/out/f.docx" '<w:tcW w:w="3000"' '<w:tcW w:w="3001"' "$T/m-cell.docx" && expect "identity fails when a cell is one twip wider" nonzero python3 "$s/identity.py" "$T/f.docx" "$T/m-cell.docx"
mutate "$T/pic-out/pic.docx" 'distL="0"' 'distL="114300"' "$T/m-dist.docx" && expect "identity fails when a picture's distance changes (the real shift found on a cover page)" nonzero python3 "$s/identity.py" "$T/pic.docx" "$T/m-dist.docx"
mutate "$T/pic-out/pic.docx" 'a small test picture' 'x' "$T/m-alt.docx" && expect "identity fails when the alt text is lost" nonzero python3 "$s/identity.py" "$T/pic.docx" "$T/m-alt.docx"
mutate "$T/f.docx" '<w:pgMar w:top="1000"' '<w:pgMar w:top="1001"' "$T/m-margin.docx" && expect "identity fails when a page margin moves" nonzero python3 "$s/identity.py" "$T/m-margin.docx" "$T/out/f.docx"

echo "== how many percent is the same =="
pct() { python3 "$s/identity.py" "$@" | sed -n 's/^overall  *\([0-9.]*\)%.*/\1/p'; }
[ "$(pct "$T/f.docx" "$T/f.docx")" = "100.00" ] && ok "a document compared with itself is 100.00% the same" || bad "self-compare is not 100.00%"
[ "$(pct "$T/f.docx" "$T/out/f.docx")" = "100.00" ] && ok "the rebuilt fixture is 100.00% the same" || bad "the rebuilt fixture is not 100.00%: $(pct "$T/f.docx" "$T/out/f.docx")"
for m in color margin space cell field mark; do
  [ -f "$T/m-$m.docx" ] || continue
  case $m in color|margin|space) a="$T/m-$m.docx"; b="$T/out/f.docx" ;; *) a="$T/f.docx"; b="$T/m-$m.docx" ;; esac
  p=$(pct "$a" "$b")
  python3 -c "import sys;v=float(sys.argv[1]);sys.exit(not 0 < v < 100)" "$p" && ok "a one-thing mutation ($m) reads $p%, below 100 and above 0" || bad "mutation $m reads '$p%'"
  python3 "$s/identity.py" "$a" "$b" | grep -q "^overall    100.00%" && bad "mutation $m still reads 100.00% the same" || ok "and $m is never rounded up to 100.00%"
done
if command -v soffice >/dev/null 2>&1 && command -v magick >/dev/null 2>&1 && command -v pdftocairo >/dev/null 2>&1; then
  mutate "$T/f.docx" '<w:color w:val="00AA00"/>' '<w:color w:val="FF0000"/>' "$T/m-red.docx"
  sh "$s/render.sh" "$T/f.docx" "$T/m-red.docx" "$T/px" 1 1 >/dev/null 2>&1
  python3 "$s/pixels.py" "$T/px/o/original.pdf" "$T/px/o/original.pdf" > "$T/px-same.json" 2>/dev/null
  python3 "$s/pixels.py" "$T/px/o/original.pdf" "$T/px/r/rebuilt.pdf" > "$T/px-diff.json" 2>/dev/null
  python3 -c "import json,sys;a=json.load(open(sys.argv[1]));b=json.load(open(sys.argv[2]));sys.exit(not (a['visible_pct']==100.0 and a['strict_pct']==100.0 and b['visible_pct']<100.0 and b['ink_pixels']>0))" "$T/px-same.json" "$T/px-diff.json" && ok "pixels.py: the same pages read 100.00% and a green-to-red change reads below it, over inked pixels only" || bad "pixels.py numbers are wrong: $(cat "$T/px-same.json" "$T/px-diff.json")"
fi

echo "== mistake: skipping the post-processing (page break, background, rows, shading were lost) =="
( cd "$T/out" && pandoc f.md -f markdown -o "$T/noprocess.docx" --reference-doc=template/reference.docx --lua-filter="$DOCX_ROUNDTRIP_HOME/engine/build.lua" )
expect "the structure compare fails without postprocess.py" nonzero python3 "$s/inventory.py" "$T/f.docx" "$T/noprocess.docx"

echo "== mistake: a plain Pandoc build with no reference document or filters =="
pandoc "$T/out/f.md" -o "$T/plain.docx"
expect "the structure compare fails on a plain build" nonzero python3 "$s/inventory.py" "$T/f.docx" "$T/plain.docx"
expect "the fidelity check fails on a plain build" nonzero python3 "$s/fidelity.py" "$T/f.docx" "$T/plain.docx"

echo "== mistake: formatting dropped from one paragraph =="
python3 "$here/drop_alignment.py" "$T/out/f.docx" "$T/lost.docx"
expect "the fidelity check fails when an alignment is lost" nonzero python3 "$s/fidelity.py" "$T/f.docx" "$T/lost.docx"
python3 "$s/fidelity.py" "$T/f.docx" "$T/lost.docx" 2>/dev/null | grep -q "jc" && ok "and the report names the property" || bad "the report does not name the property"

echo "== mistake: a property nothing keeps (text box) =="
expect "the coverage ledger still flags a VML-only text box" 1 python3 "$s/coverage.py" "$T/box.docx"
expect "and accepts it when told to" 0 python3 "$s/coverage.py" "$T/box.docx" --accept "text boxes,legacy pictures and shapes"
expect "and a document without one passes" 0 python3 "$s/coverage.py" "$T/f.docx"

echo "== mistake: a floating shape without text was dropped (lines beside form fields) =="
expect "the coverage ledger carries a floating shape without text" 0 python3 "$s/coverage.py" "$T/shape.docx"
expect "reverse and build keep it" 0 sh -c "sh '$s/reverse.sh' '$T/shape.docx' '$T/shape-out' && sh '$T/shape-out/build.sh'"
python3 -c "import zipfile,sys;d=zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode();sys.exit(not ('<wp:anchor' in d and 'xmlns:mc=' in d and 'SHAPE' not in d))" "$T/shape-out/shape.docx" && ok "and the rebuilt file holds the anchored shape" || bad "the rebuilt file lost the anchored shape"
expect "rebuilt XML with the shape parses" 0 python3 "$here/check_xml.py" "$T/shape-out/shape.docx"

echo "== mistake: a Word text box was unhandled, so its answer boxes could not be filled =="
expect "the coverage ledger carries a wps text box with its VML fallback" 0 python3 "$s/coverage.py" "$T/wps.docx"
expect "reverse and build keep it" 0 sh -c "sh '$s/reverse.sh' '$T/wps.docx' '$T/wps-out' && sh '$T/wps-out/build.sh'"
sed -n '/<!-- TEXTBOX 1 -->/,/<!-- \/TEXTBOX 1 -->/p' "$T/wps-out/wps.md" | grep -q "boxed one" && ok "the box text is editable in doc.md between TEXTBOX markers" || bad "the box text is not in doc.md"
grep -qF 'Label one:`<w:r><w:tab/></w:r>`{=openxml}\_' "$T/wps-out/wps.md" && ok "a tab comes back with no padding spaces" || bad "a tab came back with padding spaces or was lost"
expect "the fidelity check passes on the box paragraphs" 0 python3 "$s/fidelity.py" "$T/wps.docx" "$T/wps-out/wps.docx"
python3 -c "import zipfile,sys,re;d=zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode();sys.exit(not (d.count('<w:txbxContent')==2 and d.count('boxed one')==2 and d.count('w:textDirection')==2 and not re.search('TXBX|SHPMK|SHAPE ',d)))" "$T/wps-out/wps.docx" && ok "and both copies (Choice, Fallback) hold the text and its textDirection, with no markers left" || bad "the text box content was not put back in both copies"
python3 -c "import base64,sys;open(sys.argv[1],'wb').write(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='))" "$T/wps-out/dot.png"
sed -i 's/boxed one/edited box/; /<!-- \/TEXTBOX 1 -->/i ![](dot.png){width=1in}\n' "$T/wps-out/wps.md"
sh "$T/wps-out/build.sh" >/dev/null 2>&1
python3 -c "import zipfile,sys,re;d=zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode();b=re.findall(r'<w:txbxContent>.*?</w:txbxContent>',d,re.S);ids=re.findall(r'<wp:docPr [^>]*?id=\"(\d+)',d);sys.exit(not (len(b)==2 and all('edited box' in x and '<wp:inline' in x for x in b) and len(ids)==len(set(ids))))" "$T/wps-out/wps.docx" && ok "an edit and a picture added in doc.md land inside both copies of the box, with unique picture ids" || bad "an edit or picture in the box did not reach both copies"
expect "rebuilt XML with the edited box parses" 0 python3 "$here/check_xml.py" "$T/wps-out/wps.docx"

echo "== mistake: working before checking the fonts =="
expect "reverse refuses a missing text font" 3 sh "$s/reverse.sh" "$T/font.docx" "$T/font-out"
[ ! -e "$T/font-out" ] && ok "and creates nothing" || bad "and still created the folder"
cp "$T/font.docx" "$T/a b.docx"
expect "reverse handles a file name with a space and the flag first (found on 'Assignment 2.docx')" 0 sh "$s/reverse.sh" --allow-missing-fonts "$T/a b.docx" "$T/a b-out"
if command -v soffice >/dev/null 2>&1 && command -v magick >/dev/null 2>&1; then
  expect "render works in a folder with a space in its path" 0 sh "$s/render.sh" "$T/f.docx" "$T/out/f.docx" "$T/sp ace/render" 1 1
  [ -f "$T/sp ace/render/r/rebuilt.pdf" ] && ok "and writes the rebuilt PDF" || bad "the rebuilt PDF is missing"
fi
expect "reverse goes on with --allow-missing-fonts" 0 sh "$s/reverse.sh" "$T/font.docx" "$T/font-out2" --allow-missing-fonts

echo "== mistake: calling a run complete without proof =="
python3 "$here/check_run.py" "$s" "$T" > "$T/run-results.txt" 2>"$T/run-errors.txt" || bad "check_run.py crashed: $(tail -1 "$T/run-errors.txt")"
cat "$T/run-results.txt"
pass=$((pass + $(grep -c '^PASS' "$T/run-results.txt")))
fail=$((fail + $(grep -c '^FAIL' "$T/run-results.txt")))

echo
echo "temporary folder: $T"
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
