#!/bin/sh
# build.sh: compile the test programs in programs/ into bin/, with clang here and the linker in the VM of docs/building.md.
# The results are in the repository, so this is only needed after changing one.
set -e
cd "$(dirname "$0")"; W=$(cd ../.. && pwd -P)/local/tests; mkdir -p "$W" bin
CC="${CLANG:-/opt/homebrew/opt/llvm/bin/clang} --target=armv7a-linux-androideabi -ffreestanding -fno-builtin -Wall -Wextra
  -Wno-unused-parameter -mcpu=cortex-a7 -mthumb -mfloat-abi=softfp -mfpu=neon -Os -fPIC"
program() { # program NAME LIBRARY...
  n=$1; shift
  $CC -c "programs/$n.c" -o "$W/$n.o"
  colima ssh -p rom -- sh "$PWD/programs/vm-program.sh" "$W/$n.o" "$W/$n" "$@" < /dev/null
  cp "$W/$n" bin/; chmod 755 "bin/$n"
}
program fm libc.so libaudioclient.so libutils.so
program gps libc.so libdl.so
program i2c_scan libc.so
program ril_data libc.so libdl.so
program sensors libc.so libdl.so
program sound libc.so libm.so libOpenSLES.so
program video libmediandk.so libbinder.so libc.so
