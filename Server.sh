#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ]; then
  exec sh linux-python.sh -B server315.py --portable --watch
fi
exec sh linux-python.sh -B server315.py "$@"
