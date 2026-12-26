#!/bin/bash
# parget.sh URL OUT SIZE: download in 24 parts, 6 at a time, resuming slow ones
set -u
U=$1; O=$2; SZ=$3; N=24; C=$(( (SZ+N-1)/N )); mkdir -p "$O.parts"
part() { i=$1; s=$((i*C)); e=$((s+C-1)); [ $e -ge $SZ ] && e=$((SZ-1)); f="$O.parts/$(printf %02d $i)"; w=$((e-s+1))
  for t in $(seq 60); do h=$(stat -f %z "$f" 2>/dev/null || echo 0); [ $h -ge $w ] && return 0
    curl -sSL --connect-timeout 10 --speed-limit 60000 --speed-time 8 -r $((s+h))-$e "$U" >> "$f" 2>/dev/null; done; return 1; }
export -f part; export U O SZ N C
seq 0 $((N-1)) | xargs -P 6 -I{} bash -c 'part {}' && cat "$O.parts"/* > "$O" && [ "$(stat -f %z "$O")" = "$SZ" ] && rm -r "$O.parts" && echo complete || echo FAILED
