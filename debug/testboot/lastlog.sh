#!/bin/sh
# Wait for Android, save the previous kernel's log. Usage: lastlog.sh LABEL
O=$(cd "$(dirname "$0")/../../local" && pwd -P)/mtk-work; i=0
while [ "$(adb get-state 2>/dev/null)" != device ]; do sleep 1; i=$((i+1)); [ $i -gt 50 ] && { echo "not back yet"; exit 1; }; done
adb shell cat /proc/last_kmsg | tr -d '\r' > $O/last-$1.log; wc $O/last-$1.log
