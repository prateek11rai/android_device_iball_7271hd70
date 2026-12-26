#!/bin/sh
# Build paint for the ramdisk: build_paint.sh OUT. Needs clang and an ARM linker.
set -e
cd "$(dirname "$0")"
${CLANG:-clang} --target=armv7a-none-eabi -mfloat-abi=soft -marm -O2 -std=gnu11 -Wall -Wextra \
    -ffreestanding -fno-stack-protector -fno-pic -c paint.c -o "$1.o"
${LD:-arm-none-eabi-ld} -z max-page-size=4096 -Ttext=0x10000 -e _start "$1.o" -o "$1"
rm "$1.o"
