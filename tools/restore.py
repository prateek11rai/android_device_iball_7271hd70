#!/usr/bin/env python3
"""Put the original Android 4.2 back from a backup of the whole storage.

  restore.py BACKUP/mmcblk0.img --check   compare only, nothing is written
  restore.py BACKUP/mmcblk0.img           write back the system; apps and settings start empty
  restore.py BACKUP/mmcblk0.img --apps    also the apps and settings, exactly as copied

The backup is made while Android runs, so its apps area is a mix of moments and
Android may hang while starting with --apps. An empty one is like a factory
reset; files in the shared storage come back either way. USB debugging is off
after that: turn it on by hand once to reach the tablet over USB again
(Settings, About tablet, tap Build number 7 times, Developer options).

It works through the rescue system and leaves that in the recovery slot, so the
tablet can be repaired or changed again; --recovery-too puts the original
recovery back as well, as the last step. The first bootloader (boot0) is never
written by these tools, so it needs no restoring. A run that was cut short can
be started again.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

from install import (
    DISK,
    PIECE,
    RECOVERY,
    SLOT,
    adb,
    answers,
    md5,
    put,
    shell,
    sums,
    wait,
)

FINE = 2  # the first parts hold the bootloader and calibration: only write what differs there
BLOCK = 64 << 10
CACHE, FILES_START = 0x38F80000, 0xE0D80000  # cache and apps lie between these
# The features Android 4.2 used itself; the last MB of the area stays free as before.
FORMAT = "-q -F -t ext4 -b 4096 -I 256 -m 0 -O none,has_journal,resize_inode,filetype,extent,sparse_super,large_file"
APPS_BLOCKS = 655104


def changes(at: int, data: bytes) -> list[tuple[int, int]]:
    """Areas that differ from the tablet, without the recovery slot."""
    live = adb("exec-out", f"dd if={DISK} bs=512 skip={at // 512} count={len(data) // 512} 2>/dev/null", timeout=120)
    if len(live) != len(data):
        raise SystemExit("could not read the start-up area")
    areas: list[tuple[int, int]] = []
    for i in range(0, len(data), BLOCK):
        if data[i:i + BLOCK] == live[i:i + BLOCK] or RECOVERY <= at + i < RECOVERY + SLOT:
            continue
        if areas and areas[-1][1] == at + i:
            areas[-1] = (areas[-1][0], at + i + BLOCK)
        else:
            areas.append((at + i, at + i + BLOCK))
    print("  start-up area, changed:", *(f"{a:#x}-{b:#x}" for a, b in areas))
    return areas


def empty_apps() -> None:
    """Like a factory reset."""
    shell(f"mke2fs {FORMAT} -L cache {DISK}p6 && mke2fs {FORMAT} {DISK}p7 {APPS_BLOCKS} && sync", timeout=300)
    print("PASS  apps and settings start empty")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--apps", action="store_true")
    parser.add_argument("--recovery-too", action="store_true")
    args = parser.parse_args()

    if not answers("test -e /sbin/rescue.sh"):
        subprocess.run(["adb", "reboot", "recovery"], check=True)
        time.sleep(8)
        wait("test -e /sbin/rescue.sh", 90, "rescue system")
    size = args.image.stat().st_size
    if size != int(shell("cat /sys/block/mmcblk0/size")) * 512:
        raise SystemExit("the backup has another size than the tablet's storage")

    start = time.monotonic()
    count = (size + PIECE - 1) // PIECE
    # Without --apps the area between is emptied anyway: no need to compare or write it.
    wanted = [i for i in range(count) if args.apps or i * PIECE < CACHE or (i + 1) * PIECE > FILES_START]
    gap = next((k for k, i in enumerate(wanted) if k != i), len(wanted))
    live = dict(zip(wanted[:gap], sums(0, gap), strict=True))
    if wanted[gap:]:
        live |= dict(zip(wanted[gap:], sums(wanted[gap] * PIECE, len(wanted) - gap), strict=True))
    with args.image.open("rb") as file:
        differ: list[int] = []
        for i in wanted:
            file.seek(i * PIECE)
            if md5(file.read(PIECE)) != live[i]:
                differ.append(i)
        print(f"{len(differ)} of {len(wanted)} parts of 32 MB differ from the backup ({time.monotonic() - start:.0f} s)", flush=True)
        if args.check:
            return 0
        # Last parts first and the start-up area at the end: until then the rescue system stays reachable.
        for done, index in enumerate(reversed(differ), 1):
            file.seek(index * PIECE)
            data = file.read(PIECE)
            at = index * PIECE
            for a, b in changes(at, data) if index < FINE else [(at, at + len(data))]:
                put(a, data[a - at:b - at])
            print(f"PASS  part {index} written and read back, {done} of {len(differ)}", flush=True)
        if args.recovery_too:
            file.seek(RECOVERY)
            put(RECOVERY, file.read(SLOT))
            print("PASS  original recovery written and read back")
    if not args.apps:
        shell(f"blockdev --rereadpt {DISK}")
        empty_apps()
    subprocess.run(["adb", "shell", "restart"], check=False, capture_output=True)
    if not args.apps:
        print("The tablet now starts Android 4.2 for the first time, which takes a few minutes. USB debugging is off.")
        return 0
    time.sleep(8)
    wait('[ "$(getprop sys.boot_completed)" = 1 ]', 300, "original Android started")
    print(shell("getprop ro.build.display.id"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
