#!/system/bin/sh
# Once, on the first start: settings that differ from LineageOS's own.
export PATH=/system/bin:/system/xbin
F=/data/system/iball_defaults
[ -f $F ] && exit
settings put system accelerometer_rotation 1
settings put system accelerometer_rotation_angles 15    # all four ways up
touch $F
