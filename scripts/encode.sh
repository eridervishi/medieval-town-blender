#!/bin/sh
# Encode the rendered frames and soundtrack.  sh scripts/encode.sh [FRAMES_DIR [FULL_OUT SMALL_OUT]]
set -eu
cd "$(dirname "$0")/.."
FRAMES="${1:-renders/final}"
FULL="${2:-out/bellford_after_rain_1920x960.mp4}"
SMALL="${3:-out/bellford_after_rain_960x480.mp4}"

count=$(find "$FRAMES" -name 'f[0-9][0-9][0-9][0-9].png' | wc -l | tr -d ' ')
[ "$count" = "288" ] || { echo "expected 288 frames, found $count" >&2; exit 1; }

ffmpeg -y -v error -framerate 24 -start_number 1 -i "$FRAMES/f%04d.png" -i out/bellford_audio.wav \
  -vf "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p" \
  -c:v libx264 -preset slow -crf 16 -profile:v high -g 24 \
  -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 \
  -c:a aac -b:a 256k -ac 2 -ar 48000 -frames:v 288 -t 12 -movflags +faststart "$FULL"

ffmpeg -y -v error -i "$FULL" -vf "scale=960:480:flags=lanczos,format=yuv420p" \
  -c:v libx264 -preset slow -crf 22 -g 24 -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 \
  -c:a aac -b:a 128k -ac 2 -movflags +faststart "$SMALL"

for f in "$FULL" "$SMALL"; do
  echo "== $f $(du -h "$f" | cut -f1)"
  ffprobe -v error -count_frames -show_entries \
    stream=codec_name,width,height,r_frame_rate,nb_read_frames,pix_fmt,channels,sample_rate,duration -of compact "$f"
done
