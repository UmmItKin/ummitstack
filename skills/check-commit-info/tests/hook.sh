#!/bin/sh
# Usage: sh tests/hook.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
s=$here/../scripts
T=$(mktemp -d)
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

git init -q "$T/repo"
git -C "$T/repo" config user.name "Zed Tester"
git -C "$T/repo" config user.email zed@example.com
echo hello > "$T/repo/a.txt"; git -C "$T/repo" add a.txt

hook() {
  python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]},"cwd":sys.argv[2]}))' "$1" "${2:-$T/repo}" | python3 "$s/hook.py" >"$T/out" 2>"$T/err"
}
is() { grep -qF "\"permissionDecision\": \"$1\"" "$T/out" && grep -qF -- "$2" "$T/out"; }
silent() { [ ! -s "$T/out" ] && [ ! -s "$T/err" ]; }
expect() { name=$1; want=$2; text=$3; shift 3; hook "$@"; is "$want" "$text" && ok "$name" || bad "$name: $(cat "$T/out" "$T/err")"; }
quiet() { name=$1; shift; hook "$@"; silent && ok "$name" || bad "$name: $(cat "$T/out" "$T/err")"; }

quiet "another command passes silently" 'git status'
quiet "a commit mentioned inside quotes is not a commit" 'echo "git commit -m x"'
quiet "a preview is left alone" 'git commit --dry-run'
quiet "git log --grep=commit is not a commit" 'git log --grep=commit'
expect "the first clean commit is stopped for a review" deny "check what you are doing" 'git commit -m "add a"'
quiet "the same commit again goes through" 'git commit -m "add a"'
quiet "and a redirect is not read as a path" 'git commit -m "add a" 2>&1 | tail -1'
expect "a changed message is reviewed again" deny "check what you are doing" 'git commit -m "other"'
echo more >> "$T/repo/a.txt"; git -C "$T/repo" add a.txt
expect "a changed staged tree is reviewed again" deny "check what you are doing" 'git commit -m "other"'
expect "git -C is found from another folder" deny "check what you are doing" "git -C $T/repo commit -qm 'third'" "$T"
quiet "cd then commit uses that folder" "cd $T/repo && git commit -m third" "$T"
expect "add and commit in one call is refused" deny "separate call" 'git add a.txt && git commit -m x'
expect "commit -am is refused" deny "separate call" 'git commit -am x'
expect "a path on the commit line is refused" deny "separate call" 'git commit -m x a.txt'
expect "two commits in one call are refused" deny "one commit per call" 'git commit -m x; git commit -m y'
expect "amend is refused" deny "do not amend" 'git commit --amend -m x'
expect "an author override is refused" deny "do not override" 'git commit --author="A <a@example.com>" -m x'
expect "a config identity override is refused" deny "do not override" 'git -c user.name=x commit -m x'
expect "a commit with no readable message is refused" deny "with -m" 'git commit'
expect "a command that cannot be parsed is refused" deny "cannot be parsed" "git commit -m 'unclosed"
printf 'mail %sprivate.invalid\n' 'someone@' > "$T/repo/b.txt"; git -C "$T/repo" add b.txt
expect "a finding is refused with its file and line" deny "stop email b.txt:1" 'git commit -m x'
! grep -q "private.invalid" "$T/out" && ok "and the address is not repeated" || bad "the address leaked into the reason"
expect "still refused on a retry" deny "stop email" 'git commit -m x'
git -C "$T/repo" rm -qf --cached b.txt; git -C "$T/repo" config user.email "$(printf 'zed%sgmail.com' @)"; git -C "$T/repo" remote add origin https://example.com/r.git
hook 'git commit -m mail'
expect "a free mailbox address asks the user after the review" ask "free-mailbox" 'git commit -m mail'

nl='
'
hook "git commit -m \"\$(cat <<'EOF'${nl}fix: don't drop it${nl}EOF${nl})\""
is deny "check what you are doing" && ok "a heredoc message with an apostrophe is reviewed, not rejected" || bad "heredoc: $(cat "$T/out" "$T/err")"

home=$(printf '/home/%s/x' alice)
expect "a finding inside a heredoc message is found" deny "stop message" "git commit -m \"\$(cat <<'EOF'${nl}see $home${nl}EOF${nl})\""
expect "a message held in a variable is refused" deny "literally" 'msg=x; git commit -m "$msg"'
expect "a message from command output is refused" deny "literally" 'git commit -m "$(cat notes.txt)"'

quiet "writing a file that talks about committing is not a commit" "cat > a.md <<'END'${nl}Don't forget: run git commit -am.${nl}END"
quiet "a comment with an apostrophe is ignored" "# don't git commit yet${nl}ls"
expect "a shell fed by a heredoc is still checked" deny "separate call" "sh <<'END'${nl}git commit -am wip${nl}END"
expect "a commit after a heredoc is still checked" deny "do not amend" "cat > a.md <<'END'${nl}it's text${nl}END${nl}git commit --amend -m x"
quiet "a hash inside quotes is not a comment" "echo '# git commit -am x'"

expect "so is a shell started through sudo or env" deny "separate call" "sudo env bash <<'END'${nl}git commit -am wip${nl}END"
quiet "a file named like a script is still data" "cat > run.sh <<'END'${nl}git commit -am wip${nl}END"

expect "a shift that looks like a heredoc hides nothing" deny "do not amend" "echo \$((1<<2))${nl}git commit --amend -m x"

t=$s/hook-toggle.py
printf '{"model":"m","hooks":{"PreToolUse":[{"matcher":"Read","hooks":[{"type":"command","command":"other"}]}]}}\n' > "$T/real.json"
cp "$T/real.json" "$T/orig.json"; chmod 600 "$T/real.json"; ln -s "$T/real.json" "$T/link.json"
python3 "$t" on --settings "$T/link.json" >/dev/null; python3 "$t" on --settings "$T/link.json" >/dev/null
python3 -c 'import json,sys,shlex,os; d=json.load(open(sys.argv[1])); g=d["hooks"]["PreToolUse"]; c=shlex.split(g[1]["hooks"][0]["command"]); sys.exit(not (len(g)==2 and g[0]["hooks"][0]["command"]=="other" and g[1]["matcher"]=="Bash" and os.path.isfile(c[1]) and d["model"]=="m"))' "$T/real.json" && ok "on adds one hook once and keeps the others" || bad "on is wrong: $(cat "$T/real.json")"
[ -L "$T/link.json" ] && [ "$(stat -c %a "$T/real.json")" = 600 ] && ok "a symlinked settings file stays a link with its mode" || bad "the link or mode was lost"
python3 "$t" status --settings "$T/link.json" | grep -qx "commit check hook: on" && ok "status says on" || bad "status is wrong"
python3 "$t" off --settings "$T/link.json" >/dev/null
python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1]))!=json.load(open(sys.argv[2])))' "$T/real.json" "$T/orig.json" && ok "off restores the settings" || bad "off is wrong: $(cat "$T/real.json")"
printf '{broken' > "$T/broken.json"
python3 "$t" on --settings "$T/broken.json" >/dev/null 2>&1; [ $? -ne 0 ] && [ "$(cat "$T/broken.json")" = '{broken' ] && ok "invalid JSON is left untouched" || bad "invalid JSON was changed"

echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
