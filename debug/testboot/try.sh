#!/bin/sh
# Pack the current zImage, write it to recovery, start it, collect the result. Usage: try.sh LABEL
R=$(cd "$(dirname "$0")/../.." && pwd -P); O=$R/local; export PYTHONDONTWRITEBYTECODE=1; cd $R || exit 1
cp debug/testboot/init $O/mtk-work/ramdisk/init
python3 rom/make_bootimg.py ramdisk $O/mtk-work/ramdisk $O/mtk-work/testboot-ramdisk.gz && python3 rom/make_bootimg.py pack $O/mtk-work/zImage $O/mtk-work/testboot-ramdisk.gz $O/mtk-work/testboot-new.img --recovery >/dev/null || exit 1
i=0; while [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" != 1 ]; do sleep 1; i=$((i+1)); [ $i -gt 25 ] && { echo "android not ready"; exit 1; }; done
perl -e 'alarm 30; exec @ARGV' python3 install/recovery.py $O/mtk-work/testboot-new.img --backup $O/backup-emmc/a || exit 1
rm -f $O/mtk-work/boot-$1.log
perl -e 'alarm 85; exec @ARGV' python3 $R/debug/testboot/boot_test.py $1 65
if [ "$(adb get-state 2>/dev/null)" = device ]; then adb shell cat /proc/last_kmsg | tr -d '\r' > $O/mtk-work/last-$1.log; wc -l $O/mtk-work/last-$1.log; fi
