#!/bin/sh
# prepare.sh [LINEAGE_ZIP FIRMWARE_ZIP]: get everything rom/build.sh needs, once: LineageOS, the tablet's official
# firmware, sources from GitHub and a compiler from Docker Hub. With the two files from docs/building.md it doesn't
# download those. All of it lands in local/, which git ignores. Steps that are already done are skipped.
set -e
R=$(cd "$(dirname "$0")/../.." && pwd -P)
[ $# = 0 ] || [ $# = 2 ] || { sed -n 2,4p "$0" >&2; exit 2; }
[ $# = 0 ] || { ZIP=$(realpath "$1"); FW=$(realpath "$2"); }
cd "$R"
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

say "Check the tools"
missing=
for tool in git curl unzip cpio shasum clang colima docker brotli; do command -v $tool > /dev/null || missing="$missing $tool"; done
[ -x "${CLANG:-/opt/homebrew/opt/llvm/bin/clang}" ] || missing="$missing llvm"
[ -z "$missing" ] || { echo "missing:$missing. See 'What you need' in docs/building.md" >&2; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' ||
  { echo "python3 is $(python3 -V 2>&1), this needs 3.10 or newer. See docs/building.md" >&2; exit 1; }

say "Get LineageOS and the firmware"
download() { # download FILE URL: goes on where it stopped
  [ -f "$1" ] || { curl -fL --retry 3 -C - -o "$1.part" "$2" && mv "$1.part" "$1"; } ||
    { echo "Could not download $2. Get it by hand, see docs/building.md" >&2; exit 1; }
}
if [ $# = 0 ]; then
  mkdir -p local/downloads; ZIP=$R/local/downloads/lineage.zip; FW=$R/local/downloads/firmware.zip
  L=lineage-15.1-20181015-nightly-bacon-signed
  download "$ZIP" "https://archive.org/download/$L/$L.zip"
  download "$FW" "https://github.com/prateek11rai/android_device_iball_7271hd70/releases/download/official-firmware-kk-v07/iBall_Slide_3G_7271-HD70_KK_V07_firmware.zip"
fi
sha 256 "$ZIP" 636cd3a9f227b676695b77ebdc9cf048c5ef6da8b848dd2d802aa759ab486123
case $(shasum -a 256 "$FW" | cut -d' ' -f1) in
  0c24496639cda5ec3b9a14754dea80accabfca89e6d70deea8c0dab9319e1c54) ;; # from our releases page
  0293624dc332f190954d73bfb134a832a8b42fa3f6270b9873983a61695cb326) ;; # from MediaFire
  *) echo "$FW is not the expected file" >&2; exit 1 ;;
esac

say "Newer than Android 8.1: LineageOS's browser engine and certificates, Google's emoji"
if [ ! -f local/web/webview.apk ]; then # 138 is the last one for Android 8; the hash is in commit b2639126d02b
  mkdir -p local/web; S=b7268786318f404bdad53eaaec889619ff30100b935541a9e393e32efed3cf11
  curl -fsS -H 'Accept: application/vnd.git-lfs+json' -H 'Content-Type: application/vnd.git-lfs+json' \
    -d "{\"operation\":\"download\",\"transfers\":[\"basic\"],\"objects\":[{\"oid\":\"$S\",\"size\":90257078}]}" \
    https://review.lineageos.org/LineageOS/android_external_chromium-webview_prebuilt_arm.git/info/lfs/objects/batch |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["objects"][0]["actions"]["download"]["href"])' > local/web/address
  curl -fL --retry 3 -o local/web/webview.part "$(cat local/web/address)"; rm local/web/address
  sha 256 local/web/webview.part $S; mv local/web/webview.part local/web/webview.apk
fi
if [ ! -f local/web/emoji.ttf ]; then # version 2.051
  curl -fL --retry 3 -o local/web/emoji.part https://raw.githubusercontent.com/googlefonts/noto-emoji/8998f5dd683424a73e2314a8c1f1e359c19e8742/fonts/NotoColorEmoji.ttf
  sha 256 local/web/emoji.part 72a635cb3d2f3524c51620cdde406b217204e8a6a06c6a096ff8ed4b5fd6e27b; mv local/web/emoji.part local/web/emoji.ttf
fi
folders certificates android_system_ca-certificates 41c76cdb9aedfc2585faeb835f6a127609e94736 /files/
ln -sfn ../android-src/certificates/files local/web/certificates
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
