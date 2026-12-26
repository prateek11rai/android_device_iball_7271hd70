#!/bin/sh
# libs.sh: compile the small libraries in rom/ and the restart program, with clang here and the linker in the VM.
set -e
R=$(cd "$(dirname "$0")/../.." && pwd -P); B=$R/local/port81/build; cd "$R"
CC="${CLANG:-/opt/homebrew/opt/llvm/bin/clang} --target=armv7a-linux-androideabi -ffreestanding -fno-builtin -Wall -ffile-prefix-map=$(pwd -P)/="
LINK= # more libraries to link the next one against
lib() { # lib SOURCE DIRECTORY RESULT FLAGS...
  s=$1; d=$B/$2; r=$3; shift 3; mkdir -p "$d"
  # nothing to do when neither its folder nor this script is newer
  [ -f "$d/$r" ] && [ -z "$(find "rom/$(dirname "$s")" rom/build/libs.sh -newer "$d/$r")" ] && return 0
  $CC -fPIC "$@" -c "rom/$s" -o "$d/$(basename "$s" .c).o"
  colima ssh -p rom -- sh -c "sh $R/rom/build/vm-link.sh $d/$(basename "$s" .c).o $r $d/$r $LINK" < /dev/null
}
lib libion/ion.c ion libion.so --target=armv7a-linux-androideabi27 -mcpu=cortex-a7 -mthumb -O2 -Wextra -Werror
lib libsuspend/suspend.c suspend libsuspend.so -march=armv7-a -mfloat-abi=softfp -Os -Wextra
lib libsensors/sensors.c sensors sensors.mt6582.so -mcpu=cortex-a7 -mthumb -mfloat-abi=softfp -mfpu=neon -Os -Wextra -fvisibility=hidden
lib libcurl/curl.c curl libcurl.so -mcpu=cortex-a7 -mthumb -mfloat-abi=softfp -Os -fvisibility=hidden
LINK="lib/libdl.so lib/libui.so"
lib libcamadapter/adapter.c camadapter libcamadapter.so -mcpu=cortex-a7 -mthumb -mfloat-abi=softfp -O2 -Wextra -Werror
LINK="lib/libui.so vendor/lib/libvcodecdrv.so vendor/lib/libdpframework.so vendor/lib/libgralloc_extra.so vendor/lib/libion_mtk.so"
lib libcodecs/codecs.c codecs libcodecs.so -mcpu=cortex-a7 -mthumb -mfloat-abi=softfp -O2 -Wextra -Werror -fvisibility=hidden
A=$R/local/android-src; H=$A/bionic/libc # Google's sources and headers, see rom/inputs/prepare.sh
LINK="vendor/lib/libril.so vendor/lib/librilutils.so lib/libcutils.so"
lib libril/modem.c ril libmodem-ril.so --target=armv7a-linux-androideabi27 -mcpu=cortex-a7 -mthumb -mfloat-abi=softfp -Os \
  -fhosted -fbuiltin -nostdlibinc -D_GNU_SOURCE -DRIL_SHLIB -fvisibility=hidden -w \
  -isystem $H/include -isystem $H/kernel/uapi -isystem $H/kernel/uapi/asm-arm -isystem $H/kernel/android/uapi \
  -I$A/ril/include -I$A/ril/reference-ril -I$A/core/liblog/include -I$A/core/libcutils/include -I$A/core/libutils/include -Irom/libril
mkdir -p "$B/restart"
[ "$B/restart/restart" -nt rom/restart/restart.c ] && [ "$B/restart/restart" -nt rom/build/libs.sh ] && exit 0
$CC -mcpu=cortex-a7 -marm -Os -fno-pic -c rom/restart/restart.c -o "$B/restart/restart.o"
# above 64 KB: the kernel refuses to load programs lower than that
docker --context colima-rom run --rm -v "$B/restart:/w" kb arm-none-eabi-ld -static -s -Ttext=0x100000 -e _start -o /w/restart /w/restart.o
