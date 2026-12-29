#!/usr/bin/env python3
"""Install LineageOS on the tablet's own storage, through the rescue system.

  install.py BUILD_DIR --backup BACKUP_DIR --replace-android   first time: replaces Android 4.2 and erases all files
  install.py BUILD_DIR                                         again: new system, apps and files stay
  install.py BUILD_DIR --wipe                                  again: and erase apps and files
  install.py BUILD_DIR --backup BACKUP_DIR                     again: and give the 3G modem its files, see modem.py
  install.py ... --backup BACKUP_DIR --signal-only             3G without calls, SMS and mobile data
  install.py ... --usb-debugging                               for a release: turn it on, for this computer only
  install.py BUILD_DIR --check                                 only the checks, nothing is written
  install.py BUILD_DIR --kernel-only                           again: only the boot slot (kernel and first start-up files)
  install.py BUILD_DIR --rescue-only                           only a new rescue system

BUILD_DIR holds boot.img and system.img. The rescue system has to be in the
recovery slot (install/recovery.py). The boot slot is written first: should the
rest be cut short, the tablet comes back to the rescue system by itself.
"""
import argparse
import gzip
import hashlib
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import logo

DISK = "/dev/block/mmcblk0"
SECTOR = 512
BOOT, RECOVERY, SLOT = 0x1D80000, 0x2380000, 6 << 20
SYSTEM_START, SYSTEM_SIZE = 0x3D80000, 870400 * 1024
PIECE = 32 << 20
EBR1, EBR2 = 0x80000, 0x3300000
DATA_ENTRY = 446 + 2 * 16  # third entry of EBR1
# Sectors: Android 4.2 has 2.5 GB for apps, then 3.7 GB for files. One 6.2 GB area replaces both.
APPS, FILES = 0x500000, 0x757400
USB_RESET = Path(__file__).resolve().parent.parent / "local/usbreset"  # built from install/usbreset.c
ADB_KEY = Path.home() / ".android/adbkey.pub"
MKE2FS = "mke2fs -q -F -t ext4 -b 4096 -m 0 -O ^64bit,^metadata_csum"


def adb(*args: str, timeout: float = 60) -> bytes:
    """Every command here can safely run twice, so a lost USB connection is not the end."""
    for _ in range(10):
        try:
            done = subprocess.run(["adb", *args], check=False, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            done = None
        if done and not done.returncode:
            return done.stdout
        if done and answers("true"):
            break
        print(f"  {time.strftime('%T')} USB connection lost during {args[0]} {args[-1][:50]!r}", flush=True)
        find_again()
        wait("test -e /sbin/rescue.sh", 180, "  connected again", pause=6)
    raise SystemExit(f"adb {args[0]} failed: {(done.stderr or done.stdout).decode(errors='replace').strip() if done else 'no answer'}")


def shell(command: str, timeout: float = 60) -> str:
    """Run in the rescue system; stops when the command fails."""
    return adb("shell", command, timeout=timeout).decode().strip()


def answers(command: str) -> bool:
    # Android 4.2's adb reports success for everything, so the answer has to come as text.
    try:
        done = subprocess.run(["adb", "shell", f"{command} && echo it-is-so"], check=False, capture_output=True, timeout=10)
        return b"it-is-so" in done.stdout
    except subprocess.TimeoutExpired:
        return False


def find_again() -> None:
    """A Mac may miss the tablet coming back: look at the port and start its adb server again."""
    subprocess.run(["adb", "kill-server"], check=False, capture_output=True)
    if USB_RESET.exists():
        subprocess.run([USB_RESET], check=False, capture_output=True, timeout=30)


def wait(command: str, seconds: int, what: str, pause: int = 25) -> None:
    start = time.monotonic()
    nudge = start + pause
    while time.monotonic() - start < seconds:
        if answers(command):
            print(f"{what} after {time.monotonic() - start:.0f} s", flush=True)
            return
        if time.monotonic() > nudge and not answers("true"):
            find_again()
            nudge = time.monotonic() + pause
        time.sleep(2)
    raise SystemExit(f"{what}: not within {seconds} s")


def read(offset: int, size: int) -> bytes:
    data = adb("exec-out", f"dd if={DISK} bs={SECTOR} skip={offset // SECTOR} count={size // SECTOR} 2>/dev/null")
    if len(data) != size:
        raise SystemExit(f"read {len(data)} of {size} bytes at {offset:#x}")
    return data


def md5(data: bytes) -> str:
    return hashlib.md5(data, usedforsecurity=False).hexdigest()


def put(offset: int, data: bytes) -> None:
    """Write whole sectors, at most 32 MB at once, and read them back from the storage."""
    if len(data) % SECTOR or offset % SECTOR or len(data) > PIECE:
        raise ValueError("whole sectors, at most 32 MB")
    # adb push, not a pipe: this adbd treats piped data as typed text and cuts it short.
    with tempfile.NamedTemporaryFile() as file:
        file.write(gzip.compress(data, 1))
        file.flush()
        adb("push", file.name, "/tmp/piece.gz", timeout=120)
    area = f"bs={SECTOR} count={len(data) // SECTOR}"
    # a damaged transfer stops at gunzip, before the storage is touched
    shell("rm -f /tmp/piece; gunzip -c /tmp/piece.gz > /tmp/piece", timeout=60)
    if shell("md5sum /tmp/piece").split()[0] != md5(data):
        raise SystemExit("the transfer to the tablet was damaged; run this again")
    shell(f"dd if=/tmp/piece of={DISK} {area} seek={offset // SECTOR} conv=notrunc,fsync 2>/dev/null"
          " && touch /tmp/alive && echo 3 > /proc/sys/vm/drop_caches", timeout=120)
    got = shell(f"dd if={DISK} {area} skip={offset // SECTOR} 2>/dev/null | md5sum", timeout=120).split()[0]
    if got != md5(data):
        raise SystemExit(f"FAIL  {offset:#x} differs after writing; run this again")


def write(offset: int, data: bytes, what: str) -> None:
    put(offset, data)
    print(f"PASS  {what} written and read back", flush=True)


def sums(offset: int, count: int) -> list[str]:
    """MD5 of that many 32 MB pieces of the storage."""
    script = f"""i=0; while [ $i -lt {count} ]; do dd if={DISK} bs=1M skip=$(({offset >> 20} + i * {PIECE >> 20})) count={PIECE >> 20} 2>/dev/null | md5sum
touch /tmp/alive; i=$((i + 1)); done"""
    if offset % (1 << 20):
        script = script.replace(f"bs=1M skip=$(({offset >> 20} + i * {PIECE >> 20})) count={PIECE >> 20}",
                                f"bs=512K skip=$(({offset >> 19} + i * {PIECE >> 19})) count={PIECE >> 19}")
    found = [line.split()[0] for line in shell(script, timeout=1500).splitlines()]
    if len(found) != count:
        raise SystemExit(f"only {len(found)} of {count} parts could be read; run this again")
    return found


def merged(ebr1: bytes, ebr2: bytes) -> tuple[bytes, bytes, bool]:
    """The two tables with one area for apps and files, and whether they were like that already."""
    size, = struct.unpack_from("<I", ebr1, DATA_ENTRY + 12)
    start, = struct.unpack_from("<I", ebr1, DATA_ENTRY + 8)
    if ebr1[510:] != b"\x55\xaa" or ebr2[510:] != b"\x55\xaa" or start != 0x206800 or size not in (APPS, APPS + FILES):
        raise SystemExit("the partition tables are not the ones of this tablet's Android 4.2")
    one = bytearray(ebr1)
    struct.pack_into("<I", one, DATA_ENTRY + 12, APPS + FILES)
    two = bytearray(ebr2)
    two[446:446 + 16] = bytes(16)
    return bytes(one), bytes(two), size == APPS + FILES


def check_backup(folder: Path, live: dict[int, bytes], boot: bytes) -> None:
    """Is it this tablet's? An installation that was cut short has changed a part already, so sectors of ours are fine too."""
    image = next((p for p in (folder / "mmcblk0.img", folder / "full/mmcblk0.img") if p.exists()), None)
    size = int(shell("cat /sys/block/mmcblk0/size")) * SECTOR
    if image is None or image.stat().st_size != size:
        raise SystemExit("no copy of the whole storage in the backup folder; make one with install/backup.py")
    saved: dict[int, bytes] = {}
    with image.open("rb") as file:
        for offset, data in live.items():
            file.seek(offset)
            saved[offset] = file.read(len(data))
    one, two, _ = merged(saved[EBR1], saved[EBR2])
    ours = saved | {EBR1: one, EBR2: two, BOOT: boot.ljust(SLOT, b"\0")}
    for offset, data in live.items():
        for at in range(0, len(data), SECTOR):
            if data[at:at + SECTOR] not in (saved[offset][at:at + SECTOR], ours[offset][at:at + SECTOR]):
                raise SystemExit(f"the backup is from another tablet, or older than a change at {offset + at:#x}")
    print("PASS  backup of the whole storage belongs to this tablet")


def old_apps() -> bool:
    """Does the area for apps still hold Android 4.2's file system? That one is smaller, it ends before the files."""
    top = adb("exec-out", f"dd if={DISK}p7 bs=1024 skip=1 count=1 2>/dev/null")
    magic, = struct.unpack_from("<H", top, 56)
    blocks, = struct.unpack_from("<I", top, 4)
    size, = struct.unpack_from("<I", top, 24)
    return magic == 0xEF53 and blocks * (1024 << size) <= APPS * SECTOR


def write_system(image: Path) -> None:
    count = SYSTEM_SIZE // PIECE + 1
    live = sums(SYSTEM_START, count)
    with image.open("rb") as file:
        pieces = [(i, file.read(PIECE)) for i in range(count)]
    # the last piece is shorter, and its sum on the tablet covers what follows: always write it
    todo = [(i, data) for i, data in pieces if data and (len(data) < PIECE or md5(data) != live[i])]
    for index, data in todo:
        put(SYSTEM_START + index * PIECE, data)
    print(f"PASS  system: {len(todo)} of {count} parts written and read back", flush=True)


def modem_files(backup: Path, signal_only: bool) -> None:
    """3G needs this tablet's own firmware settings, see modem.py. Android is not running now, so nothing uses them."""
    from modem import collect, pack

    folder = next(p for p in (backup, backup / "full") if (p / "mmcblk0.img").exists())
    files = collect(folder / "mmcblk0.img") | {"modem/mode": b"signal\n" if signal_only else b"all\n"}
    with tempfile.NamedTemporaryFile() as file:
        file.write(pack(files))
        file.flush()
        adb("push", file.name, "/tmp/modem.tar", timeout=120)
    shell(f"mkdir -p /mnt/data && {{ grep -q ' /mnt/data ' /proc/mounts || mount -t ext4 {DISK}p7 /mnt/data; }}")
    # the folder itself belongs to Android's system user
    shell("mkdir -p /mnt/data/nvram && chown 1000:1000 /mnt/data/nvram && chmod 771 /mnt/data/nvram && "
          "rm -rf /mnt/data/modem /mnt/data/nvram/md && tar xf /tmp/modem.tar -C /mnt/data && rm /tmp/modem.tar && sync")
    there = dict(reversed(line.split(maxsplit=1)) for line in
                 shell("cd /mnt/data && find modem nvram -type f -print0 | xargs -0 md5sum").splitlines())
    if any(there.get(name) != md5(content) for name, content in files.items()):
        raise SystemExit("the modem's files arrived damaged; run this again")
    shell("umount /mnt/data")
    print(f"PASS  {len(files)} files for the 3G modem and the radio chip copied from the backup")


def label_again() -> None:
    """Files from here have no SELinux label, and Android skips a storage it has labelled before. This makes it look again."""
    shell(f"mkdir -p /mnt/data /system; mount -t ext4 -o ro {DISK}p5 /system && mount -t ext4 {DISK}p7 /mnt/data")
    shell("/system/bin/toybox setfattr -x security.restorecon_last /mnt/data 2>/dev/null; "
          "! /system/bin/toybox getfattr -d /mnt/data | grep -q restorecon_last")
    shell("sync; umount /mnt/data; umount /system")


def read_apps_again() -> None:
    """Android remembers what each app contains and looks at its folder's date only, which is the same in every build."""
    shell(f"mkdir -p /mnt/data && mount -t ext4 {DISK}p7 /mnt/data")
    shell("rm -rf /mnt/data/system/package_cache; sync; test ! -e /mnt/data/system/package_cache && umount /mnt/data")
    print("PASS  Android will read its apps again")


def usb_debugging() -> None:
    """A release has it off, and Android asks on its screen before it lets a computer in. This answers for this one."""
    adb("push", str(ADB_KEY), "/tmp/adb_keys")
    shell(f"mkdir -p /mnt/data && {{ grep -q ' /mnt/data ' /proc/mounts || mount -t ext4 {DISK}p7 /mnt/data; }}")
    # init corrects the folders' owners and SELinux labels when it starts
    shell("cd /mnt/data && mkdir -p property misc/adb && chmod 700 property && printf adb > property/persist.sys.usb.config && "
          "chmod 600 property/persist.sys.usb.config && { grep -qxFf /tmp/adb_keys misc/adb/adb_keys 2>/dev/null || "
          "cat /tmp/adb_keys >> misc/adb/adb_keys; } && chown 1000:2000 misc/adb misc/adb/adb_keys && chmod 640 misc/adb/adb_keys")
    there = shell("cat /mnt/data/misc/adb/adb_keys")
    shell("sync; umount /mnt/data")
    if ADB_KEY.read_text().strip() not in there:
        raise SystemExit("this computer's key didn't arrive; run this again")
    print("PASS  USB debugging is on, for this computer")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", type=Path)
    parser.add_argument("--backup", type=Path)
    parser.add_argument("--replace-android", action="store_true")
    parser.add_argument("--signal-only", action="store_true")
    parser.add_argument("--wipe", action="store_true")
    parser.add_argument("--usb-debugging", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--kernel-only", action="store_true")
    parser.add_argument("--rescue-only", action="store_true")
    args = parser.parse_args()

    boot, system = (args.build / "boot.img").read_bytes(), args.build / "system.img"
    if not boot.startswith(b"ANDROID!") or len(boot) > SLOT or system.stat().st_size != SYSTEM_SIZE:
        raise SystemExit("boot.img or system.img has the wrong size or type")
    if args.usb_debugging and not ADB_KEY.exists():
        raise SystemExit(f"{ADB_KEY} is missing; adb makes it when it starts")

    if not answers("test -e /sbin/rescue.sh"):
        for _ in range(3):
            if not subprocess.run(["adb", "reboot", "recovery"], check=False).returncode:
                break
            find_again()
            time.sleep(8)
        time.sleep(8)
        wait("test -e /sbin/rescue.sh", 90, "rescue system")
    shell("touch /tmp/alive")
    if shell("id -u") != "0" or "tmpfs /tmp" not in shell("cat /proc/mounts"):
        raise SystemExit("this is not the rescue system")
    battery = int(shell("cat /sys/class/power_supply/battery/capacity"))
    if battery < 30:
        raise SystemExit(f"battery at {battery} %, charge to 30 % first")

    old = {0: read(0, SECTOR), EBR1: read(EBR1, SECTOR), EBR2: read(EBR2, SECTOR)}
    slot = read(BOOT, SLOT)
    if not slot.startswith(b"ANDROID!"):
        raise SystemExit("no boot image where the boot slot should be; the layout is different")
    one, two, tables = merged(old[EBR1], old[EBR2])
    print("PASS  partition tables are", "ours already" if tables else "the ones of Android 4.2")
    done = tables and not old_apps()
    if not done:
        if tables:
            print("The first installation was cut short, so it starts again")
        if args.backup is None:
            raise SystemExit("the first installation needs --backup")
        check_backup(args.backup, {**old, BOOT: slot}, boot)
    if args.check:
        print("only checked, nothing written")
        return 0
    if not done and not args.replace_android:
        raise SystemExit("this replaces Android 4.2 and erases every file on the tablet; say so with --replace-android")

    if args.rescue_only:
        image = (args.build / "rescue.img").read_bytes()
        if not image.startswith(b"ANDROID!") or len(image) > SLOT:
            raise SystemExit("rescue.img has the wrong size or type")
        write(RECOVERY, image.ljust(SLOT, b"\0"), "rescue system")
        subprocess.run(["adb", "shell", "restart", "recovery"], check=False, capture_output=True)
        time.sleep(8)
        wait("test -e /sbin/rescue.sh", 90, "new rescue system")
        return 0

    if args.kernel_only and not done:
        raise SystemExit("--kernel-only needs LineageOS on the tablet already")
    write(BOOT, boot.ljust(SLOT, b"\0"), "boot slot")
    if not tables:
        # EBR2 first: until EBR1 follows, the kernel only misses the last area.
        write(EBR2, two, "second partition table")
        write(EBR1, one, "first partition table")
        shell(f"blockdev --rereadpt {DISK}")
        if int(shell("cat /sys/block/mmcblk0/mmcblk0p7/size")) != APPS + FILES:
            raise SystemExit("the kernel does not see the new area; run this again")
    if not args.kernel_only:
        write_system(system)
        try:
            logo.replace()
        except (SystemExit, subprocess.CalledProcessError) as error:  # only pictures: the rest goes on
            print(f"SKIP  start-up pictures: {error}")
    if not done or args.wipe:
        shell(f"{MKE2FS} -L cache {DISK}p6 && {MKE2FS} -L data {DISK}p7 && sync", timeout=300)
        print("PASS  apps and files start empty")
    elif not args.kernel_only:
        read_apps_again()
    if args.backup and not args.kernel_only:
        modem_files(args.backup, args.signal_only)
    if args.usb_debugging:
        usb_debugging()
    if args.usb_debugging or args.backup:
        label_again()
    shell("sync")
    subprocess.run(["adb", "shell", "restart"], check=False, capture_output=True)
    time.sleep(8)
    silent = (args.build / "COMMIT").exists() and not args.usb_debugging  # a release: perhaps no USB debugging
    try:
        wait('[ "$(getprop sys.boot_completed)" = 1 ]', 200 if silent else 480, "LineageOS started", pause=60)
    except SystemExit:
        if not silent:
            raise
        print("Everything is written. USB debugging is off, so the start can't be seen from here: look at the tablet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
