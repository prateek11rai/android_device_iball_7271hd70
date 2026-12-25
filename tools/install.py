#!/usr/bin/env python3
"""Install LineageOS on the tablet's own storage, through the rescue system.

  install.py BUILD_DIR --backup BACKUP_DIR --replace-android   first time: replaces Android 4.2 and erases all files
  install.py BUILD_DIR                                         again: new system, apps and files stay
  install.py BUILD_DIR --wipe                                  again: and erase apps and files
  install.py BUILD_DIR --check                                 only the checks, nothing is written

BUILD_DIR holds boot.img and system.img. The rescue system has to be in the
recovery slot (tools/recovery.py). The boot slot is written first: should the
rest be cut short, the tablet comes back to the rescue system by itself.
"""
import argparse
import gzip
import hashlib
import struct
import subprocess
import sys
import time
from pathlib import Path

DISK = "/dev/block/mmcblk0"
SECTOR = 512
BOOT, SLOT = 0x1D80000, 6 << 20
SYSTEM, SYSTEM_SIZE = DISK + "p5", 870400 * 1024
EBR1, EBR2 = 0x80000, 0x3300000
DATA_ENTRY = 446 + 2 * 16  # third entry of EBR1
# Sectors: Android 4.2 has 2.5 GB for apps, then 3.7 GB for files. One 6.2 GB area replaces both.
APPS, FILES = 0x500000, 0x757400
MKE2FS = "mke2fs -q -F -t ext4 -b 4096 -m 0 -O ^64bit,^metadata_csum"


def adb(*args: str, data: bytes | None = None, timeout: float = 60) -> bytes:
    done = subprocess.run(["adb", *args], input=data, capture_output=True, timeout=timeout)
    if done.returncode:
        raise SystemExit(f"adb {args[0]} failed: {(done.stderr or done.stdout).decode(errors='replace').strip()}")
    return done.stdout


def shell(command: str, timeout: float = 60) -> str:
    return adb("shell", command, timeout=timeout).decode().strip()


def answers(command: str) -> bool:
    try:
        return subprocess.run(["adb", "shell", command], capture_output=True, timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def wait(command: str, seconds: int, what: str) -> None:
    start = time.monotonic()
    restarted = False
    while time.monotonic() - start < seconds:
        if answers(command):
            print(f"{what} after {time.monotonic() - start:.0f} s")
            return
        # The computer's adb server sometimes misses the tablet coming back.
        if not restarted and time.monotonic() - start > 25:
            subprocess.run(["adb", "kill-server"], capture_output=True)
            restarted = True
        time.sleep(2)
    raise SystemExit(f"{what}: not within {seconds} s")


def read(offset: int, size: int) -> bytes:
    data = adb("exec-out", f"dd if={DISK} bs={SECTOR} skip={offset // SECTOR} count={size // SECTOR} 2>/dev/null")
    if len(data) != size:
        raise SystemExit(f"read {len(data)} of {size} bytes at {offset:#x}")
    return data


def write(offset: int, data: bytes, what: str) -> None:
    if len(data) % SECTOR:
        raise ValueError("whole sectors only")
    adb("exec-in", f"dd of={DISK} bs={SECTOR} seek={offset // SECTOR} conv=notrunc 2>/dev/null; sync", data=data)
    shell("sync; echo 3 > /proc/sys/vm/drop_caches")
    if read(offset, len(data)) != data:
        raise SystemExit(f"FAIL  {what} differs after writing")
    print(f"PASS  {what} written and read back")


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


def check_backup(folder: Path, live: dict[int, bytes]) -> None:
    image = next((p for p in (folder / "mmcblk0.img", folder / "full/mmcblk0.img") if p.exists()), None)
    size = int(shell(f"cat /sys/block/mmcblk0/size")) * SECTOR
    if image is None or image.stat().st_size != size:
        raise SystemExit("no copy of the whole storage in the backup folder; make one with tools/backup.py")
    with image.open("rb") as file:
        for offset, data in live.items():
            file.seek(offset)
            if file.read(len(data)) != data:
                raise SystemExit(f"the backup is from another tablet, or older than a change at {offset:#x}")
    print("PASS  backup of the whole storage belongs to this tablet")


def write_system(image: Path) -> None:
    raw = image.read_bytes()
    want = hashlib.sha256(raw).hexdigest()
    packed = gzip.compress(raw, 1)
    del raw
    adb("exec-in", f"gunzip -c | dd of={SYSTEM} bs=1M 2>/dev/null; sync", data=packed, timeout=600)
    shell("echo 3 > /proc/sys/vm/drop_caches")
    got = shell(f"sha256sum {SYSTEM}", timeout=300).split()[0]
    if got != want:
        raise SystemExit("FAIL  system differs after writing; run this again")
    print("PASS  system written and read back")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", type=Path)
    parser.add_argument("--backup", type=Path)
    parser.add_argument("--replace-android", action="store_true")
    parser.add_argument("--wipe", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    boot, system = (args.build / "boot.img").read_bytes(), args.build / "system.img"
    if not boot.startswith(b"ANDROID!") or len(boot) > SLOT or system.stat().st_size != SYSTEM_SIZE:
        raise SystemExit("boot.img or system.img has the wrong size or type")

    if not answers("test -e /sbin/rescue.sh"):
        subprocess.run(["adb", "reboot", "recovery"], check=True)
        time.sleep(8)
        wait("test -e /sbin/rescue.sh", 90, "rescue system")
    shell("touch /tmp/alive")
    battery = int(shell("cat /sys/class/power_supply/battery/capacity"))
    if battery < 30:
        raise SystemExit(f"battery at {battery} %, charge to 30 % first")

    old = {0: read(0, SECTOR), EBR1: read(EBR1, SECTOR), EBR2: read(EBR2, SECTOR)}
    slot = read(BOOT, SLOT)
    if not slot.startswith(b"ANDROID!"):
        raise SystemExit("no boot image where the boot slot should be; the layout is different")
    one, two, done = merged(old[EBR1], old[EBR2])
    print("PASS  partition tables are", "ours already" if done else "the ones of Android 4.2")
    if not done:
        if args.backup is None:
            raise SystemExit("the first installation needs --backup")
        check_backup(args.backup, {**old, BOOT: slot})
    if args.check:
        print("only checked, nothing written")
        return 0
    if not done and not args.replace_android:
        raise SystemExit("this replaces Android 4.2 and erases every file on the tablet; say so with --replace-android")

    write(BOOT, boot.ljust(SLOT, b"\0"), "boot slot")
    if not done:
        # EBR2 first: until EBR1 follows, the kernel only misses the last area.
        write(EBR2, two, "second partition table")
        write(EBR1, one, "first partition table")
        shell(f"blockdev --rereadpt {DISK}")
        if int(shell("cat /sys/block/mmcblk0/mmcblk0p7/size")) != APPS + FILES:
            raise SystemExit("the kernel does not see the new area; run this again")
    write_system(system)
    if not done or args.wipe:
        shell(f"{MKE2FS} -L cache {DISK}p6 && {MKE2FS} -L data {DISK}p7 && sync", timeout=300)
        print("PASS  apps and files start empty")
    shell("sync")
    subprocess.run(["adb", "shell", "restart"], capture_output=True)
    time.sleep(8)
    wait('[ "$(getprop sys.boot_completed)" = 1 ]', 480, "LineageOS started")
    return 0


if __name__ == "__main__":
    sys.exit(main())
