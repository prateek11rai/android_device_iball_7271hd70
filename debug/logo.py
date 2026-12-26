#!/usr/bin/env python3
"""logo.py FILE OUT.png: show the full-screen start-up pictures in a backup, or in a file from install/logo.py --out."""
import struct
import sys
import zlib

START, WIDTH, HEIGHT, STEP, COLUMNS = 0x3000000, 600, 1024, 4, 9  # stored in portrait


def pictures(path: str) -> list[bytes]:
    with open(path, "rb") as file:
        file.seek(START if file.seek(0, 2) > START else 0)
        magic, size = struct.unpack("<II", file.read(512)[:8])
        body = file.read(size)
    if magic != 0x58881688:
        raise SystemExit("no logo area there")
    count, = struct.unpack_from("<I", body)
    ends = [*struct.unpack_from(f"<{count}I", body, 8), size]
    return [zlib.decompress(body[a:b]) for a, b in zip(ends, ends[1:])]


def main() -> None:
    full = [(i, p) for i, p in enumerate(pictures(sys.argv[1])) if len(p) == WIDTH * HEIGHT * 2]
    w, h = WIDTH // STEP, HEIGHT // STEP
    rows = -(-len(full) // COLUMNS)
    sheet = bytearray(b"\x40" * (w * COLUMNS * h * rows * 3))
    for n, (_, pic) in enumerate(full):
        for y in range(h - 1):
            for x in range(w - 1):
                v, = struct.unpack_from("<H", pic, (y * STEP * WIDTH + x * STEP) * 2)
                at = ((n // COLUMNS * h + y) * w * COLUMNS + n % COLUMNS * w + x) * 3
                sheet[at:at + 3] = bytes(((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31))
    line = w * COLUMNS * 3
    raw = b"".join(b"\0" + sheet[i:i + line] for i in range(0, len(sheet), line))
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(sys.argv[2], "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w * COLUMNS, h * rows, 8, 2, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    print("pictures, left to right:", [i for i, _ in full])


if __name__ == "__main__":
    main()
