#!/system/bin/sh
# Trial starts only: keep this start's logs on the shared storage and go back to
# Android 4.2 when the computer has not asked for more time (extras/hold.sh).
# Away from a computer the tablet stays on, so it can be used by hand.
export PATH=/system/bin:/system/xbin
D=/hostfs/iball81; L=$D/log
rm -rf $L.old; mv $L $L.old; mkdir -p $L
cat /dev/kmsg > $L/kernel.txt &
(until [ "$(getprop init.svc.logd)" = running ]; do sleep 1; done; logcat -b all -v threadtime -f $L/logcat.txt) &
# Touches show what was typed, passwords too, so only when asked for.
[ -f $D/strokes ] && for n in /sys/class/input/event*; do
    case "$(cat $n/device/name)" in
        mtk-tpd) cat /dev/input/${n##*/} > $L/touch.bin & ;;
        mtk-kpd) cat /dev/input/${n##*/} > $L/keys.bin & ;;
    esac
done
rm -f $D/strokes
echo 720 > /dev/iball.until
while true; do
    read up _ < /proc/uptime; up=${up%.*}
    { echo "uptime $up"; getprop; ps -A -o PID,PPID,USER,STAT,NAME; mount; free; } > $L/state.txt 2>&1
    timeout 5 dumpsys SurfaceFlinger > $L/display.txt 2>&1
    { timeout 5 dumpsys input; timeout 5 dumpsys sensorservice; timeout 5 dumpsys window displays; } > $L/input.txt 2>&1
    sync
    if [ "$(getprop sys.boot_completed)" = 1 ]; then
        touch /dev/rescue.stay
        [ "$(cat /sys/class/power_supply/usb/online)" = 0 ] && echo $((up + 720)) > /dev/iball.until
    fi
    [ $up -gt "$(cat /dev/iball.until)" ] && reboot
    sleep 10
done
