#!/bin/sh
set -eu
cd "$(dirname "$0")"
sh ./linux-python.sh -X utf8 -B scripts/check_portable.py
exec sh ./linux-python.sh -X utf8 -B -m unittest discover -s tests -v
