#!/bin/sh
# vm-program.sh OBJ OUT LIB...: link one object into a program for the tablet, against libraries of the ROM.
# Linked as a library with a start address: this old linker's own programs don't load on Android.
set -e
o=$1; out=$2; shift 2; d=$(dirname "$o")
for l in "$@"; do sudo cp "/mnt/b/lib/$l" "$d/"; sudo chmod 644 "$d/$l"; done
libs=$(for l in "$@"; do printf '/w/%s ' "$l"; done)
docker run --rm -v "$d:/w" kb arm-none-eabi-ld -shared -e _start --hash-style=sysv -z now \
  -z max-page-size=4096 --allow-shlib-undefined -o "/w/$(basename "$out")" "/w/$(basename "$o")" $libs
