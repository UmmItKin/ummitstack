#!/bin/sh
# Usage: sh tests/run.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
check=$here/../scripts/check.sh
T=$(mktemp -d)
trap 'rm -rf "$T"' 0
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

E=person@private
E="$E.test"
F=someone@gmail
F="$F.com"

new_repo() {
  R=$T/repo$1
  mkdir -p "$R"
  git -C "$R" init -q
  git -C "$R" config user.name "Example User"
  git -C "$R" config user.email "author@example.com"
}

stage() {
  printf '%s\n' "$3" > "$1/$2"
  git -C "$1" add "$2"
}

run_check() {
  ( cd "$1" && GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null HOME="$T/home" sh "$check" "${2:-}" )
}

expect() {
  out=$(run_check "$4" "$5")
  code=$?
  if [ "$code" -eq "$2" ] && printf '%s\n' "$out" | grep -qE -- "$3"; then
    ok "$1"
  else
    bad "$1 (exit $code)"
  fi
}

new_repo 1
stage "$R" clean.txt hello
expect "clean commit" 0 '^ok$' "$R" ""

new_repo 2
printf '%s\n%s\n' 'you@example.com' '/home/user' > "$R/placeholders.txt"
git -C "$R" add placeholders.txt
expect "example placeholders allowed" 0 '^ok$' "$R" ""

new_repo 3
expect "nothing staged" 1 "stop nothing-staged" "$R" ""

new_repo 4
git -C "$R" config --unset user.name
stage "$R" clean.txt hello
expect "identity name missing" 1 "stop identity user.name-not-set" "$R" ""

new_repo 5
git -C "$R" config --unset user.email
stage "$R" clean.txt hello
expect "identity email missing" 1 "stop identity user.email-not-set" "$R" ""

new_repo 6
printf 'EXAMPLE=value\n' > "$R/.env"
git -C "$R" add .env
expect "secret file" 1 "stop secret-file" "$R" ""

new_repo 7
TOK=AKIA
TOK="$TOK$(printf 'EXAMPLE123456789')"
stage "$R" token.txt "$TOK"
expect "token" 1 "stop token" "$R" ""

new_repo 8
stage "$R" contact.txt "$E"
expect "email" 1 "stop email" "$R" ""

new_repo 9
H=$(printf '/home/%s/notes' alice)
stage "$R" path.txt "$H"
expect "home path" 1 "stop home-path" "$R" ""

new_repo 10
stage "$R" name.txt "Example User"
expect "own name" 1 "stop own-name" "$R" ""

new_repo 11
stage "$R" login.txt "$(id -un)"
expect "own login" 1 "stop own-login" "$R" ""

new_repo 12
stage "$R" home.txt "$T/home"
expect "own home" 1 "stop own-home" "$R" ""

new_repo 13
stage "$R" clean.txt hello
expect "message personal info" 1 "stop message personal-info" "$R" "fix $E"

new_repo 14
stage "$R" clean.txt hello
expect "message own name" 1 "stop message own-name-or-login" "$R" "update Example User"

new_repo 15
git -C "$R" config user.email "$F"
git -C "$R" remote add origin https://example.invalid/repo.git
stage "$R" clean.txt hello
expect "free mailbox ask" 2 "ask identity free-mailbox-email-in-public-history" "$R" ""

if command -v gitleaks >/dev/null 2>&1; then
  new_repo 16
  K=$(printf 'sk_%s_%s' live "$(printf not-a-real-key | sha256sum | cut -c1-24)")
  stage "$R" conf.txt "STRIPE = \"$K\""
  expect "a secret only gitleaks knows is stopped with file and line" 1 "^stop gitleaks stripe-access-token conf.txt:1$" "$R" ""
  run_check "$R" "" | grep -qF "$K" && bad "gitleaks printed the secret" || ok "and the secret is not printed"
else
  echo "skip: gitleaks is not installed"
fi
mkdir "$T/shim"; printf '#!/bin/sh\nexit 2\n' > "$T/shim/gitleaks"; chmod +x "$T/shim/gitleaks"
new_repo 17
stage "$R" clean.txt hello
out=$(cd "$R" && PATH="$T/shim:$PATH" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null HOME="$T/home" sh "$check" ""); code=$?
[ "$code" -eq 1 ] && [ "$out" = "stop gitleaks failed-to-run" ] && ok "a gitleaks that fails to run stops the commit" || bad "a broken gitleaks passed (exit $code): $out"

hooked=$(sh "$here/hook.sh" 2>&1) || bad "hook.sh reported a failure or crashed"
printf '%s\n' "$hooked" | grep -E '^(PASS|FAIL)'
pass=$((pass + $(printf '%s\n' "$hooked" | grep -c '^PASS')))
fail=$((fail + $(printf '%s\n' "$hooked" | grep -c '^FAIL')))
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
