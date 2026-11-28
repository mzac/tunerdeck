#!/bin/sh
# Stand-in for ffmpeg in tests: writes an HLS playlist + one segment to the
# path given as the last argument, then idles until killed.
# URL containing "busy": always refused (HTTP 5xx). "flaky": refused once, then works.
for last; do :; done
dir=$(dirname "$last")
for arg; do case "$arg" in
  *busy*) echo "Error opening input files: Server returned 5XX Server Error reply" >&2; exit 1;;
  *flaky*) if [ ! -f "$dir/.tried" ]; then touch "$dir/.tried"; echo "Server returned 5XX Server Error reply" >&2; exit 1; fi;;
esac; done
printf 'segment' > "$dir/seg_00000.ts"
printf '#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nseg_00000.ts\n' > "$last"
exec sleep 300
