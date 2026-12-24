#!/bin/bash
# Finder may launch Terminal without Homebrew on PATH.
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

if ! command -v mame >/dev/null; then
    echo "MAME is required. See Running it in README.md."
    exit 1
fi
if [ ! -f roms/apple2ee/341-0132-d.e12 ]; then
    echo "The emulator needs its ROMs. Run make roms once from this folder."
    exit 1
fi
exec make studio SCALE="${SCALE:-2}"
