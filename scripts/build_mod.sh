#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GAME_DIR="${GAME_DIR:-/workspace/compatdata/Hollow.Knight.GOG/pfx/drive_c/GOG Games/Hollow Knight}"
OUT_DIR="${OUT_DIR:-/workspace/hkrl}"

if [[ ! -d "$GAME_DIR" ]]; then
    echo "Game directory not found: $GAME_DIR" >&2
    exit 1
fi

mkdir -p "$OUT_DIR"
mcs -target:library -out:"$OUT_DIR/HKRL.dll" \
    -r:"$GAME_DIR/BepInEx/core/BepInEx.dll" \
    -r:"$GAME_DIR/BepInEx/core/0Harmony.dll" \
    -r:"$GAME_DIR/Hollow Knight_Data/Managed/UnityEngine.CoreModule.dll" \
    -r:"$GAME_DIR/Hollow Knight_Data/Managed/UnityEngine.dll" \
    "$ROOT/mod/Plugin.cs"

mkdir -p "$GAME_DIR/BepInEx/plugins/HKRL"
cp "$OUT_DIR/HKRL.dll" "$GAME_DIR/BepInEx/plugins/HKRL/"
echo "Installed $OUT_DIR/HKRL.dll into $GAME_DIR/BepInEx/plugins/HKRL/"
