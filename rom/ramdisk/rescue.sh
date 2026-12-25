#!/sbin/busybox sh
# If Android has no USB connection after WAIT seconds, offer a shell over USB
# serial. It needs nothing from /system. first.sh brings Android 4.2 back.
/sbin/busybox mkdir -p /dev/rescue
/sbin/busybox --install -s /dev/rescue
export PATH=/dev/rescue
WAIT=70
usb=/sys/class/android_usb/android0
up() { read u _ < /proc/uptime; echo ${u%.*}; }
save() { dmesg > /hostfs/iball81/log/rescue-dmesg.txt 2> /dev/null; sync; }

while [ $(up) -lt $WAIT ]; do sleep 2; done
[ "$(cat $usb/state)" = CONFIGURED ] && exit 0
save
echo 0 > $usb/enable
echo 0525 > $usb/idVendor
echo a4a7 > $usb/idProduct
echo 1 > $usb/f_acm/instances
echo acm > $usb/functions
echo 1 > $usb/enable
(while :; do sleep 30; save; done) &
while :; do
    [ -c /dev/ttyGS0 ] && setsid -c sh -i < /dev/ttyGS0 > /dev/ttyGS0 2>&1
    sleep 1
done
