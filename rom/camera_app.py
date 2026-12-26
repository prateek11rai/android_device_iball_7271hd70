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

# dp. The buttons under the picture share one line, 70 pixels in from the bar.
SIZES = {"shutter_offset": 36, "preview_top_margin": 66, "preview_bottom_margin": 94}


def one(pattern: bytes, data: bytes, what: str) -> re.Match[bytes]:
    found = list(re.finditer(pattern, data, re.DOTALL))
    if len(found) != 1:
        raise SystemExit(f"camera app: {what} is there {len(found)} times, not once")
    return found[0]


def strings(data: bytes, offset: int) -> list[str]:
    """A string pool of Android's resource table."""
    count, _, flags, start = struct.unpack_from("<4I", data, offset + 8)
    names: list[str] = []
    for i in range(count):
        at = offset + start + struct.unpack_from("<I", data, offset + 28 + 4 * i)[0]
        if not flags & 0x100:
            raise SystemExit("camera app: resource names are not UTF-8")
        at += 2 if data[at] & 0x80 else 1
        size, at = (((data[at] & 0x7F) << 8 | data[at + 1], at + 2) if data[at] & 0x80 else (data[at], at + 1))
        names.append(data[at:at + size].decode())
    return names


def set_sizes(table: bytearray) -> None:
    """Every variant (phone, tablet, ...) of the sizes in SIZES gets the same value."""
    package = 12 + struct.unpack_from("<I", table, 16)[0]
    if struct.unpack_from("<H", table, package)[0] != 0x200:
        raise SystemExit("camera app: unknown resource table")
    keys = strings(table, package + struct.unpack_from("<I", table, package + 276)[0])
    changed: set[str] = set()
    at, end = package + struct.unpack_from("<H", table, package + 2)[0], package + struct.unpack_from("<I", table, package + 4)[0]
    while at < end:
        kind, head, size = struct.unpack_from("<HHI", table, at)
        if kind == 0x201:
            count, start = struct.unpack_from("<II", table, at + 12)
            for i in range(count):
                offset, = struct.unpack_from("<I", table, at + head + 4 * i)
                if offset == 0xFFFFFFFF:
                    continue
                entry = at + start + offset
                _, flags, key = struct.unpack_from("<HHI", table, entry)
                if not flags & 1 and table[entry + 11] == 5 and keys[key] in SIZES:  # 5: a size
                    struct.pack_into("<I", table, entry + 12, SIZES[keys[key]] << 8 | 1)  # 1: in dp
                    changed.add(keys[key])
        at += size
    if changed != set(SIZES):
        raise SystemExit(f"camera app: only found the sizes {sorted(changed)}")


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
    """The changed package. The code moves to its end, so that no other file loses its place."""
    data = path.read_bytes()
    end = data.rindex(b"PK\5\6")
    count, _, directory = struct.unpack_from("<HII", data, end + 10)
    # A second signature sits before the directory and covers the whole file. Android skips it when it isn't there.
    if data[directory - 16:directory] != b"APK Sig Block 42":
        raise SystemExit("camera app: its signature isn't where it was")
    body = bytearray(data[:directory - 8 - struct.unpack_from("<Q", data, directory - 24)[0]])
    index = bytearray(data[directory:end])
    changes = {b"classes.dex": patch_code, b"resources.arsc": set_sizes}
    at = 0
    for _ in range(count):
        method, = struct.unpack_from("<H", index, at + 10)
        packed, size, name_size, extra, comment = struct.unpack_from("<IIHHH", index, at + 20)
        local, = struct.unpack_from("<I", index, at + 42)
        name = bytes(index[at + 46:at + 46 + name_size])
        if name in changes:
            start = local + 30 + sum(struct.unpack_from("<HH", body, local + 26))
            old = bytes(body[start:start + packed])
            content = bytearray(old if method == 0 else zlib.decompress(old, -15))
            changes.pop(name)(content)
            struct.pack_into("<I", index, at + 16, zlib.crc32(content))
            if method == 0:
                body[start:start + packed] = content
                struct.pack_into("<I", body, local + 14, zlib.crc32(content))
            else:
                packer = zlib.compressobj(9, zlib.DEFLATED, -15)
                new = packer.compress(content) + packer.flush()
                head = bytearray(body[local:local + 30])
                body[local:start + packed] = bytes(start + packed - local)
                head[6] &= ~8  # its sizes are up here, not behind the data
                index[at + 8] &= ~8
                struct.pack_into("<III", head, 14, zlib.crc32(content), len(new), size)
                struct.pack_into("<HH", head, 26, name_size, 0)
                struct.pack_into("<I", index, at + 20, len(new))
                struct.pack_into("<I", index, at + 42, len(body))
                body += head + name + new
        at += 46 + name_size + extra + comment
    if changes:
        raise SystemExit("camera app: code or sizes are missing")
    tail = bytearray(data[end:])
    struct.pack_into("<I", tail, 16, len(body))
    return bytes(body + index + tail)
