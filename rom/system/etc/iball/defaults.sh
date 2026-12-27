#!/system/bin/sh
# Once, on the first start: settings that differ from LineageOS's own. docs/customizing.md lists them.
export PATH=/system/bin:/system/xbin
S=/system/etc/iball/slim.sh # only in the small build
[ -f $S ] && [ ! -f /data/misc/iball/slim ] && sh $S && touch /data/misc/iball/slim
# From the small build to the full one: location was locked there, and this lock would stay.
[ ! -f $S ] && [ -f /data/misc/iball/slim ] && pm set-user-restriction no_share_location 0 && rm /data/misc/iball/slim
# LiveDisplay needs the other phone's display driver; Night Light takes its place. Own mark: also after an update.
D=/data/misc/iball/livedisplay
[ -f $D ] || { pm disable org.lineageos.lineageparts/.livedisplay.LiveDisplaySettings && touch $D; }
F=/data/misc/iball/defaults
[ -f $F ] && exit
settings put system accelerometer_rotation 1
settings put system accelerometer_rotation_angles 15    # all four ways up
content insert --uri content://lineagesettings/system --bind name:s:lockscreen_rotation --bind value:i:1 # the lock screen too
# Its setup assistant would ask about sending statistics; it is not included, so nobody is asked: off.
content insert --uri content://lineagesettings/secure --bind name:s:stats_collection --bind value:i:0
settings put system screen_brightness_mode 0             # there is no light sensor
# The assistant also sets these two; without them Android blocks Home and notifications.
settings put global device_provisioned 1
settings put secure user_setup_complete 1
touch $F
