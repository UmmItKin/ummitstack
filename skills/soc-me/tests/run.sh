#!/bin/sh
# Usage: sh tests/run.sh
here=$(cd "$(dirname "$0")" && pwd)
exec sh "$here/../scripts/smoke.sh"
