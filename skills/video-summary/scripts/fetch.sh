#!/bin/sh
# Usage: sh fetch.sh URL [OUTDIR]
# Resolves the latest video from URL, downloads only subtitles (the creator's own first, auto captions as a fallback),
# and prints the title, channel, duration, date, URL and subtitle path.
# Exit 1: yt-dlp is missing. Exit 2: no subtitles. Exit 3: yt-dlp could not read the URL.
set -u
bin=$(command -v yt-dlp) || { echo "yt-dlp is not installed. Install it yourself (Arch: sudo pacman -S yt-dlp)." >&2; exit 1; }
[ $# -ge 1 ] || { echo "usage: sh fetch.sh URL [OUTDIR]" >&2; exit 1; }
url=$1
out=${2:-$(mktemp -d)}
mkdir -p "$out"
meta=$("$bin" --skip-download --playlist-end 1 --no-warnings --print "%(title)s|%(uploader)s|%(duration_string)s|%(upload_date)s|%(webpage_url)s" "$url") || { echo "yt-dlp could not read $url" >&2; exit 3; }
line=$(printf '%s\n' "$meta" | head -1)
title=$(printf '%s\n' "$line" | cut -d'|' -f1)
channel=$(printf '%s\n' "$line" | cut -d'|' -f2)
duration=$(printf '%s\n' "$line" | cut -d'|' -f3)
date=$(printf '%s\n' "$line" | cut -d'|' -f4)
video=$(printf '%s\n' "$line" | cut -d'|' -f5)
[ -n "$video" ] || video=$url
"$bin" --skip-download --write-subs --sub-langs "en.*,zh.*,zh-Hant.*" --sub-format "srt/vtt" --no-warnings -o "$out/%(id)s.%(ext)s" "$video" >/dev/null 2>&1 || true
sub=$(ls "$out"/*.srt "$out"/*.vtt 2>/dev/null | head -1)
if [ -z "$sub" ]; then
  "$bin" --skip-download --write-auto-subs --sub-langs "en.*,zh.*,zh-Hant.*" --sub-format "srt/vtt" --no-warnings -o "$out/%(id)s.%(ext)s" "$video" >/dev/null 2>&1 || true
  sub=$(ls "$out"/*.srt "$out"/*.vtt 2>/dev/null | head -1)
fi
[ -n "$sub" ] || { echo "no subtitles for $video" >&2; exit 2; }
printf 'title: %s\nchannel: %s\nduration: %s\ndate: %s\nurl: %s\nsubtitles: %s\n' "$title" "$channel" "$duration" "$date" "$video" "$sub"
