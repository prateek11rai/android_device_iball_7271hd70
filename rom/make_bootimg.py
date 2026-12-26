#!/usr/bin/env python3
"""Pack a kernel and a ramdisk into a boot image this tablet accepts.

It is an ordinary Android boot image, except that the kernel and the ramdisk
each start with MediaTek's 512-byte header. KERNEL may also be a boot image,
in which case its kernel is reused.

  make_bootimg.py pack KERNEL RAMDISK OUT [--recovery]
  make_bootimg.py ramdisk DIR OUT
  make_bootimg.py unpack IMAGE RAMDISK_OUT
  make_bootimg.py verify STOCK_IMAGE
"""
import argparse
import gzip
import hashlib
import os
import struct
import sys
from pathlib import Path

PAGE = 2048
KERNEL_ADDR, RAMDISK_ADDR = 0x10008000, 0x11000000
SECOND_ADDR, TAGS_ADDR = 0x10F00000, 0x10000100
MTK_MAGIC = 0x58881688
MTK_HEADER = 512
SLOT_KK = 16 * 1024 * 1024
SLOT_JB = 6 * 1024 * 1024


def mtk_wrap(data: bytes, name: str) -> bytes:
    head = struct.pack("<II32s", MTK_MAGIC, len(data), name.encode())
    return head.ljust(MTK_HEADER, b"\xff") + data


def mtk_unwrap(data: bytes) -> tuple[str, bytes]:
    magic, size, name = struct.unpack_from("<II32s", data)
    if magic != MTK_MAGIC or size + MTK_HEADER != len(data):
        raise ValueError("no MediaTek header")
    return name.rstrip(b"\0").decode(), data[MTK_HEADER:]


def pad(data: bytes) -> bytes:
    return data + b"\0" * (-len(data) % PAGE)


def boot_image(kernel: bytes, ramdisk: bytes, board: bytes = b"") -> bytes:
    digest = hashlib.sha1()
    for part in (kernel, ramdisk, b""):
        digest.update(part + struct.pack("<I", len(part)))
    head = struct.pack(
        "<8s10I16s512s32s", b"ANDROID!",
        len(kernel), KERNEL_ADDR, len(ramdisk), RAMDISK_ADDR, 0, SECOND_ADDR,
        TAGS_ADDR, PAGE, 0, 0, board, b"", digest.digest())
    return pad(head) + pad(kernel) + pad(ramdisk)


def split_image(image: bytes) -> tuple[bytes, bytes, bytes]:
    magic, ksize, _, rsize = struct.unpack_from("<8s3I", image)
    if magic != b"ANDROID!":
        raise ValueError("not an Android boot image")
    start = PAGE + ksize + (-ksize % PAGE)
    return image[PAGE:PAGE + ksize], image[start:start + rsize], image[48:64]


def read_kernel(path: Path) -> bytes:
    data = path.read_bytes()
    return mtk_unwrap(split_image(data)[0])[1] if data.startswith(b"ANDROID!") else data


def read_ramdisk(path: Path) -> bytes:
    data = split_image(path.read_bytes())[1]
    return mtk_unwrap(data)[1] if data.startswith(struct.pack("<I", MTK_MAGIC)) else data


def cpio_entry(name: str, mode: int, data: bytes, ino: int, rdev: tuple[int, int] = (0, 0)) -> bytes:
    raw = name.encode() + b"\0"
    fields = (ino, mode, 0, 0, 1, 0, len(data), 0, 0, *rdev, len(raw), 0)
    head = b"070701" + b"".join(b"%08x" % f for f in fields) + raw
    return head + b"\0" * (-len(head) % 4) + data + b"\0" * (-len(data) % 4)


def make_ramdisk(root: Path) -> bytes:
    # /dev/console must exist before init runs, or init has no output.
    out = [cpio_entry("dev", 0o040755, b"", 1),
           cpio_entry("dev/console", 0o020600, b"", 2, (5, 1))]
    for ino, path in enumerate(sorted(root.rglob("*")), start=3):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            out.append(cpio_entry(name, 0o120777, os.readlink(path).encode(), ino))
        elif path.is_dir():
            out.append(cpio_entry(name, 0o040755, b"", ino))
        else:
            mode = 0o100755 if os.access(path, os.X_OK) else 0o100644
            out.append(cpio_entry(name, mode, path.read_bytes(), ino))
    out.append(cpio_entry("TRAILER!!!", 0, b"", 0))
    packed = gzip.compress(b"".join(out), mtime=0)
    return packed[:9] + b"\xff" + packed[10:]  # Python versions disagree on the system named here


def verify(path: Path) -> bool:
    image = path.read_bytes()
    kernel, ramdisk, board = split_image(image)
    kname, kdata = mtk_unwrap(kernel)
    rname, rdata = mtk_unwrap(ramdisk)
    rebuilt = boot_image(mtk_wrap(kdata, kname), mtk_wrap(rdata, rname), board)
    print(f"{path.name}: {kname} {len(kdata)}, {rname} {len(rdata)}")
    return image[:len(rebuilt)] == rebuilt and not image[len(rebuilt):].strip(b"\0")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("pack")
    p.add_argument("kernel", type=Path)
    p.add_argument("ramdisk", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--recovery", action="store_true")
    p = sub.add_parser("ramdisk")
    p.add_argument("dir", type=Path)
    p.add_argument("out", type=Path)
    p = sub.add_parser("unpack")
    p.add_argument("image", type=Path)
    p.add_argument("out", type=Path)
    p = sub.add_parser("verify")
    p.add_argument("image", type=Path)
    args = parser.parse_args()

    if args.command == "verify":
        same = verify(args.image)
        print("PASS  rebuilt byte for byte" if same else "FAIL  rebuilt image differs")
        return 0 if same else 1
    if args.command == "unpack":
        args.out.write_bytes(read_ramdisk(args.image))
        return 0
    if args.command == "ramdisk":
        args.out.write_bytes(make_ramdisk(args.dir))
        return 0
    name = "RECOVERY" if args.recovery else "ROOTFS"
    image = boot_image(mtk_wrap(read_kernel(args.kernel), "KERNEL"),
                       mtk_wrap(args.ramdisk.read_bytes(), name))
    if len(image) > SLOT_KK:
        print(f"{len(image)} bytes do not fit the 16 MB slot", file=sys.stderr)
        return 1
    args.out.write_bytes(image)
    fits = "also fits" if len(image) <= SLOT_JB else "does not fit"
    print(f"{args.out}: {len(image)} bytes, {fits} the 6 MB slot of Android 4.2")
    return 0


if __name__ == "__main__":
    sys.exit(main())
