#!/bin/sh
# vm-link.sh OBJ SONAME OUT: link one object into a shared library against the ROM's libc
set -e
d=$(dirname "$1"); sudo cp /mnt/b/lib/libc.so "$d/libc.so"; sudo chmod 644 "$d/libc.so"
docker run --rm -v "$d:/w" kb arm-none-eabi-ld -shared -soname "$2" --hash-style=sysv -z now --no-undefined -z max-page-size=4096 -o "/w/$2" "/w/$(basename "$1")" /w/libc.so
cp "$d/$2" "$3" 2>/dev/null || true
