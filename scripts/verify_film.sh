#!/bin/sh
# Decode, probe and seek an exported film.  sh scripts/verify_film.sh FILE OUTDIR
set -eu
FILE="$1"
OUT="$2"
mkdir -p "$OUT"
echo "== $FILE ($(du -h "$FILE" | cut -f1))"
ffprobe -v error -count_frames -show_entries \
  stream=codec_name,profile,width,height,r_frame_rate,nb_read_frames,pix_fmt,channels,channel_layout,sample_rate,duration \
  -of compact "$FILE"
errors=$(ffmpeg -v error -i "$FILE" -f null - 2>&1 | wc -l | tr -d ' ')
echo "full decode error lines: $errors"
# faststart: the index must come before the media data
python3 - "$FILE" <<'EOF'
import struct, sys
order, f = [], open(sys.argv[1], "rb")
while True:
    head = f.read(8)
    if len(head) < 8:
        break
    size, kind = struct.unpack(">I4s", head)
    if size == 1:
        size = struct.unpack(">Q", f.read(8))[0]
        f.seek(size - 16, 1)
    else:
        f.seek(size - 8, 1)
    order.append(kind.decode())
print("atom order:", " ".join(order), "| faststart" if order.index("moov") < order.index("mdat") else "| NOT faststart")
EOF
for t in 0.00 6.00 11.50; do
  ffmpeg -v error -y -ss "$t" -i "$FILE" -frames:v 1 -vf scale=640:320 -q:v 3 "$OUT/seek_$t.jpg"
  echo "seek $t s: $(stat -f%z "$OUT/seek_$t.jpg") bytes decoded"
done
ffmpeg -v info -i "$FILE" -af volumedetect -vn -f null - 2>&1 | grep -E "mean_volume|max_volume" | sed 's/.*\] //'
