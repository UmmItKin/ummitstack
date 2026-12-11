#!/bin/sh
# Usage: sh lsp/tests/run.sh
# Runs lsp-setup.sh against a fake claude CLI and fake binaries in a temporary folder.
set -u
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
setup=$repo/lsp-setup.sh
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
pass=0
fail=0
ok() { pass=$((pass + 1)); echo "PASS $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }

# Fake claude: keeps its state in $ST, logs every call, reports what is installed.
fb=$T/bin
st=$T/state
mkdir -p "$fb" "$st"
cat > "$fb/claude" <<'EOF'
#!/bin/sh
echo "$*" >> "$ST/log"
case "$*" in
  "plugin marketplace list")
    echo "Configured marketplaces:"
    echo "  ❯ anthropic-plugin-directory"
    [ -f "$ST/official" ] && echo "  ❯ claude-plugins-official"
    [ -f "$ST/market" ] && echo "  ❯ ummit-lsp" ;;
  "plugin marketplace add anthropics/claude-plugins-official") touch "$ST/official" ;;
  "plugin marketplace add "*) touch "$ST/market" ;;
  "plugin list")
    echo "Installed plugins:"
    [ -f "$ST/installed" ] && sed 's/^/  ❯ /' "$ST/installed"
    [ -n "${EXTRA:-}" ] && echo "  ❯ $EXTRA" ;;
  "plugin install "*) echo "${3}" >> "$ST/installed" ;;
esac
EOF
# Fake sudo records any call, so a test can prove the script never runs it.
printf '#!/bin/sh\ntouch "$ST/sudo-called"\n' > "$fb/sudo"
for b in bash-language-server marksman pyright-langserver gopls clangd typescript-language-server; do
  printf '#!/bin/sh\nexit 0\n' > "$fb/$b"
done
printf '#!/bin/sh\necho "Version 6.0.3"\n' > "$fb/tsc"
chmod +x "$fb"/*
# Fake qmlls path, so the test does not depend on Qt being installed.
qm=$T/qmlls
printf '#!/bin/sh\nexit 0\n' > "$qm"; chmod +x "$qm"

export ST=$st
run() { PATH=$fb:$PATH QMLLS=$qm sh "$setup" "$@" >"$T/out" 2>&1; echo $? > "$T/code"; }

# 1. Argument checks.
PATH=$fb:$PATH sh "$setup" >"$T/out" 2>&1; code=$?
[ "$code" -eq 2 ] && grep -q "usage: ./lsp-setup.sh --all-language-for-ummit" "$T/out" && ok "no argument prints usage and exits 2" || bad "no argument (exit $code)"
PATH=$fb:$PATH sh "$setup" --wrong >"$T/out" 2>&1; code=$?
[ "$code" -eq 2 ] && ok "a wrong flag exits 2" || bad "wrong flag exit $code"

# 2. First run: registers the marketplace, installs all seven plugins, exits 0 with every binary present.
run --all-language-for-ummit
[ "$(cat "$T/code")" -eq 0 ] && ok "first run with every binary present exits 0" || bad "first run exit $(cat "$T/code"): $(cat "$T/out")"
grep -qF "plugin marketplace add $repo/lsp" "$st/log" && ok "the marketplace is added from the repo's lsp folder" || bad "marketplace add path wrong: $(cat "$st/log")"
grep -qxF "plugin marketplace add anthropics/claude-plugins-official" "$st/log" && ok "a fresh setup adds the official marketplace first" || bad "official marketplace not added: $(cat "$st/log")"
n=$(grep -c '^plugin install ' "$st/log")
[ "$n" -eq 7 ] && ok "seven plugins are installed" || bad "expected 7 installs, got $n"
for p in bash-lsp@ummit-lsp qml-lsp@ummit-lsp markdown-lsp@ummit-lsp pyright-lsp@claude-plugins-official gopls-lsp@claude-plugins-official clangd-lsp@claude-plugins-official typescript-lsp@claude-plugins-official; do
  grep -qxF "plugin install $p" "$st/log" || bad "missing install of $p"
done
ok "each plugin name and marketplace is right"
[ ! -e "$st/sudo-called" ] && ok "the script never calls sudo" || bad "sudo was called"

# 3. Rerun: nothing is installed twice.
before=$(wc -l < "$st/log")
run --all-language-for-ummit
added=$(sed -n "$((before + 1)),\$p" "$st/log" | grep -c '^plugin install \|^plugin marketplace add ' || true)
[ "$(cat "$T/code")" -eq 0 ] && [ "$added" -eq 0 ] && ok "a rerun installs nothing new and exits 0" || bad "rerun added $added call(s), exit $(cat "$T/code")"

# 4. Missing binaries: exits 1, prints one pacman line naming each package, never runs sudo.
rm -f "$st/log" "$st/installed" "$st/market"
core=$T/core
mkdir -p "$core"
for c in sh grep dirname cat tr sed touch; do ln -s "$(command -v $c)" "$core/$c"; done
cp "$fb/claude" "$core/claude"
PATH=$core QMLLS=$T/nothere sh "$setup" --all-language-for-ummit >"$T/out" 2>&1; code=$?
[ "$code" -eq 1 ] && ok "missing binaries exit 1" || bad "missing binaries exit $code: $(cat "$T/out")"
grep -q "sudo pacman -S --needed" "$T/out" && grep -q "qt6-declarative" "$T/out" && grep -q " clang" "$T/out" && grep -q "marksman" "$T/out" && ok "the pacman line names every missing package" || bad "pacman line wrong: $(cat "$T/out")"
[ ! -e "$st/sudo-called" ] && ok "missing binaries still do not run sudo" || bad "sudo was called"

# 5. A duplicate language plugin from another marketplace is reported.
rm -f "$st/log" "$st/installed" "$st/market"
run --all-language-for-ummit
EXTRA=bash-lsp@umm-lsp
export EXTRA
run --all-language-for-ummit
unset EXTRA
grep -q "warning, these duplicate" "$T/out" && grep -q "bash-lsp@umm-lsp" "$T/out" && ok "a duplicate from another marketplace is reported" || bad "duplicate not reported: $(cat "$T/out")"

# 6. TypeScript 7 is refused: its tsc is present but the language server cannot use it.
printf '#!/bin/sh\necho "Version 7.0.2"\n' > "$fb/tsc"
run --all-language-for-ummit
[ "$(cat "$T/code")" -eq 1 ] && grep -q "typescript 6.x" "$T/out" && ok "typescript 7 is reported as missing" || bad "typescript 7 accepted (exit $(cat "$T/code")): $(cat "$T/out")"

echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
