#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ]; then
    set -- --menu
fi
exec sh ./linux-python.sh -X utf8 -B scripts/eingang37.py "$@"
