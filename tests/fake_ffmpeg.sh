#!/bin/sh
# Stand-in for ffmpeg in tests: writes an HLS playlist + one segment to the
# path given as the last argument, then idles until killed.
# If the source URL contains "busy" it fails like a tuner returning 503.
for last; do :; done
for arg; do case "$arg" in *busy*) echo "Server returned 503 Service Unavailable" >&2; exit 1;; esac; done
dir=$(dirname "$last")
printf 'segment' > "$dir/seg_00000.ts"
printf '#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nseg_00000.ts\n' > "$last"
exec sleep 300
