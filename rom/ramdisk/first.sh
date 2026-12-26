#!/sbin/busybox sh
# Runs before Android's init. When Android has not finished starting after
# 10 minutes, the tablet restarts into the rescue system by itself, so it can
# be repaired over USB without holding buttons.
/sbin/busybox sh -c '/sbin/busybox sleep 600
[ -e /dev/started ] && exit
/sbin/busybox grep -q androidboot.mode=charger /proc/cmdline && exit # switched off and charging
echo "start: Android did not finish, going to the rescue system" > /dev/kmsg
/sbin/busybox sync & /sbin/busybox sleep 5; /sbin/restart recovery' < /dev/null > /dev/null 2>&1 &
# init must run as /init to get its security label
/sbin/busybox mv /init.android /init
exec /init
