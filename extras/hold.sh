#!/bin/sh
# hold.sh [MINUTES]: keep a trial start of LineageOS going this much longer (default 30).
# Without it the tablet returns to Android 4.2, also when adb has stopped answering.
adb shell "read up _ < /proc/uptime; echo \$((\${up%.*} + ${1:-30} * 60)) > /dev/iball.until; cat /dev/iball.until"
