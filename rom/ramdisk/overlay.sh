#!/system/bin/sh
# Small fixes without copying the whole system file again: overlay.tar is
# unpacked over /system, then the paths listed in its .remove are deleted.
export PATH=/system/bin:/system/xbin
T=/hostfs/iball81/overlay.tar
[ -f $T ] || exit 0
cd /system && tar xf $T && rm -f $T
while read path; do [ -n "$path" ] && rm -rf "/system/$path"; done < .remove
rm -f .remove
