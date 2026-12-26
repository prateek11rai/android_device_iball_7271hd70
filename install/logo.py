#!/usr/bin/env python3
"""Put LineageOS's logo and battery where the tablet keeps iBall's start-up pictures.

  logo.py                 write them; install.py does this too. Works while Android or the rescue system runs
  logo.py --check         only say which pictures the tablet has
  logo.py --out FILE      keep the new area in FILE instead of writing it; debug/logo.py shows it
  logo.py --from FILE     start from an area or a backup in FILE, not from the tablet

The start-up program draws these before any part of LineageOS runs, so they can't live anywhere else. Its table of
39 pictures keeps its order and sizes. The rows of digits and the "unplug the charger" warning stay as they are.
install/restore.py brings iBall's pictures back.
"""
import argparse
import hashlib
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

DISK = "/dev/block/mmcblk0"
START, SIZE, SECTOR = 0x3000000, 0x300000, 512
MAGIC, COUNT = 0x58881688, 39
WIDTH, HEIGHT = 1024, 600  # the wide tablet; the area holds pictures turned by a quarter, 600x1024
LOGOS, PLUGGED, CHARGING, BAR, FULL = (0, 38), (1, 2), range(25, 36), 36, 37
BODY = (223, 416, 154, 286)  # the battery that the start-up program fills with BAR, row by row: x, y, width, height
FILLED = 44  # rows at its bottom that are full already in the pictures of charging
GREEN = (0x3F, 0xAE, 0x3A)
HERE = Path(__file__).resolve().parent / "pictures"

Colour = tuple[int, int, int]
Picture = list[list[Colour]]  # rows


def png(path: Path) -> Picture:
    """8 bits a colour or a palette, not interlaced: what LineageOS's files use."""
    data, at, packed, palette = path.read_bytes(), 8, b"", b""
    width = height = kind = 0
    while at < len(data):
        size, name = struct.unpack_from(">I4s", data, at)
        body = data[at + 8:at + 8 + size]
        at += size + 12
        if name == b"IHDR":
            width, height, depth, kind, _, _, laced = struct.unpack(">IIBBBBB", body)
            if depth != 8 or kind not in (2, 3) or laced:
                raise SystemExit(f"{path.name}: another kind of PNG")
        elif name == b"PLTE":
            palette = body
        elif name == b"IDAT":
            packed += body
    raw, step = zlib.decompress(packed), 3 if kind == 2 else 1
    line, before, rows = width * step, bytearray(width * step), []
    for y in range(height):
        how, now = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = now[i - step] if i >= step else 0, before[i], before[i - step] if i >= step else 0
            p = a + b - c
            near = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            now[i] = (now[i] + (0, a, b, (a + b) // 2, near)[how]) & 255
        before = now
        flat = now if kind == 2 else b"".join(palette[v * 3:v * 3 + 3] for v in now)
        rows.append([(flat[x], flat[x + 1], flat[x + 2]) for x in range(0, width * 3, 3)])
    return rows


def scaled(picture: Picture, width: int, height: int) -> Picture:
    """Each new point is the average of the ones it covers."""
    result: Picture = []
    for y in range(height):
        lines = picture[y * len(picture) // height:max((y + 1) * len(picture) // height, y * len(picture) // height + 1)]
        row: list[Colour] = []
        for x in range(width):
            wide = len(lines[0])
            left = x * wide // width
            points = [p for part in lines for p in part[left:max((x + 1) * wide // width, left + 1)]]
            row.append((sum(p[0] for p in points) // len(points), sum(p[1] for p in points) // len(points),
                        sum(p[2] for p in points) // len(points)))
        result.append(row)
    return result


def centred(picture: Picture) -> Picture:
    """On black, as large as the screen; what is wider is cut at both sides."""
    canvas: Picture = [[(0, 0, 0)] * WIDTH for _ in range(HEIGHT)]
    left, top = (WIDTH - len(picture[0])) // 2, (HEIGHT - len(picture)) // 2
    for y, row in enumerate(picture):
        for x, colour in enumerate(row):
            if 0 <= left + x < WIDTH:
                canvas[top + y][left + x] = colour
    return canvas


def packed(rows: Picture) -> bytes:
    points = [(r >> 3) << 11 | (g >> 2) << 5 | b >> 3 for row in rows for r, g, b in row]
    return struct.pack(f"<{len(points)}H", *points)


def turned(wide: Picture) -> bytes:
    """The upright side of the wide tablet is the right side of the stored picture."""
    return packed([[wide[HEIGHT - 1 - x][y] for x in range(HEIGHT)] for y in range(WIDTH)])


def upright(battery: Picture, old: bytes, keep: int = 0) -> bytes:
    """The battery exactly where the start-up program expects its own; the first rows of the old picture can stay."""
    left, top, width, height = BODY
    new = bytearray(WIDTH * HEIGHT * 2)
    new[:keep * HEIGHT * 2] = old[:keep * HEIGHT * 2]
    line = packed(scaled(battery, width, height))
    for y in range(height):
        at = ((top + y) * HEIGHT + left) * 2
        new[at:at + width * 2] = line[y * width * 2:(y + 1) * width * 2]
    return bytes(new)


def unpack(area: bytes) -> list[bytes]:
    magic, size, name = struct.unpack_from("<II4s", area)
    if magic != MAGIC or name != b"LOGO" or size > SIZE - SECTOR:
        raise SystemExit("no start-up pictures where they should be; the layout is different")
    body = area[SECTOR:SECTOR + size]
    count, length = struct.unpack_from("<II", body)
    ends = [*struct.unpack_from(f"<{count}I", body, 8), size]
    found = [zlib.decompress(body[a:b]) for a, b in zip(ends, ends[1:])]
    if count != COUNT or length != size or len(found[BAR]) != 270 or any(
            len(found[i]) != WIDTH * HEIGHT * 2 for i in (*LOGOS, *PLUGGED, *CHARGING, FULL)):
        raise SystemExit(f"{count} pictures of other sizes: not this tablet's table")
    return found


def pack(old: bytes, pictures: list[bytes]) -> bytes:
    parts = [zlib.compress(picture, 9) for picture in pictures]
    ends, at = [], 8 + 4 * len(parts)
    for part in parts:
        ends.append(at)
        at += len(part)
    body = struct.pack(f"<II{len(parts)}I", len(parts), at, *ends) + b"".join(parts)
    area = old[:4] + struct.pack("<I", at) + old[8:SECTOR] + body
    if len(area) > SIZE:
        raise SystemExit("the pictures don't fit")
    return area.ljust(SIZE, b"\0")


def adb(*args: str) -> bytes:
    return subprocess.run(["adb", *args], check=True, capture_output=True, timeout=120).stdout


def write(area: bytes) -> None:
    """The storage is only touched after the whole file has arrived."""
    folder = "/tmp" if b"rescue" in adb("shell", "[ -e /sbin/rescue.sh ] && echo rescue; true") else "/data/local/tmp"
    want, there = hashlib.md5(area, usedforsecurity=False).hexdigest(), f"{folder}/logo.bin"
    dd = "dd" if folder == "/tmp" else "/sbin/busybox dd"
    blocks = f"bs={SECTOR} count={SIZE // SECTOR}"
    with tempfile.NamedTemporaryFile() as file:
        file.write(area)
        file.flush()
        adb("push", file.name, there)
    got = adb("shell", f"[ \"$(md5sum < {there} | cut -c1-32)\" = {want} ] && "
              f"{dd} if={there} of={DISK} {blocks} seek={START // SECTOR} conv=notrunc,fsync 2>/dev/null; "
              f"rm {there}; echo 3 > /proc/sys/vm/drop_caches; "
              f"dd if={DISK} {blocks} skip={START // SECTOR} 2>/dev/null | md5sum")
    if got[:32].decode() != want:
        raise SystemExit("FAIL  the area differs after writing. Run this again")


def lineage(old: list[bytes]) -> list[bytes]:
    strip = png(HERE / "battery.png")
    empty, full = ([strip[y] for y in range(n, len(strip), 6)] for n in (0, 5))  # six levels, row by row
    filled = len(full) * FILLED // BODY[3]
    start = [*empty[:-filled], *full[-filled:]]
    new = list(old)
    for i in LOGOS:
        new[i] = turned(centred(png(HERE / "logo.png")))
    # The start-up program shows the second one when a charger is plugged in, at any level, until LineageOS draws its
    # battery at the same place. So without a level.
    for i in PLUGGED:
        new[i] = turned(centred([[(p[0], p[0], p[0]) if p[1] > 100 else (0, 0, 0) for p in row] for row in empty]))
    for i in CHARGING:
        new[i] = upright(start, old[i])
    new[BAR] = packed([[GREEN] * 135])
    new[FULL] = upright(full, old[FULL], keep=400)  # above the battery: "100%"
    return new


def read() -> bytes:
    area = adb("exec-out", f"dd if={DISK} bs={SECTOR} skip={START // SECTOR} count={SIZE // SECTOR} 2>/dev/null")
    if len(area) != SIZE:
        raise SystemExit("the tablet's storage can't be read; in Android it needs adb root")
    return area


def replace() -> None:
    area = read()
    old = unpack(area)
    new = lineage(old)
    if new == old:
        print("PASS  start-up pictures are LineageOS's already")
        return
    write(pack(area, new))
    print("PASS  start-up pictures written and read back")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--from", type=Path, dest="source")
    args = parser.parse_args()
    if args.source:
        if not (args.out or args.check):
            raise SystemExit("--from needs --out or --check")
        with args.source.open("rb") as file:
            file.seek(START if args.source.stat().st_size > START else 0)
            area = file.read(SIZE)
    elif args.out or args.check:
        area = read()
    else:
        replace()
        return 0
    old = unpack(area)
    new = lineage(old)
    if args.check:
        print("LineageOS's pictures" if new == old else "other pictures")
    else:
        args.out.write_bytes(pack(area, new))
    return 0


if __name__ == "__main__":
    sys.exit(main())
