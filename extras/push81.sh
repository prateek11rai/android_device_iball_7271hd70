#!/bin/sh
# push81.sh: from running Android 4.2, send what changed since the last push and write the start-up image
set -e
R=$(cd "$(dirname "$0")/.." && pwd -P); B=$R/local/port81/build; export PYTHONDONTWRITEBYTECODE=1; cd "$R"
python3 tools/make_bootimg.py ramdisk $B/ramdisk $B/ramdisk.gz
python3 tools/make_bootimg.py pack $R/local/mtk-work/zImage $B/ramdisk.gz $B/boot81.img --recovery
[ -f $B/overlay.tar ] && adb push $B/overlay.tar /storage/sdcard0/iball81/overlay.tar
python3 tools/recovery.py $B/boot81.img --backup $R/local/backup-emmc/a
