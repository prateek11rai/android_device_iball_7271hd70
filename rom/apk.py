"""Change files inside one of LineageOS's apps.

The package keeps its first signature, the only one Android looks at for apps in the system image.
"""
import struct
import zlib
from collections.abc import Callable
from pathlib import Path


def repack(path: Path, changes: dict[str, Callable[[bytearray], None]]) -> bytes:
    """The package with some files changed in place. A compressed one moves to its end, so that no other loses its place."""
    left = dict(changes)
    data = path.read_bytes()
    end = data.rindex(b"PK\5\6")
    count, _, directory = struct.unpack_from("<HII", data, end + 10)
    # A second signature sits before the directory and covers the whole file. Android skips it when it isn't there.
    if data[directory - 16:directory] != b"APK Sig Block 42":
        raise SystemExit(f"{path.name}: its signature isn't where it was")
    body = bytearray(data[:directory - 8 - struct.unpack_from("<Q", data, directory - 24)[0]])
    index = bytearray(data[directory:end])
    at = 0
    for _ in range(count):
        method, = struct.unpack_from("<H", index, at + 10)
        packed, size, name_size, extra, comment = struct.unpack_from("<IIHHH", index, at + 20)
        local, = struct.unpack_from("<I", index, at + 42)
        name = bytes(index[at + 46:at + 46 + name_size]).decode()
        if name in left:
            start = local + 30 + sum(struct.unpack_from("<HH", body, local + 26))
            old = bytes(body[start:start + packed])
            content = bytearray(old if method == 0 else zlib.decompress(old, -15))
            left.pop(name)(content)
            struct.pack_into("<I", index, at + 16, zlib.crc32(content))
            if method == 0:
                if len(content) != size:
                    raise SystemExit(f"{path.name}: {name} isn't compressed and can't change its size")
                body[start:start + packed] = content
                struct.pack_into("<I", body, local + 14, zlib.crc32(content))
            else:
                packer = zlib.compressobj(9, zlib.DEFLATED, -15)
                new = packer.compress(content) + packer.flush()
                head = bytearray(body[local:local + 30])
                body[local:start + packed] = bytes(start + packed - local)
                head[6] &= ~8  # its sizes are up here, not behind the data
                index[at + 8] &= ~8
                struct.pack_into("<III", head, 14, zlib.crc32(content), len(new), len(content))
                struct.pack_into("<HH", head, 26, name_size, 0)
                struct.pack_into("<II", index, at + 20, len(new), len(content))
                struct.pack_into("<I", index, at + 42, len(body))
                body += head + name.encode() + new
        at += 46 + name_size + extra + comment
    if left:
        raise SystemExit(f"{path.name}: {', '.join(left)} is missing")
    tail = bytearray(data[end:])
    struct.pack_into("<I", tail, 16, len(body))
    return bytes(body + index + tail)


def strings(data: bytes, offset: int) -> list[str]:
    """A string pool of Android's resource table."""
    count, _, flags, start = struct.unpack_from("<4I", data, offset + 8)
    if not flags & 0x100:
        raise SystemExit("resource names are not UTF-8")
    names: list[str] = []
    for i in range(count):
        at = offset + start + struct.unpack_from("<I", data, offset + 28 + 4 * i)[0]
        at += 2 if data[at] & 0x80 else 1
        size, at = (((data[at] & 0x7F) << 8 | data[at + 1], at + 2) if data[at] & 0x80 else (data[at], at + 1))
        names.append(data[at:at + size].decode())
    return names


def set_values(table: bytearray, kind: int, values: dict[str, int]) -> None:
    """Change resources of one kind (5: a size, 16: a number, 18: yes or no), in every variant for phones, tablets and so on."""
    package = 12 + struct.unpack_from("<I", table, 16)[0]
    if struct.unpack_from("<H", table, package)[0] != 0x200:
        raise SystemExit("unknown resource table")
    keys = strings(table, package + struct.unpack_from("<I", table, package + 276)[0])
    changed: set[str] = set()
    at, end = package + struct.unpack_from("<H", table, package + 2)[0], package + struct.unpack_from("<I", table, package + 4)[0]
    while at < end:
        chunk, head, size = struct.unpack_from("<HHI", table, at)
        if chunk == 0x201:
            count, start = struct.unpack_from("<II", table, at + 12)
            for i in range(count):
                offset, = struct.unpack_from("<I", table, at + head + 4 * i)
                if offset == 0xFFFFFFFF:
                    continue
                entry = at + start + offset
                _, flags, key = struct.unpack_from("<HHI", table, entry)
                if not flags & 1 and table[entry + 11] == kind and keys[key] in values:
                    struct.pack_into("<I", table, entry + 12, values[keys[key]])
                    changed.add(keys[key])
        at += size
    if changed != set(values):
        raise SystemExit(f"resources: only found {sorted(changed)}")


def shorten_text(table: bytearray, old: str, new: str) -> None:
    """Replace a whole text in the resources by a shorter one. Both from 128 to 32767 plain letters: the lengths before it keep their size."""
    def item(text: str) -> bytes:
        size = struct.pack(">H", 0x8000 | len(text))
        return size * 2 + text.encode("ascii") + b"\0"

    if not 128 <= len(new) <= len(old) < 0x8000 or table.count(item(old)) != 1:
        raise SystemExit(f"resources: not found once: {old[:40]}...")
    at = table.index(item(old))
    table[at:at + len(item(old))] = item(new).ljust(len(item(old)), b"\0")


def drop_entry(page: bytearray, key: str) -> None:
    """Take one entry with this key, and what is inside it, out of a page of an app's settings (Android's packed XML)."""
    names, depth, start, at = strings(page, 8), 0, 0, 8
    while at < len(page):
        kind, _, size = struct.unpack_from("<HHI", page, at)
        if kind == 0x102:
            count, = struct.unpack_from("<H", page, at + 28)
            fields = [struct.unpack_from("<II", page, at + 40 + 20 * i) for i in range(count)]
            if start:
                depth += 1
            elif any(names[name] == "key" and value < len(names) and names[value] == key for name, value in fields):
                start = at
        elif kind == 0x103 and start:
            if not depth:
                del page[start:at + size]
                struct.pack_into("<I", page, 4, len(page))
                return
            depth -= 1
        at += size
    raise SystemExit(f"settings: no entry {key}")
