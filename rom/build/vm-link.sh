#!/bin/sh
# vm-link.sh OBJ SONAME OUT [LIB...]: link one object into a shared library against the ROM's libc and liblog,
# and against more libraries, given by their path in the ROM or in this repository
set -e
o=$1; n=$2; r=$3; d=$(dirname "$1"); shift 3; R=$(cd "$(dirname "$0")/../.." && pwd -P); l=
for f in lib/libc.so lib/liblog.so "$@"; do
  s=/mnt/b/$f; [ -f "$s" ] || s=$R/$f
  sudo cp "$s" "$d/"; sudo chmod 644 "$d/$(basename "$f")"; l="$l /w/$(basename "$f")"; [ "$f" != lib/liblog.so ] || l="$l --no-as-needed"
done
docker run --rm -v "$d:/w" kb arm-none-eabi-ld -shared -soname "$n" --hash-style=sysv -z now --no-undefined -z max-page-size=4096 -o "/w/$n" --as-needed "/w/$(basename "$o")" $l
cp "$d/$n" "$r" 2>/dev/null || true
