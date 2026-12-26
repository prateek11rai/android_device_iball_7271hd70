#!/system/bin/sh
# The 3G modem. It needs this tablet's own files in /data/modem, which install/modem.py copies from the
# backup. Without them, or with /data/modem/off, Android starts like on a tablet without 3G.
#   modem.sh prepare   before Android: decide, because Android asks only once
#   modem.sh run       start the modem, then Android's phone service
export PATH=/system/bin:/system/xbin
D=/data/modem
say() { echo "modem: $1" > /dev/kmsg; }

case $1 in
prepare)
	rm -rf $D/permissions
	# "starting" is left over only after a crash: a proper restart removes it, see "on shutdown" in init
	crashes=$(cat $D/starting 2>/dev/null)
	if [ "${crashes:-0}" -ge 2 ]; then
		say "the tablet crashed twice while the modem was starting, so 3G is off now"
		mv $D/starting $D/off
	fi
	if [ "$(getprop iball.modem)" = off ] || [ -e $D/off ] || [ ! -e $D/firmware/modem_1_wg_n.img ] || [ ! -d /data/nvram/md/NVRAM ]; then
		setprop ro.radio.noril yes
		exit
	fi
	echo $((${crashes:-0} + 1)) > $D/starting
	mkdir -m 755 $D/permissions
	chcon u:object_r:modem_permission_file:s0 $D/permissions
	cp /system/etc/iball/phone.xml $D/permissions/
	chmod 644 $D/permissions/phone.xml
	mode=$(cat $D/mode 2>/dev/null)
	setprop iball.modem.mode ${mode:-all}
	sync
	setprop ctl.start iball_modem
	;;
run)
	# reads and writes the modem's files; a second one crashes the modem
	ccci_fsd 0 &
	files=$!
	sleep 1
	ccci_mdinit 0 &
	start=$!
	i=0
	until [ "$(cat /sys/kernel/ccci/boot)" = md1:2 ] || [ $i -ge 60 ]; do i=$((i + 1)); sleep 1; done
	say "$(cat /sys/kernel/ccci/boot) after $i s"
	sleep 2
	# only needed for the start; two minutes later it would reset the tablet
	kill -9 $start
	/sbin/busybox stty -F /dev/ttyC0 raw -echo
	setprop ctl.start ril-daemon # also after a failure: Android's phone service waits for it
	i=0
	until [ "$(getprop sys.boot_completed)" = 1 ] || [ $i -ge 600 ]; do i=$((i + 1)); sleep 1; done
	sleep 180
	rm -f $D/starting
	sync
	say "running for three minutes"
	wait $files
	say "the file service ended"
	;;
esac
