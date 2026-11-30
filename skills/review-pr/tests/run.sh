#!/bin/sh
# Usage: sh tests/run.sh
here=$(cd "$(dirname "$0")" && pwd)
exec python3 -B "$here/check_report.py"
