#!/usr/bin/env bash
# own.sh OUT: write the classes that the tool adds to the game. It needs no file of the game.
set -euo pipefail
python3 -I - "$(dirname "$0")/../../bin/clumsy-ninja-patch" "$1" <<'P'
import base64, runpy, sys, zlib
from pathlib import Path

tool, out = runpy.run_path(sys.argv[1]), Path(sys.argv[2])
(out / "classes.dex").write_bytes(zlib.decompress(base64.b64decode(tool["NOTIFICATION_DEX"])))
(out / "classes2.dex").write_bytes(base64.b64decode("".join(tool["CUTOUT_DEX"])))
(out / "classes3.dex").write_bytes(zlib.decompress(base64.b64decode(tool["SAVE_KIT_DEX"])))
P
