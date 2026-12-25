#!/bin/sh
# runs in the VM: assemble the ROM and leave system.img and the ramdisk where the Mac can see them
set -e
R=$(cd "$(dirname "$0")/.." && pwd -P); D=$R/local
sudo mkdir -p /work/out; mountpoint -q /mnt/b || sudo mount -o loop,ro,noload /work/base.img /mnt/b
sudo python3 -I $R/rom/assemble.py --base /mnt/b --base-ramdisk $D/base-bacon/rd \
  --chip $D/port81/vendor/proprietary --ion $D/port81/build/ion/libion.so --suspend $D/port81/build/suspend/libsuspend.so \
  --sensors $D/port81/build/sensors/sensors.mt6582.so --curl $D/port81/build/curl/libcurl.so --out /work/out \
  --recovery $D/base-bacon/recovery/rd --restart $D/port81/build/restart/restart --busybox $D/mtk-work/ramdisk/bin/busybox ${ADB_KEY---adb-key $D/adbkey.pub}
for r in ramdisk rescue; do sudo rm -rf $D/port81/build/$r; sudo cp -r --preserve=mode,links /work/out/$r $D/port81/build/$r; done
sudo cp /work/out/system.img $D/port81/build/system.img
