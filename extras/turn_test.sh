#!/system/bin/sh
# turn_test.sh: run on the tablet as root (adb push, adb shell sh). It pauses the motion
# sensor, feeds in the values of each position, and checks the screen and raw touches.
# It can't show whether the real sensor's axes are right: turn the tablet by hand for that.
node() { for e in /dev/input/event*; do getevent -p $e 2>/dev/null | grep -q "\"$1\"" && echo $e; done; }
A=$(node m_acc_input); T=$(node mtk-tpd)
trap 'echo 1 > /sys/class/misc/m_acc_misc/accactive' EXIT
echo 0 > /sys/class/misc/m_acc_misc/accactive
pose() { sendevent $A 3 0 $1; sendevent $A 3 1 $2; sendevent $A 3 2 500; sendevent $A 0 0 0; sleep 3; dumpsys window displays | grep -oE "cur=[0-9x]+" | head -1; }
at() { sendevent $T 3 57 0; sendevent $T 3 48 50; sendevent $T 3 53 $1; sendevent $T 3 54 $2; sendevent $T 1 330 1; sendevent $T 0 2 0; sendevent $T 0 0 0; }
up() { sendevent $T 1 330 0; sendevent $T 0 2 0; sendevent $T 0 0 0; }
list() { uiautomator dump /data/local/tmp/u.xml > /dev/null 2>&1; grep -oE 'text="[^"]+"' /data/local/tmp/u.xml | sed -n "$1" | tr "\n" " "; }
drag() { x=$1; while [ $x -ne $2 ]; do at $x 300; x=$((x + $3)); done; up; sleep 2; }
tap() { am start -W --activity-clear-task com.android.settings/.Settings > /dev/null; sleep 1; at $1 $2; up; sleep 2; echo "tap on Display at panel $1,$2 opened: $(list 1,3p)"; }
pose 9800 0; tap 594 150
am start -W --activity-clear-task -a android.settings.ACCESSIBILITY_SETTINGS > /dev/null; sleep 1
echo "A before: $(list 2,4p)"; drag 250 900 50; echo "A finger up: $(list 2,4p)"; drag 250 200 -50; drag 900 250 -50; echo "A finger down: $(list 2,4p)"
pose -9800 0; tap 430 450
pose 0 -9800; pose 0 9800
