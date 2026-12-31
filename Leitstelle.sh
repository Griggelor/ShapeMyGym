#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ]; then
  exec sh linux-python.sh -B betrieb317.py --open
fi
exec sh linux-python.sh -B betrieb317.py "$@"
