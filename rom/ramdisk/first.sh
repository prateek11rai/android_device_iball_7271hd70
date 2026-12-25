#!/sbin/busybox sh
# Runs before Android's init. The timer needs nothing from Android, so the
# tablet returns to Android 4.2 even when init or /system never works.
# /system/etc/iball/log.sh takes over by touching /dev/rescue.stay again and again.
/sbin/busybox sh -c '/sbin/busybox sleep 720
missed=0
while [ $missed -lt 3 ]; do
    [ -n "$(/sbin/busybox find /dev/rescue.stay -mmin -2 2> /dev/null)" ] && missed=0 || missed=$((missed + 1))
    /sbin/busybox sleep 30
done
echo "rescue: time is up, going back" > /dev/kmsg
/sbin/busybox sync & /sbin/busybox sleep 5; /sbin/busybox reboot -f' < /dev/null > /dev/null 2>&1 &
# init must run as /init to get its security label
/sbin/busybox mv /init.android /init
exec /init
