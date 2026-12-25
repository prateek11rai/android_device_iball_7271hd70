#!/system/bin/sh
# Keep this start's logs on the shared storage and go back to Android 4.2 after a while.
# A file named "stay" cancels the return; "minutes" holds a different limit.
export PATH=/system/bin:/system/xbin
D=/hostfs/iball81; L=$D/log
rm -rf $L.old; mv $L $L.old; mkdir -p $L
cat /dev/kmsg > $L/kernel.txt &
(until [ "$(getprop init.svc.logd)" = running ]; do sleep 1; done; logcat -b all -v threadtime -f $L/logcat.txt) &
end=$(( $(cat $D/minutes 2>/dev/null || echo 15) * 60 ))
while true; do
    read up _ < /proc/uptime; up=${up%.*}
    { echo "uptime $up"; getprop; ps -A -o PID,PPID,USER,STAT,NAME; mount; free; } > $L/state.txt 2>&1
    timeout 5 dumpsys SurfaceFlinger > $L/display.txt 2>&1
    sync
    [ $up -gt $end ] && [ ! -f $D/stay ] && reboot
    sleep 10
done
