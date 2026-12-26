#!/bin/sh
# runs in the VM: copy the ROM's files out, keeping owners, modes and SELinux labels
set -e
B=$(cd "$(dirname "$0")/../../local/base-bacon" && pwd -P)
sudo mkdir -p /work/base /mnt/b
[ -f /work/base.img ] || sudo cp --sparse=always $B/system.img /work/base.img
mountpoint -q /mnt/b || sudo mount -o loop,ro,noload /work/base.img /mnt/b
sudo du -sh /mnt/b; ls /mnt/b; ls /mnt/b/vendor /mnt/b/vendor/lib/hw /mnt/b/lib/hw /mnt/b/vendor/bin/hw /mnt/b/etc/init /mnt/b/vendor/etc/init 2>/dev/null
sudo du -sm /mnt/b/app/* /mnt/b/priv-app/* | sort -rn | head -40
