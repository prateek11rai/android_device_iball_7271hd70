#!/bin/sh
# Wait for fastboot, run read-only queries, reboot to Android.
L=$(cd "$(dirname "$0")/../local" && pwd -P)/mtk-work/fastboot.log; : > $L
q(){ echo "\$ $*" >> $L; perl -e 'alarm 15; exec @ARGV' fastboot "$@" >> $L 2>&1; }
until fastboot devices | grep -q fastboot; do sleep 1; adb get-state >/dev/null 2>&1 && { echo "already back in Android" >> $L; cat $L; exit 0; }; done
for v in version product kernel partition-type:userdata partition-size:userdata; do q getvar $v; done
q getvar all; q reboot
i=0; while [ $i -lt 90 ] && ! adb get-state >/dev/null 2>&1; do sleep 1; i=$((i+1)); done
echo "adb after ${i}s: $(adb get-state 2>&1)" >> $L; cat $L
