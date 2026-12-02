#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts/fetch.sh
T=$(mktemp -d)
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
mkdir -p "$T/bin" "$T/nobin" "$T/out"
for tool in sh mkdir mktemp ls head cut; do ln -s "$(command -v $tool)" "$T/bin/$tool"; done
ln -s "$(command -v sh)" "$T/nobin/sh"
cat > "$T/bin/yt-dlp" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$FAKE_LOG"
case "$*" in
  *--write-auto-subs*)
    if [ "${FAKE_VTT:-0}" = 1 ]; then printf 'WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nauto\n' > "$FAKE_OUT/vid.zh-Hant.vtt"
    elif [ "${FAKE_AUTO:-1}" = 1 ]; then printf '1\n00:00:00,000 --> 00:00:02,000\nauto\n' > "$FAKE_OUT/vid.en.srt"
    fi ;;
  *--write-subs*) [ "${FAKE_MANUAL:-1}" = 1 ] && printf '1\n00:00:00,000 --> 00:00:02,000\nmanual\n' > "$FAKE_OUT/vid.en.srt" ;;
  *--print*) printf 'Fake title|Fake channel|1:02|20261201|https://example.com/v\n' ;;
esac
exit "${FAKE_RC:-0}"
SH
chmod +x "$T/bin/yt-dlp"
r() { p=$1; shift; rm -f "$T/log"; rm -rf "$T/out"; mkdir -p "$T/out"; env PATH="$p" FAKE_LOG="$T/log" FAKE_OUT="$T/out" FAKE_MANUAL="${FAKE_MANUAL:-1}" FAKE_AUTO="${FAKE_AUTO:-1}" FAKE_VTT="${FAKE_VTT:-0}" FAKE_RC="${FAKE_RC:-0}" sh "$s" "$@" >"$T/out.txt" 2>"$T/err.txt"; }

r "$T/nobin" https://example.com/c; code=$?
[ "$code" -eq 1 ] && grep -q "yt-dlp is not installed" "$T/err.txt" && ok "a missing yt-dlp is exit 1 with the install line" || bad "a missing yt-dlp is wrong (exit $code)"

r "$T/bin" https://example.com/c "$T/out"; code=$?
[ "$code" -eq 0 ] && ok "the manual subtitle path exits 0" || bad "the manual path failed (exit $code): $(cat "$T/err.txt")"
grep -q -- "--write-subs" "$T/log" && ! grep -q -- "--write-auto-subs" "$T/log" && ok "manual subtitles are tried alone first" || bad "the manual-first order is wrong: $(cat "$T/log")"
[ -f "$T/out/vid.en.srt" ] && ok "the subtitle file is written" || bad "the subtitle file is missing"
grep -q "title: Fake title" "$T/out.txt" && grep -q "channel: Fake channel" "$T/out.txt" && ok "the metadata is printed" || bad "the metadata is wrong: $(cat "$T/out.txt")"
grep -q "url: https://example.com/v" "$T/out.txt" && ok "the printed URL is the resolved video" || bad "the resolved URL is wrong: $(cat "$T/out.txt")"
grep -q "https://example.com/v" "$T/log" && ok "the subtitles are fetched from the resolved video" || bad "the channel URL was used for subtitles"
grep -q "subtitles: $T/out/vid.en.srt" "$T/out.txt" && ok "the subtitle path is printed" || bad "the subtitle path is not printed"

FAKE_MANUAL=0 r "$T/bin" https://example.com/c "$T/out"; code=$?
[ "$code" -eq 0 ] && ok "the auto-caption fallback exits 0" || bad "the auto fallback failed (exit $code): $(cat "$T/err.txt")"
grep -q -- "--write-subs" "$T/log" && grep -q -- "--write-auto-subs" "$T/log" && ok "the fallback tries auto captions after manual" || bad "the fallback order is wrong: $(cat "$T/log")"

FAKE_MANUAL=0 FAKE_AUTO=0 r "$T/bin" https://example.com/c "$T/out"; code=$?
[ "$code" -eq 2 ] && grep -q "no subtitles" "$T/err.txt" && ok "a video without subtitles is exit 2" || bad "no subtitles is wrong (exit $code)"

FAKE_MANUAL=0 FAKE_VTT=1 r "$T/bin" https://example.com/c "$T/out"; code=$?
[ "$code" -eq 0 ] && grep -q "subtitles: $T/out/vid.zh-Hant.vtt" "$T/out.txt" && ok "a vtt-only subtitle is accepted" || bad "a vtt subtitle was not accepted (exit $code): $(cat "$T/out.txt" "$T/err.txt")"

FAKE_RC=1 r "$T/bin" https://example.com/c "$T/out"; code=$?
[ "$code" -eq 3 ] && grep -q "could not read" "$T/err.txt" && ok "an unreadable URL is exit 3" || bad "an unreadable URL is wrong (exit $code)"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
