#!/bin/sh
# Usage: ./lsp-setup.sh --all-language-for-ummit
# Registers the lsp/ marketplace, installs the Claude Code LSP plugins for every
# language this repo uses, and lists the language-server binaries still missing.
# It never runs sudo: missing binaries are printed as one pacman line for you to run.
# Safe to rerun. Arch Linux only.
set -u
here=$(cd "$(dirname "$0")" && pwd)
market=ummit-lsp
qmlls=${QMLLS:-/usr/lib/qt6/bin/qmlls}

if [ "$#" -ne 1 ] || [ "$1" != "--all-language-for-ummit" ]; then
  echo "usage: ./lsp-setup.sh --all-language-for-ummit" >&2
  exit 2
fi
command -v claude >/dev/null 2>&1 || { echo "lsp: install Claude Code first" >&2; exit 1; }

# Plugins from this repo's marketplace, then the official ones for Python, Go, C/C++ and TypeScript/JavaScript.
own="bash-lsp qml-lsp markdown-lsp"
official="pyright-lsp gopls-lsp clangd-lsp typescript-lsp"

markets=$(claude plugin marketplace list 2>/dev/null || true)
if ! printf '%s\n' "$markets" | grep -Eq "❯ $market\$"; then
  claude plugin marketplace add "$here/lsp" || { echo "lsp: could not add the $market marketplace" >&2; exit 1; }
fi

# A fresh Claude Code does not have the official marketplace registered; installs fail without it.
if ! printf '%s\n' "$markets" | grep -Eq "❯ claude-plugins-official\$"; then
  claude plugin marketplace add anthropics/claude-plugins-official || { echo "lsp: could not add the claude-plugins-official marketplace" >&2; exit 1; }
fi

installed=$(claude plugin list 2>/dev/null || true)
failed=0
for p in $own; do
  printf '%s\n' "$installed" | grep -Fq "❯ $p@$market" || claude plugin install "$p@$market" || failed=1
done
for p in $official; do
  printf '%s\n' "$installed" | grep -Fq "❯ $p@claude-plugins-official" || claude plugin install "$p@claude-plugins-official" || failed=1
done
[ "$failed" -eq 0 ] || { echo "lsp: a plugin failed to install, see above" >&2; exit 1; }

# A second copy of the same language plugin from another marketplace runs a second server.
dup=$(printf '%s\n' "$installed" | grep -E '❯ (bash|qml|markdown)-lsp@' | grep -v "@$market" || true)
[ -n "$dup" ] && printf 'lsp: warning, these duplicate a plugin above; disable one:\n%s\n' "$dup"

# Binary name, Arch package. Missing binaries disable their plugin until installed.
missing=""
check() {
  if [ "$1" = "$qmlls" ]; then [ -x "$qmlls" ] && return 0
  elif command -v "$1" >/dev/null 2>&1; then return 0; fi
  echo "missing: $1 (pacman package $2)"
  missing="$missing $2"
}
check bash-language-server bash-language-server
check "$qmlls" qt6-declarative
check marksman marksman
check pyright-langserver pyright
check gopls gopls
check clangd clang
check typescript-language-server typescript-language-server
# typescript-language-server needs typescript 6.x: 7.x ships no tsserver.js, so the server cannot start.
if command -v tsc >/dev/null 2>&1 && tsc --version 2>/dev/null | grep -q '^Version 6\.'; then :
else
  # Say which tsc is found: an older copy earlier on PATH hides the one the package installs.
  echo "missing: typescript 6.x (tsc is '$(command -v tsc 2>/dev/null || echo none)', $(tsc --version 2>/dev/null || echo no version); 7.x has no tsserver.js)"
  missing="$missing typescript"
fi

echo "lsp: plugins ready for $market (own: $own; official: $official)."
if [ -n "$missing" ]; then
  echo "lsp: install the missing packages, then rerun this script:"
  echo "  sudo pacman -S --needed$missing"
  exit 1
fi
echo "lsp: all binaries found. Run /reload-plugins in Claude Code."
