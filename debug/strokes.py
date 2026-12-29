#!/usr/bin/env python3
"""strokes.py FILE: list the finger strokes and keys in raw input events copied from the tablet"""
import struct
import sys
from pathlib import Path

KEYS = {114: "volume down", 115: "volume up", 116: "power"}


def direction(dx: int, dy: int) -> str:
    if max(abs(dx), abs(dy)) < 40:
        return "tap"
    if abs(dx) > abs(dy):
        return "along the long side, " + ("X grows" if dx > 0 else "X shrinks")
    return "along the short side, " + ("Y grows" if dy > 0 else "Y shrinks")


def main() -> None:
    data = Path(sys.argv[1]).read_bytes()
    path: list[tuple[int, int]] = []
    x = y = 0
    start = 0.0
    for seconds, micro, kind, code, value in struct.iter_unpack("<IIHHi", data[:len(data) // 16 * 16]):
        now = seconds + micro / 1e6
        if kind == 1 and code in KEYS:
            print(f"{now:.2f}  {KEYS[code]} {'down' if value else 'up'}")
        elif (kind, code) == (3, 0x35):
            x = value
        elif (kind, code) == (3, 0x36):
            y = value
            if not path:
                start = now
            path.append((x, y))
        elif (kind, code, value) == (1, 0x14A, 0) and path:
            (x0, y0), (x1, y1) = path[0], path[-1]
            print(f"{start:.2f}  ({x0}, {y0}) to ({x1}, {y1}), {len(path)} points: {direction(x1 - x0, y1 - y0)}")
            path = []


if __name__ == "__main__":
    main()
