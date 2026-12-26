#!/usr/bin/env python3
"""Apply a bsdiff patch, e.g. LineageOS's recovery-from-boot.p.

  bspatch.py BOOT_IMAGE PATCH OUT SHA1
"""
import bz2
import hashlib
import sys
from pathlib import Path


def number(raw: bytes) -> int:
    value = int.from_bytes(raw, "little") & ~(1 << 63)
    return -value if raw[7] & 0x80 else value


def bspatch(old: bytes, patch: bytes) -> bytes:
    if patch[:8] != b"BSDIFF40":
        raise SystemExit("not a bsdiff patch")
    control_len, diff_len, size = (number(patch[i:i + 8]) for i in (8, 16, 24))
    control = bz2.BZ2Decompressor().decompress(patch[32:32 + control_len])
    diff = bz2.BZ2Decompressor().decompress(patch[32 + control_len:32 + control_len + diff_len])
    extra = bz2.BZ2Decompressor().decompress(patch[32 + control_len + diff_len:])
    out = bytearray()
    at = d = e = 0
    for i in range(0, len(control), 24):
        add, copy, seek = (number(control[i + k:i + k + 8]) for k in (0, 8, 16))
        source = old[at:at + add].ljust(add, b"\0")
        out += bytes((a + b) & 255 for a, b in zip(source, diff[d:d + add]))
        out += extra[e:e + copy]
        d, e, at = d + add, e + copy, at + add + seek
    if len(out) != size:
        raise SystemExit("wrong size after a patch step")
    return bytes(out)


def main() -> int:
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    result = bspatch(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes())
    Path(sys.argv[3]).write_bytes(result)
    same = hashlib.sha1(result).hexdigest() == sys.argv[4]
    print("PASS  checksum matches" if same else "FAIL  checksum differs")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
