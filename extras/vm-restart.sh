#!/bin/sh
# runs on the Mac: build rom/restart for the tablet, with clang here and the linker in the VM
set -e
R=$(cd "$(dirname "$0")/.." && pwd -P); B=$R/local/port81/build/restart; mkdir -p "$B"
"${CLANG:-/opt/homebrew/opt/llvm/bin/clang}" --target=armv7a-linux-androideabi -mcpu=cortex-a7 -marm -Os -Wall \
  -ffreestanding -fno-builtin -fno-pic -c "$R/rom/restart/restart.c" -o "$B/restart.o"
# above 64 KB: the kernel refuses to load programs lower than that
docker --context colima-rom run --rm -v "$B:/w" kb arm-none-eabi-ld -static -s -Ttext=0x100000 -e _start -o /w/restart /w/restart.o
