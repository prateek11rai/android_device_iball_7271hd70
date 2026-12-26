#!/system/bin/sh
# Once, on the first start: settings that differ from LineageOS's own.
export PATH=/system/bin:/system/xbin
S=/system/etc/iball/slim.sh # only in the small build
[ -f $S ] && [ ! -f /data/system/iball_slim ] && sh $S && touch /data/system/iball_slim
F=/data/system/iball_defaults
[ -f $F ] && exit
settings put system accelerometer_rotation 1
settings put system accelerometer_rotation_angles 15    # all four ways up
settings put system screen_brightness_mode 0             # there is no light sensor
# LineageOS's setup assistant is not included; without these two Android blocks Home and notifications.
settings put global device_provisioned 1
settings put secure user_setup_complete 1
touch $F
