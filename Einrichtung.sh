#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec sh linux-python.sh -B einrichtung318.py "$@"
