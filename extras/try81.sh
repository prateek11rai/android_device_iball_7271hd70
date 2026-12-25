#!/bin/sh
# try81.sh: start the recovery slot and watch for LineageOS over adb, up to SECONDS
s=$(date +%s); L=${1:-55}
[ "$2" = watch ] || adb reboot recovery
while [ $(( $(date +%s) - s )) -lt $L ]; do
  sleep 3; st=$(adb devices | sed -n 2p | cut -f2); u=$(ioreg -p IOUSB -w0 2>/dev/null | grep -E "Slide|iBall|Android|MT65|Gadget" | sed 's/.*+-o //; s/@.*//' | head -1)
  # the Mac's adb server sometimes misses the tablet coming back
  [ -n "$u" ] && [ -z "$st" ] && [ $(( $(date +%s) - s )) -gt 40 ] && { adb kill-server; adb start-server; } 2>/dev/null
  r=$(adb shell getprop ro.build.version.release 2>/dev/null | tr -d '\r'); b=$(adb shell getprop init.svc.bootanim 2>/dev/null | tr -d '\r'); c=$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
  echo "$(( $(date +%s) - s ))s adb=$st usb=$u android=$r bootanim=$b booted=$c"; [ "$c" = 1 ] && [ "$r" = 8.1.0 ] && break
done
