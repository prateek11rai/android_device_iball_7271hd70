"""Read files out of an ext4 or ext3 area inside a disk image. Only reads, and only what Android 4.2 used."""
import stat
import struct
from collections.abc import Iterator
from pathlib import Path


class Area:
    """One file system that starts `start` bytes into the image."""

    def __init__(self, image: Path, start: int) -> None:
        self.file = image.open("rb")
        self.start = start
        top = self._at(1024, 264)
        if struct.unpack_from("<H", top, 56)[0] != 0xEF53:
            raise SystemExit(f"{image.name}: no ext4 file system at {start:#x}")
        self.block = 1024 << struct.unpack_from("<I", top, 24)[0]
        self.per_group, = struct.unpack_from("<I", top, 40)
        self.inode_size, = struct.unpack_from("<H", top, 88)
        if struct.unpack_from("<I", top, 96)[0] & 0x80:
            raise SystemExit(f"{image.name}: 64 bit file systems are not supported")
        self.groups = self.block * (struct.unpack_from("<I", top, 20)[0] + 1)

    def _at(self, offset: int, size: int) -> bytes:
        self.file.seek(self.start + offset)
        return self.file.read(size)

    def _inode(self, number: int) -> bytes:
        group, index = divmod(number - 1, self.per_group)
        table, = struct.unpack_from("<I", self._at(self.groups + 32 * group, 32), 8)
        return self._at(table * self.block + index * self.inode_size, 128)

    def _extents(self, node: bytes) -> Iterator[tuple[int, int, int]]:
        """(first block in the file, block on the disk, count)"""
        magic, count, _, depth = struct.unpack_from("<4H", node)
        if magic != 0xF30A:
            raise SystemExit("ext4: a file without extents")
        for i in range(count):
            first, a, b, c = struct.unpack_from("<IHHI", node, 12 + 12 * i)
            if depth:
                yield from self._extents(self._at((a | b << 16) * self.block, self.block))
            elif a <= 0x8000:  # above: reserved, but never written
                yield first, c | b << 32, a

    def _content(self, inode: bytes) -> bytes:
        size, = struct.unpack_from("<I", inode, 4)
        data = bytearray(size)
        for first, block, count in self._extents(inode[40:100]):
            piece = self._at(block * self.block, count * self.block)
            begin = first * self.block
            data[begin:begin + len(piece)] = piece[:max(0, size - begin)]
        return bytes(data[:size])

    def _names(self, inode: bytes) -> dict[str, int]:
        data, at, names = self._content(inode), 0, {}
        while at + 8 <= len(data):
            number, length, name = struct.unpack_from("<IHB", data, at)
            if length < 8:
                break
            if number:
                names[data[at + 8:at + 8 + name].decode()] = number
            at += length
        return names

    def _find(self, path: str) -> bytes:
        inode = self._inode(2)
        for name in Path(path).parts:
            names = self._names(inode)
            if name not in names:
                raise SystemExit(f"{path} is not in the backup")
            inode = self._inode(names[name])
        return inode

    def read(self, path: str) -> bytes:
        return self._content(self._find(path))

    def files(self, path: str) -> dict[str, bytes]:
        """Everything below a folder: name relative to it, and content."""
        found: dict[str, bytes] = {}
        todo = [("", self._find(path))]
        while todo:
            prefix, folder = todo.pop()
            for name, number in self._names(folder).items():
                inode = self._inode(number)
                kind = struct.unpack_from("<H", inode)[0]
                if name in (".", "..", "lost+found"):
                    continue
                if stat.S_ISDIR(kind):
                    todo.append((f"{prefix}{name}/", inode))
                elif stat.S_ISREG(kind):
                    found[prefix + name] = self._content(inode)
        return found
