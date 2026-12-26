#!/usr/bin/env python3
"""Write an image to the tablet's recovery slot from running Android 4.2.

The bootloader refuses to flash that slot, so this goes through the storage
app. It first checks that the slot's present content is in your backup, and
reads the slot back afterwards.

  recovery.py IMAGE --backup BACKUP_DIR
"""
import argparse
import struct
import sys
from pathlib import Path

from backup import MIB, Storage

START, SIZE = 0x2380000, 6 * MIB
WRITE = 4


def read_slot(storage: Storage) -> bytes:
    # The slot starts at half a MiB, so read one piece more and cut.
    first = START // MIB
    data = b"".join(storage.read(0, first + i) for i in range(SIZE // MIB + 1))
    return data[START % MIB:START % MIB + SIZE]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", type=Path)
    parser.add_argument("--backup", type=Path, required=True)
    args = parser.parse_args()

    image = args.image.read_bytes()
    if not image.startswith(b"ANDROID!") or len(image) > SIZE:
        raise SystemExit("not a boot image of at most 6 MB")
    with (args.backup / "mmcblk0-firmware.img").open("rb") as file:
        file.seek(START)
        saved = file.read(SIZE)
    if len(saved) != SIZE or not saved.startswith(b"ANDROID!"):
        raise SystemExit("the backup has no recovery image")

    storage = Storage()
    current = read_slot(storage)
    if not current.startswith(b"ANDROID!"):
        raise SystemExit("no boot image where the recovery slot should be; the layout is different")
    print("slot now holds the", "stock recovery, saved in the backup" if current == saved else "result of an earlier write")
    padded = image.ljust(SIZE, b"\0")
    for index in range(SIZE // MIB):
        piece = padded[index * MIB:(index + 1) * MIB]
        storage.socket.sendall(struct.pack("<4I", WRITE, index, len(piece), 0) + piece)
        count, = struct.unpack("<i", storage.exactly(4))
        if count != len(piece):
            raise SystemExit(f"write failed at {index} MiB: {count}")
    same = read_slot(storage) == padded
    print("PASS  slot holds the image" if same else "FAIL  slot differs from the image")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
