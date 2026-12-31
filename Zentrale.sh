#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ]; then set -- --open; fi
exec sh linux-python.sh -B zentrale318.py "$@"
