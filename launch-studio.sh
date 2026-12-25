#!/bin/sh
cd "$(dirname "$0")" || exit 1
PYTHONPATH="$PWD/src" python3 -m verba studio
