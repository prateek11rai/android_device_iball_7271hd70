#!/system/bin/sh
# Lock everything except the shared storage, then make the data file system once.
export PATH=/system/bin:/system/xbin
D=/hostfs/iball81
for p in "" p1 p2 p3 p4 p5 p6 p7 boot0 boot1; do
    blockdev --setro /dev/block/mmcblk0$p
done
if [ ! -f $D/data.ok ]; then
    mke2fs -q -F -t ext4 -b 4096 -m 0 -O ^64bit,^metadata_csum $D/data.img && touch $D/data.ok
fi
echo 419430400 > /sys/block/zram0/disksize && mkswap /dev/block/zram0 && swapon /dev/block/zram0
