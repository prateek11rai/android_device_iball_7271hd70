#!/bin/sh
# runs in the VM: assemble the ROM and leave system.img and the ramdisk where the Mac can see them
set -e
# the rescue system accepts only the computer with this key; without the file it accepts every one
R=$(cd "$(dirname "$0")/../.." && pwd -P); D=$R/local; KEY=; [ -f $D/adbkey.pub ] && KEY="--adb-key $D/adbkey.pub"
sudo mkdir -p /work/out; mountpoint -q /mnt/b || sudo mount -o loop,ro,noload /work/base.img /mnt/b
sudo python3 -I $R/rom/assemble.py --base /mnt/b --base-ramdisk $D/base-bacon/rd \
  --chip $R/vendor --ion $D/port81/build/ion/libion.so --suspend $D/port81/build/suspend/libsuspend.so \
  --sensors $D/port81/build/sensors/sensors.mt6582.so --curl $D/port81/build/curl/libcurl.so --camadapter $D/port81/build/camadapter/libcamadapter.so --codecs $D/port81/build/codecs/libcodecs.so --ril $D/port81/build/ril/libmodem-ril.so --out /work/out \
  --recovery $D/base-bacon/recovery/rd --restart $D/port81/build/restart/restart --busybox $D/mtk-work/ramdisk/bin/busybox $KEY
for r in ramdisk rescue; do sudo rm -rf $D/port81/build/$r; sudo cp -r --preserve=mode,links /work/out/$r $D/port81/build/$r; done
sudo cp /work/out/system.img $D/port81/build/system.img
sudo cp /work/out/files.txt $D/port81/build/files.txt
