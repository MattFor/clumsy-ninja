#!/usr/bin/env bash
# build.sh GAME_APK OUT.apk: build the game for the patcher app. The data file is beside the APK.
# The signature is of a key that nobody keeps: each phone signs with its own.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tool=$here/../../bin/clumsy-ninja-patch
# shellcheck source=/dev/null
. "$here/game.sh"
grep -qx "VERSION = \"${EDITION_VERSION:?}\".*" "$tool" || {
    echo "build.sh: the tool is not $EDITION_VERSION. Run .github/bump-version $EDITION_VERSION first" >&2
    exit 1
}
tmp=$(mktemp -d "$(dirname "$2")/tool.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
TMPDIR=$tmp "$tool" "$1" "$2" --fps 120 --name-editor "$(dirname "$1")/$DATA" --data-inside --free-store --keystore "$tmp/key.jks"
