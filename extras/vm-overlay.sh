#!/bin/sh
# runs in the VM: overlay.tar = what differs between the system on the tablet and the one just assembled
set -e
B=$(cd "$(dirname "$0")/../local/port81/build" && pwd -P); sudo mkdir -p /mnt/o /mnt/n
sudo mount -o loop,ro,noload $B/system-on-tablet.img /mnt/o; sudo mount -o loop,ro,noload /work/out/system.img /mnt/n
sudo python3 -I - <<'P' > /tmp/changed
import filecmp, os
old, new = '/mnt/o', '/mnt/n'
def names(r): return {os.path.relpath(os.path.join(d, f), r) for d, _, fs in os.walk(r) for f in fs}
a, b = names(old), names(new)
def same(n):
    x, y = f'{old}/{n}', f'{new}/{n}'
    if os.path.islink(x) or os.path.islink(y): return os.path.islink(x) and os.path.islink(y) and os.readlink(x) == os.readlink(y)
    return filecmp.cmp(x, y, shallow=False)
open('/tmp/remove', 'w').write('\n'.join(sorted(a - b)) + '\n')
print('\n'.join(sorted(n for n in b if n not in a or not same(n))))
P
sudo rm -rf /tmp/ov; mkdir /tmp/ov; cp /tmp/remove /tmp/ov/.remove
sudo tar cf $B/overlay.tar --owner=0 --group=0 -C /tmp/ov .remove -C /mnt/n -T /tmp/changed
echo changed:; cat /tmp/changed; echo removed:; cat /tmp/remove; sudo umount /mnt/o /mnt/n; ls -l $B/overlay.tar
