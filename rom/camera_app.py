"""Fit LineageOS's camera app (Snap) to a 7 inch screen that isn't 16:9.

The app assumes a phone. On this tablet its shutter button lay under the
navigation bar, the picture left stripes at the sides, and it closed when a
photo was taken before the tablet had been held up once. This changes sizes and
single instructions. The package keeps its first signature, the only one
Android looks at for apps in the system image.
"""
import hashlib
import re
import struct
import zlib
from pathlib import Path

from apk import repack, set_values

# dp. The buttons under the picture share one line, 70 pixels in from the bar.
SIZES = {"shutter_offset": 36, "preview_top_margin": 66, "preview_bottom_margin": 94}


def one(pattern: bytes, data: bytes, what: str) -> re.Match[bytes]:
    found = list(re.finditer(pattern, data, re.DOTALL))
    if len(found) != 1:
        raise SystemExit(f"camera app: {what} is there {len(found)} times, not once")
    return found[0]


def set_sizes(table: bytearray) -> None:
    set_values(table, 5, {name: size << 8 | 1 for name, size in SIZES.items()})  # 5: a size, 1: in dp


def patch_code(dex: bytearray) -> None:
    # calculateMargins: the bars take a quarter of the screen, right for 16:9. A sixth leaves room for a
    # 4:3 picture over the whole width. Twice each in the photo, video and two panorama screens.
    quarter = re.compile(rb"\xdb(.)(.)\x04(\xb2.\x90...\xb3.\x59...\xdb..)\x04(\x52...\xb1.\x59...\x0e\x00)", re.DOTALL)
    dex[:], count = quarter.subn(lambda m: b"\xdb" + m[1] + m[2] + b"\x06" + m[3] + b"\x06" + m[4], bytes(dex))
    if count != 4:
        raise SystemExit(f"camera app: {count} margin calculations, not 4")

    # layoutPreview: a 16:9 picture was made narrower until its length fitted. Always keep the full width
    # and let the ends run under the buttons:  if (height * ratio > width), without the "if"
    narrower = re.compile(rb"(\xa8\x06\x00\x08\x2d\x08\x06\x07)\x3d\x08..(?=\x01\x76)", re.DOTALL)
    dex[:], count = narrower.subn(rb"\1" + bytes(4), bytes(dex))
    if count != 2:
        raise SystemExit(f"camera app: {count} picture layouts, not 2")

    # The direction before the first reading was -1, which no photo can have. 0 is upright here.
    video = one(rb"\x12\xf0\x59\x30..\x5c\x31..", bytes(dex), "the first direction of videos")
    dex[video.start() + 1] = 0x00
    photo = one(rb"\x12\x35\x12\x14\x12\xf3\x12\x01\x12\x02.{54}\x59\x63..", bytes(dex), "the first direction of photos")
    dex[photo.end() - 3] = 0x62  # from the register that holds 0

    dex[12:32] = hashlib.sha1(dex[32:], usedforsecurity=False).digest()
    struct.pack_into("<I", dex, 8, zlib.adler32(dex[12:]))


def fit(path: Path) -> bytes:
    return repack(path, {"classes.dex": patch_code, "resources.arsc": set_sizes})
