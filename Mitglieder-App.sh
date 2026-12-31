#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec sh linux-python.sh -B mitglieder319.py "$@"
