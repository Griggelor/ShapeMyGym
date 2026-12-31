#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec sh ./linux-python.sh -X utf8 -B studio.py --lab-manager "$@"
