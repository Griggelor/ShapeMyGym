#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ];then set -- "Anbindungen/Lokal.json";fi
exec sh ./Manager.sh --profil "$@"
