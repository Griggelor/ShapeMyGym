#!/bin/sh
# Beide Standorte und alle Tests verwenden denselben relativen Programmordner.
set -eu
cd "$(dirname "$0")"
embedded=./runtime-linux/python3.13
if [ "${SHAPEMYGYM_SYSTEM_PYTHON:-0}" != 1 ] && [ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] &&
   [ -x "$embedded" ] && [ -f runtime/python313.zip ] && [ -f "$embedded._pth" ] &&
   PYTHONTZPATH='' "$embedded" -B -c 'import _hashlib, _ssl, _sqlite3, _zoneinfo, _bz2, _lzma, _queue, termios, sys; assert sys.flags.isolated' >/dev/null 2>&1
then
    # Das Studio lädt die Berliner Ortszeit aus app/Berlin.tzif.
    export PYTHONTZPATH=''
    exec "$embedded" "$@"
fi
if command -v python3 >/dev/null 2>&1 &&
   python3 -B -c 'import sqlite3, ssl, sys, zoneinfo; assert sys.version_info >= (3, 10)' >/dev/null 2>&1
then
    printf '%s\n' 'ShapeMyGym · Verwende vorhandenes System-Python (siehe docs/linux.md).' >&2
    exec python3 "$@"
fi
printf '%s\n' 'Keine passende Linux-Laufzeit verfügbar. Hinweise zu Dateirechten und Systembibliotheken in docs/linux.md.' >&2
exit 1
