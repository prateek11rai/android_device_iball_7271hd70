#!/sbin/busybox sh
# Runs before Android's init. The timer needs nothing from Android, so the
# tablet returns to Android 4.2 even when init or /system never works.
# A file /dev/rescue.stay holds it back.
/sbin/busybox sh -c '/sbin/busybox sleep 720
while [ -f /dev/rescue.stay ]; do /sbin/busybox sleep 5; done
echo "rescue: time is up, going back" > /dev/kmsg
/sbin/busybox sync & /sbin/busybox sleep 5; /sbin/busybox reboot -f' < /dev/null > /dev/null 2>&1 &
# init must run as /init to get its security label
/sbin/busybox mv /init.android /init
exec /init
