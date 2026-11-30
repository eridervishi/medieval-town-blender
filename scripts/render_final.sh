#!/bin/sh
# Render all 288 frames from a frozen copy of the scene. Safe to re-run: finished frames are kept.
set -u
cd "$(dirname "$0")/.."
BLENDER="/Applications/Blender 5.2.3.app/Contents/MacOS/Blender"
SNAP=renders/final_source.blend
OUT=renders/final
[ -f "$SNAP" ] || { echo "missing $SNAP" >&2; exit 1; }
for attempt in 1 2 3; do
  "$BLENDER" --background "$SNAP" --python-exit-code 1 --python scripts/render_frames.py -- --out "$OUT" --range 1-288 2>&1 \
    | grep -E "^BF_|Traceback|Error|error:|out of memory"
  done_count=$(find "$OUT" -name 'f[0-9][0-9][0-9][0-9].png' | wc -l | tr -d ' ')
  echo "attempt $attempt: $done_count of 288 frames"
  [ "$done_count" = "288" ] && exit 0
done
exit 1
