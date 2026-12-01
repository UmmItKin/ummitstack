#!/bin/sh
# Usage: sh tests/drive.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/drive-upload.sh
T=$(mktemp -d)
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
mkdir -p "$T/bin" "$T/nobin" "$T/nopy"
for tool in sh python3 basename stat sha1sum sleep cat; do ln -s "$(command -v $tool)" "$T/bin/$tool"; done
ln -s "$(command -v sh)" "$T/nobin/sh"
for tool in sh cat stat; do ln -s "$(command -v $tool)" "$T/nopy/$tool"; done
cat > "$T/bin/proton" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$FAKE_LOG"
case "$1 $2 $3" in
  "drive items upload") exit "${FAKE_UPLOAD_RC:-0}" ;;
  "drive items get") [ -n "${FAKE_GET_JSON:-}" ] && cat "$FAKE_GET_JSON"; exit "${FAKE_GET_RC:-0}" ;;
esac
SH
chmod +x "$T/bin/proton"
cp "$T/bin/proton" "$T/nopy/proton"
src=$T/report.txt
printf 'a report\n' > "$src"
size=$(stat -c %s "$src")
sha=$(sha1sum "$src"); sha=${sha%% *}
enc=$((size + 84))
printf '{"name":"report.txt","type":"file","size_bytes":%s,"original_size_bytes":%s,"sha1":"%s"}\n' "$enc" "$size" "$sha" > "$T/good.json"
printf '{"name":"report.txt","type":"file","size_bytes":%s,"original_size_bytes":%s}\n' "$enc" "$size" > "$T/nosha.json"
printf '{"name":"report.txt","type":"file","size_bytes":%s,"original_size_bytes":%s,"sha1":"%s"}\n' "$enc" "$((size + 1))" "$sha" > "$T/wrongsize.json"
printf '{"name":"report.txt","type":"file","size_bytes":%s,"original_size_bytes":%s}\n' "$size" "$((size + 1))" > "$T/wrongsize_nosha.json"
printf '{"name":"report.txt","type":"file","size_bytes":%s,"original_size_bytes":%s,"sha1":"0000000000000000000000000000000000000000"}\n' "$enc" "$size" > "$T/wrongsha.json"
printf '{"name":"report.txt","type":"file","size_bytes":%s,"sha1":"%s"}\n' "$enc" "$sha" > "$T/shaonly.json"
printf '{"name":"report.txt","type":"file","size_bytes":%s}\n' "$size" > "$T/nosize.json"
r() { p=$1; shift; rm -f "$T/log" "$T/out" "$T/err"; env PATH="$p" FAKE_LOG="$T/log" FAKE_GET_JSON="${FAKE_GET_JSON:-}" FAKE_GET_RC="${FAKE_GET_RC:-0}" FAKE_UPLOAD_RC="${FAKE_UPLOAD_RC:-0}" sh "$s" "$@" >"$T/out" 2>"$T/err"; }
ran() { [ -f "$T/log" ] && echo yes || echo no; }
refused_clean() {
  code=$1; name=$2
  [ "$code" -eq 1 ] && [ "$(ran)" = no ] && ok "$name: exit 1 and proton never ran" || bad "$name: exit $code, proton ran: $(ran)"
}

FAKE_GET_JSON=$T/good.json r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 0 ] && grep -qF "uploaded and verified: /Documents/report.txt, $size bytes, sha1 matches" "$T/out" && ok "an upload that arrives with the right size and sha1 passes" || bad "a good upload failed (exit $code): $(cat "$T/out" "$T/err")"
grep -qF "drive items upload $src /Documents --if-exists replace --output json --no-input" "$T/log" && ok "the upload replaces a file of that name, so the old version stays as a revision" || bad "the upload command is wrong: $(cat "$T/log")"
grep -qF "drive items get /Documents/report.txt --output json --no-input" "$T/log" && ok "the file is read back at its path" || bad "the read-back command is wrong: $(cat "$T/log")"

FAKE_GET_JSON=$T/good.json r "$T/bin" "$src" /; code=$?
[ "$code" -eq 0 ] && grep -qF "get /report.txt" "$T/log" && ok "a file uploaded into / is checked at /NAME" || bad "a root upload is wrong (exit $code)"

FAKE_GET_JSON=$T/nosha.json r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 0 ] && grep -qF "verified by plain size" "$T/out" && ok "a CLI that reports no sha1 still passes on the plain size alone" || bad "no sha1 was not handled (exit $code)"

FAKE_GET_JSON=$T/shaonly.json r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 0 ] && grep -qF "sha1 matches" "$T/out" && ok "a sha1 alone is enough, even when the plain size is absent" || bad "a sha1-only answer failed (exit $code): $(cat "$T/err")"

FAKE_GET_JSON=$T/good.json r "$T/bin" --profile work "$src" /Documents; code=$?
[ "$code" -eq 0 ] && [ "$(grep -c -- "--profile work" "$T/log")" -eq 2 ] && ok "the profile goes to both the upload and the read-back" || bad "the profile was not passed to both (exit $code): $(cat "$T/log")"

r "$T/bin" --dry-run "$src" /Documents; code=$?
[ "$code" -eq 0 ] && grep -q -- "--dry-run" "$T/log" && ! grep -q "items get" "$T/log" && ok "a dry run previews and reads nothing back" || bad "a dry run is wrong (exit $code): $(cat "$T/log")"

FAKE_GET_JSON=$T/wrongsize.json r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 0 ] && grep -qF "sha1 matches" "$T/out" && ok "the plain size is ignored when the sha1 matches" || bad "a matching sha1 was failed on size (exit $code): $(cat "$T/err")"

FAKE_GET_JSON=$T/wrongsize_nosha.json r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 1 ] && grep -qF "UPLOAD NOT VERIFIED" "$T/err" && grep -qF "may still have happened" "$T/err" && [ "$(grep -c "drive items upload" "$T/log")" -eq 1 ] && ok "with no sha1, a plain size that does not match fails even when size_bytes equals the local size" || bad "a wrong plain size was not caught (exit $code): $(cat "$T/out" "$T/err")"

FAKE_GET_JSON=$T/wrongsha.json r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 1 ] && grep -qF "sha1" "$T/err" && ok "a sha1 that does not match fails" || bad "a wrong sha1 was not caught (exit $code)"

FAKE_GET_JSON=$T/nosize.json r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 1 ] && grep -qF "held neither a sha1 nor a plain size" "$T/err" && ok "an answer with neither a sha1 nor a plain size fails rather than passing" || bad "a size-less answer passed (exit $code)"

FAKE_GET_RC=5 r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 1 ] && [ "$(grep -c "drive items get" "$T/log")" -eq 3 ] && [ "$(grep -c "drive items upload" "$T/log")" -eq 1 ] && grep -qF "could not read" "$T/err" && ok "a read-back that keeps failing fails, after three tries and one upload" || bad "a failing read-back is wrong (exit $code): $(cat "$T/log")"

FAKE_UPLOAD_RC=5 r "$T/bin" "$src" /Documents; code=$?
[ "$code" -eq 5 ] && ! grep -q "items get" "$T/log" && ok "a failed upload keeps proton's code and is not retried" || bad "a failed upload is wrong (exit $code): $(cat "$T/log")"

r "$T/bin" "$T/missing.txt" /Documents; refused_clean $? "a source that does not exist"
r "$T/bin" "$src" Documents; refused_clean $? "a destination that is not an absolute path"
r "$T/bin" - /Documents/x.txt; refused_clean $? "stdin instead of a file"
r "$T/bin" --recursive "$src" /Documents; refused_clean $? "a flag the guard does not take"
r "$T/bin" "$src" /Documents extra; refused_clean $? "an extra argument"
r "$T/bin" "$src"; refused_clean $? "a missing destination"
r "$T/bin"; refused_clean $? "no arguments"
r "$T/bin" --profile; refused_clean $? "a profile with no name"
r "$T/nobin" "$src" /Documents; refused_clean $? "proton not installed"
r "$T/nopy" "$src" /Documents; refused_clean $? "python3 not installed"
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
