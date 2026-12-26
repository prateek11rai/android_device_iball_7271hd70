#!/bin/sh
# build.sh [--kernel]: make boot.img, rescue.img and system.img in local/port81/build.
# With --kernel it builds the kernel first and compares its drivers with the stock ones.
set -e
R=$(cd "$(dirname "$0")/.." && pwd -P); B=$R/local/port81/build; export PYTHONDONTWRITEBYTECODE=1; cd "$R"
if [ "$1" = --kernel ]; then
  # a failed build must not go on with the old kernel
  rm -f local/mtk-work/zImage; sh kernel/build/check.sh | tee /dev/stderr | grep -qE 'FAIL|DIFF' && exit 1
  [ -f local/mtk-work/zImage ]
fi
# the VM forgets its mounts when it restarts
colima status rom 2>/dev/null || colima start rom --activate=false
colima ssh -p rom -- sudo sh -c "mkdir -p /mnt/b; mountpoint -q /mnt/b || mount -o loop,ro,noload /work/base.img /mnt/b" < /dev/null
sh rom/build/libs.sh
colima ssh -p rom -- sh -c "sh $R/rom/build/vm-assemble.sh" 2>&1 | grep "system uses"
for r in ramdisk rescue; do python3 rom/make_bootimg.py ramdisk $B/$r $B/$r.gz; done
python3 rom/make_bootimg.py pack local/mtk-work/zImage $B/ramdisk.gz $B/boot.img
python3 rom/make_bootimg.py pack local/mtk-work/zImage $B/rescue.gz $B/rescue.img --recovery
