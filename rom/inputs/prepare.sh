#!/bin/sh
# prepare.sh LINEAGE_ZIP FIRMWARE_ZIP: turn the two downloads from docs/building.md, and what it fetches
# from GitHub and Docker Hub, into the files rom/build.sh needs. All of it lands in local/, which git
# ignores. Steps that are already done are skipped.
set -e
R=$(cd "$(dirname "$0")/../.." && pwd -P)
ZIP=$(realpath "$1"); FW=$(realpath "$2"); cd "$R"
B=local/base-bacon; I=local/kernel-info; W=local/mtk-work
KERNEL=${KERNEL:-$R/local/kernel}; VOLUME=${VOLUME:-ksrc}
export PYTHONDONTWRITEBYTECODE=1
say() { printf '\n== %s\n' "$*"; }
sha() { [ "$(shasum -a "$1" "$2" | cut -d' ' -f1)" = "$3" ] || { echo "$2 is not the expected file" >&2; exit 1; }; }
fetch() { # fetch DIRECTORY URL COMMIT: one commit, without the history
  [ -d "$1/.git" ] && return
  git init -q "$1"; git -C "$1" remote add origin "$2"
  git -C "$1" fetch -q --depth 1 origin "$3"; git -C "$1" checkout -q "$3" 2>/dev/null
}
folders() { # folders NAME REPOSITORY COMMIT FOLDER...: only these folders of a LineageOS repository
  d=local/android-src/$1; [ -f "$d/.git/done" ] && return
  git init -q "$d"; url=https://github.com/LineageOS/$2; commit=$3; shift 3
  git -C "$d" config remote.origin.url "$url"; git -C "$d" config remote.origin.promisor true
  git -C "$d" config remote.origin.partialclonefilter blob:none; git -C "$d" config core.sparseCheckout true
  mkdir -p "$d/.git/info"; printf '%s\n' "$@" > "$d/.git/info/sparse-checkout"
  git -C "$d" fetch -q --depth 1 --filter=blob:none origin "$commit"; git -C "$d" checkout -q "$commit"; touch "$d/.git/done"
}
unpack() { mkdir -p "$2"; python3 rom/make_bootimg.py unpack "$1" "$2.gz"; gzip -dc "$2.gz" | (cd "$2" && cpio -idm --quiet 2>/dev/null) || [ -f "$2/init" ]; }

say "Check the downloads"
sha 256 "$ZIP" 636cd3a9f227b676695b77ebdc9cf048c5ef6da8b848dd2d802aa759ab486123
case $(shasum -a 256 "$FW" | cut -d' ' -f1) in
  0c24496639cda5ec3b9a14754dea80accabfca89e6d70deea8c0dab9319e1c54) ;; # from our releases page
  0293624dc332f190954d73bfb134a832a8b42fa3f6270b9873983a61695cb326) ;; # from MediaFire
  *) echo "$FW is not the expected file" >&2; exit 1 ;;
esac
mkdir -p $B/x $B/recovery $I $W/ramdisk/bin local/port81/build

say "Linux VM and compiler"
colima status rom 2>/dev/null || colima start rom --cpu 6 --memory 4 --disk 30 --activate=false
vm() { docker --context colima-rom "$@"; }
vm build -q -t kb kernel/build
[ -f $W/ramdisk/bin/busybox ] || vm run --rm kb cat /busybox-armv7 > $W/ramdisk/bin/busybox
sha 256 $W/ramdisk/bin/busybox a7f6b5d9d7c5bc99d39e4a1ecb7ab189b1cd1b58005b5482c70f05e6c2b324af
chmod 755 $W/ramdisk/bin/busybox

say "LineageOS for the OnePlus One"
if [ ! -f $B/system.img ]; then
  unzip -qo "$ZIP" boot.img system.transfer.list system.new.dat.br -d $B/x
  python3 -I rom/inputs/sdat.py $B/x/system.transfer.list $B/x/system.new.dat.br $B/system.part
  mv $B/system.part $B/system.img
fi
[ -f $B/rd/init ] || unpack $B/x/boot.img $B/rd
colima ssh -p rom -- sh "$R/rom/inputs/vm-unpack.sh" > /dev/null < /dev/null
if [ ! -f $B/recovery/rd/init ]; then
  colima ssh -p rom -- sudo cat /mnt/b/recovery-from-boot.p > $B/recovery/p < /dev/null
  python3 -I rom/inputs/bspatch.py $B/x/boot.img $B/recovery/p $B/recovery/recovery.img 8ca80bda0e7e290cebba22b8732ceac9c5d3b8c7
  unpack $B/recovery/recovery.img $B/recovery/rd
fi

say "Stock kernel, to compare drivers"
[ -f $I/kk-boot.img ] || { unzip -p "$FW" '*Firmware/boot.img' > $I/kk-boot.part; mv $I/kk-boot.part $I/kk-boot.img; }
[ -f $I/kk.elf ] || python3 kernel/tools/make_elf.py $I/kk-boot.img $I/kk.elf

say "Sources for the 3G library: Google's reference library and Android's C headers"
folders ril android_hardware_ril e73eafff8695ab28201acbc03a362d5b177047aa /reference-ril/ /include/ &
folders bionic android_bionic fee4dc888bd235123fceff06aed02e0b1db73d7f /libc/include/ /libc/kernel/uapi/ /libc/kernel/android/ &
folders core android_system_core 5ccd82cbd981f1e871a7badae7125e6262c7d536 /liblog/include/ /libcutils/include/ /libutils/include/ &
wait
for f in ril/reference-ril/reference-ril.c bionic/libc/include/stdio.h core/liblog/include/log/log.h; do
  [ -f local/android-src/$f ] || { echo "local/android-src/$f was not downloaded; run this again" >&2; exit 1; }
done

say "Our kernel"
[ -d "$KERNEL/.git" ] || fetch "$KERNEL" https://github.com/prateek11rai/android_kernel_iball_7271hd70 "$(cat kernel/COMMIT)"
# sync-build.sh compares with the commit our changes start from
git -C "$KERNEL" cat-file -e 0098cf45910887acf06610755c672937a84bde31 2>/dev/null ||
  git -C "$KERNEL" fetch -q --depth 1 origin 0098cf45910887acf06610755c672937a84bde31
if ! vm run --rm -v "$VOLUME:/k" kb test -f /k/Makefile; then
  git -C "$KERNEL" archive HEAD | vm run --rm -i -v "$VOLUME:/k" kb tar xf - -C /k
fi

say "Helper that makes a Mac find the tablet again"
[ -f local/usbreset ] || clang -framework IOKit -framework CoreFoundation -o local/usbreset install/usbreset.c

[ -f local/adbkey.pub ] || echo "
No local/adbkey.pub: the rescue system will accept every computer. To allow only yours:
  cp ~/.android/adbkey.pub local/"
say "Ready. Next: sh rom/build.sh --kernel"
