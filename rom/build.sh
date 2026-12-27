#!/bin/sh
# build.sh [--kernel] [--slim] [--release] [--try]: make boot.img, rescue.img and system.img in local/images/full.
#   --kernel    build the kernel first and compare its drivers with the stock ones
#   --slim      the small system instead, in local/images/slim; rom/slim/ says what it leaves out
#   --release   images for other people: without your adb key, in a folder that ends in -release
#   --try       then send what changed to the tablet, and check only what belongs to it
set -e
R=$(cd "$(dirname "$0")/.." && pwd -P); B=$R/local/port81/build; export PYTHONDONTWRITEBYTECODE=1; cd "$R"
WHAT=full; KEY=$R/local/adbkey.pub; END=
for option in "$@"; do
  case $option in
    --kernel) KERNEL_TOO=1 ;;
    --slim) WHAT=slim ;;
    --release) KEY=; END=-release ;;
    --try) TRY=1 ;;
    *) sed -n 2,6p "$0" >&2; exit 2 ;;
  esac
done
[ -f "$KEY" ] || KEY=
[ ! -f local/private.json ] || python3 rom/privacy.py
OUT=$R/local/images/$WHAT$END; mkdir -p "$OUT"
if [ -n "$KERNEL_TOO" ]; then
  # a failed build must not go on with the old kernel
  rm -f local/mtk-work/zImage; sh kernel/build/check.sh | tee /dev/stderr | grep -qE 'FAIL|DIFF' && exit 1
  [ -f local/mtk-work/zImage ]
fi
[ -f local/mtk-work/zImage ] || { echo "no kernel yet: sh rom/build.sh --kernel" >&2; exit 1; }
# the VM forgets its mounts when it restarts
colima status rom 2>/dev/null || colima start rom --activate=false
colima ssh -p rom -- sudo sh -c "mkdir -p /mnt/b; mountpoint -q /mnt/b || mount -o loop,ro,noload /work/base.img /mnt/b" < /dev/null
sh rom/build/libs.sh
colima ssh -p rom -- sh "$R/rom/build/vm-assemble.sh" "$WHAT" "$OUT" $KEY < /dev/null > "$B/assemble.log" 2>&1 || { cat "$B/assemble.log" >&2; exit 1; }
grep "system uses" "$B/assemble.log"
for r in ramdisk rescue; do python3 rom/make_bootimg.py ramdisk "$B/$r" "$B/$r.gz"; done
python3 rom/make_bootimg.py pack local/mtk-work/zImage "$B/ramdisk.gz" "$OUT/boot.img"
python3 rom/make_bootimg.py pack local/mtk-work/zImage "$B/rescue.gz" "$OUT/rescue.img" --recovery
echo "ready: ${OUT#"$R/"}"
[ -z "$TRY" ] || exec python3 install/update.py "$OUT" --test
