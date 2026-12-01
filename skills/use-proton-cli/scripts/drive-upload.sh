#!/bin/sh
# Usage: sh drive-upload.sh [--dry-run] [--profile NAME] SRC DEST
# Uploads SRC into the DEST folder of the user's own Drive. A file of the same name becomes a
# new revision (--if-exists replace), so the old version stays in its history.
# Then it reads the file back and exits 0 only when it is there with the same sha1 the CLI
# reports, or the same plain size when it reports no sha1.
# Exit 0: uploaded and verified. Exit 1: refused, or not verified; after an upload the file may
# still have arrived, so check with proton drive items get before running it again.
# Otherwise proton's own exit code.
set -u
bin=$(command -v proton || command -v proton-cli) || { echo "proton is not installed, so nothing was uploaded" >&2; exit 1; }
src= dest= profile= dry=
while [ $# -gt 0 ]; do
  case $1 in
    --profile)
      [ $# -ge 2 ] && [ -n "$2" ] || { echo "--profile needs a name" >&2; exit 1; }
      profile=$2; shift 2 ;;
    --dry-run) dry=1; shift ;;
    -*) echo "unknown flag: $1 (this script takes --dry-run and --profile only; see proton drive items upload --help for the rest)" >&2; exit 1 ;;
    *) if [ -z "$src" ]; then src=$1; elif [ -z "$dest" ]; then dest=$1; else echo "unexpected argument: $1" >&2; exit 1; fi; shift ;;
  esac
done
[ -n "$src" ] && [ -n "$dest" ] || { echo "usage: sh drive-upload.sh [--dry-run] [--profile NAME] SRC DEST" >&2; exit 1; }
[ "$src" = "-" ] && { echo "refused: give a file, not stdin, so the upload can be checked against its size and sha1" >&2; exit 1; }
case $dest in /*) ;; *) echo "refused: DEST must be a folder in your own Drive, starting with /" >&2; exit 1 ;; esac
[ -f "$src" ] && [ -r "$src" ] || { echo "refused: $src is not a readable file" >&2; exit 1; }
size=$(stat -c %s "$src") || { echo "refused: cannot read the size of $src" >&2; exit 1; }
if [ -z "$dry" ]; then
  command -v python3 >/dev/null 2>&1 || { echo "python3 is needed to check the upload, so nothing was uploaded" >&2; exit 1; }
fi
name=$(basename "$src")
set -- drive items upload "$src" "$dest" --if-exists replace --output json --no-input
[ -n "$profile" ] && set -- "$@" --profile "$profile"
[ -n "$dry" ] && set -- "$@" --dry-run
"$bin" "$@"
rc=$?
[ "$rc" -eq 0 ] || exit "$rc"
[ -n "$dry" ] && exit 0
case $dest in /) path=/$name ;; *) path=${dest%/}/$name ;; esac
set -- drive items get "$path" --output json --no-input
[ -n "$profile" ] && set -- "$@" --profile "$profile"
json= try=0
while [ "$try" -lt 3 ]; do
  json=$("$bin" "$@") && break
  json=; try=$((try + 1)); [ "$try" -lt 3 ] && sleep 1
done
[ -n "$json" ] || { echo "UPLOAD NOT VERIFIED: could not read $path back. The upload may still have happened, so check with proton drive items get before running it again." >&2; exit 1; }
# proton's size_bytes is the encrypted size; original_size_bytes is the plain size that the sha1 covers.
report=$(printf '%s' "$json" | python3 -c '
import json, sys
d = json.load(sys.stdin)
sha = d.get("sha1") or ""
plain = d.get("original_size_bytes")
if not isinstance(plain, int):
    plain = ""
if not sha and plain == "":
    sys.exit(3)
print(plain, sha)
') || { echo "UPLOAD NOT VERIFIED: the answer for $path held neither a sha1 nor a plain size. The upload may still have happened, so check with proton drive items get before running it again." >&2; exit 1; }
remote_size=${report%% *}
remote_sha=${report#* }
if [ -n "$remote_sha" ]; then
  local_sha=$(sha1sum "$src") || { echo "UPLOAD NOT VERIFIED: sha1sum could not read $src. The upload may still have happened, so check with proton drive items get before running it again." >&2; exit 1; }
  local_sha=${local_sha%% *}
  [ "$remote_sha" = "$local_sha" ] || { echo "UPLOAD NOT VERIFIED: the sha1 for $path does not match $src. The upload may still have happened, so check with proton drive items get before running it again." >&2; exit 1; }
  echo "uploaded and verified: $path, $size bytes, sha1 matches"
else
  [ "$remote_size" = "$size" ] || { echo "UPLOAD NOT VERIFIED: $path reports a plain size of $remote_size bytes and $src is $size. The upload may still have happened, so check with proton drive items get before running it again." >&2; exit 1; }
  echo "uploaded and verified by plain size: $path, $size bytes (the CLI reported no sha1)"
fi
