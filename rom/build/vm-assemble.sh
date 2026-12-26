#!/bin/sh
# vm-assemble.sh full|slim OUT [ADB_KEY]: runs in the VM. Puts the system together, leaves system.img and files.txt
# in OUT and the start-up files in local/port81/build. The rescue system accepts only the computer with ADB_KEY,
# without one it accepts every computer.
set -e
R=$(cd "$(dirname "$0")/../.." && pwd -P); D=$R/local; B=$D/port81/build; WHAT=$1; OUT=$2; KEY=$3
sudo mkdir -p /work/out; mountpoint -q /mnt/b || sudo mount -o loop,ro,noload /work/base.img /mnt/b
sudo python3 -I "$R/rom/assemble.py" --base /mnt/b --base-ramdisk "$D/base-bacon/rd" --chip "$R/vendor" \
  --ion "$B/ion/libion.so" --suspend "$B/suspend/libsuspend.so" --sensors "$B/sensors/sensors.mt6582.so" \
  --curl "$B/curl/libcurl.so" --camadapter "$B/camadapter/libcamadapter.so" --codecs "$B/codecs/libcodecs.so" \
  --ril "$B/ril/libmodem-ril.so" --recovery "$D/base-bacon/recovery/rd" --restart "$B/restart/restart" \
  --busybox "$D/mtk-work/ramdisk/bin/busybox" --web "$D/web" --out /work/out ${KEY:+--adb-key "$KEY"} $([ "$WHAT" = slim ] && echo --slim)
for r in ramdisk rescue; do sudo rm -rf "$B/$r"; sudo cp -r --preserve=mode,links /work/out/$r "$B/$r"; done
sudo cp /work/out/system.img /work/out/files.txt "$OUT/"
