"""The formats the tools read and write: file systems, boot images, start-up pictures, apps, the backup."""
import gzip
import hashlib
import io
import os
import re
import stat
import struct
import tarfile
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

from simulated import MIB, ROOT

import apk
import backup
import ext4
import install
import logo
import make_bootimg
import modem
import update

BLOCK = 4096
Tree = dict[str, "bytes | Tree"]


def file_system(tree: Tree) -> bytes:
    """A small ext4 file system, made here from its description, so that ext4.py isn't tested with itself."""
    blocks: dict[int, bytes] = {}
    inodes: dict[int, bytes] = {}
    free = [20]

    def store(number: int, kind: int, data: bytes) -> None:
        # In two pieces with a gap in between, listed in a block of their own, as in a large file.
        cut = [(0, data[:BLOCK]), (2, data[2 * BLOCK:])] if len(data) > 2 * BLOCK and not data[BLOCK:2 * BLOCK].strip(b"\0") else [(0, data)]
        entries = b""
        for first, piece in cut:
            count = -(-len(piece) // BLOCK)
            blocks.update({free[0] + i: piece[i * BLOCK:(i + 1) * BLOCK] for i in range(count)})
            entries += struct.pack("<IHHI", first, count, 0, free[0])
            free[0] += count
        entries += struct.pack("<IHHI", 1, 0x8001, 0, 1)  # reserved, never written: reads as zeros
        head = struct.pack("<4HI", 0xF30A, len(entries) // 12, 340, 0, 0)
        blocks[free[0]] = head + entries
        root = struct.pack("<4HI", 0xF30A, 1, 4, 1, 0) + struct.pack("<IIHH", 0, free[0], 0, 0)
        free[0] += 1
        inodes[number] = struct.pack("<HHI", kind | 0o644, 0, len(data)).ljust(40, b"\0") + root.ljust(60, b"\0")

    def folder(number: int, parent: int, content: Tree) -> None:
        names = [(number, "."), (parent, "..")]
        for name, item in content.items():
            own = max(inodes, default=10) + 1
            inodes[own] = b""
            store(own, stat.S_IFREG, item) if isinstance(item, bytes) else folder(own, number, item)
            names.append((own, name))
        text = b"".join(struct.pack("<IHBB", n, 8 + (len(name) + 3) // 4 * 4, len(name), 0) + name.encode().ljust((len(name) + 3) // 4 * 4, b"\0") for n, name in names)
        store(number, stat.S_IFDIR, text)

    folder(2, 2, tree)
    out = bytearray(BLOCK * (free[0] + 1))
    struct.pack_into("<I", out, 1024 + 24, 2)
    struct.pack_into("<I", out, 1024 + 40, 1024)
    struct.pack_into("<HH", out, 1024 + 56, 0xEF53, 1)
    struct.pack_into("<H", out, 1024 + 88, 256)
    struct.pack_into("<I", out, BLOCK + 8, 2)
    for number, inode in inodes.items():
        at = 2 * BLOCK + (number - 1) * 256
        out[at:at + len(inode)] = inode
    for number, data in blocks.items():
        out[number * BLOCK:number * BLOCK + len(data)] = data
    return bytes(out)


class Folder(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def file(self, name: str, data: bytes) -> Path:
        (self.folder / name).write_bytes(data)
        return self.folder / name


class FileSystem(Folder):
    def test_files_come_out_as_they_are(self) -> None:
        gap = os.urandom(BLOCK) + bytes(BLOCK) + os.urandom(BLOCK + 7)
        image = self.file("image", bytes(512) + file_system({"etc": {"a": b"hello", "deep": {"b": gap}}, "lost+found": {}, "c": b"x" * BLOCK}))
        area = ext4.Area(image, 512)
        self.assertEqual(area.files("."), {"etc/a": b"hello", "etc/deep/b": gap, "c": b"x" * BLOCK})
        self.assertEqual(area.read("etc/deep/b"), gap)
        with self.assertRaises(SystemExit):
            area.read("etc/nothing")

    def test_anything_else_is_refused(self) -> None:
        with self.assertRaises(SystemExit):
            ext4.Area(self.file("image", os.urandom(8192)), 0)


class ModemFiles(Folder):
    def image(self, settings: Tree) -> Path:
        path = self.folder / "mmcblk0.img"
        ebr1 = bytearray(512)
        struct.pack_into("<I", ebr1, install.DATA_ENTRY + 8, (90 * MIB - install.EBR1) // 512)
        parts = {install.EBR1: bytes(ebr1), install.SYSTEM_START: file_system({"etc": {"firmware": {name: name.encode() for name in modem.FIRMWARE}}}),
                 90 * MIB: file_system({"nvram": {"md": {"NVRAM": settings}, "APCFG": {"APRDEB": {"WIFI": b"w", "OTHER": b"o"}}}})}
        parts |= {at: file_system({"md": {name: name.encode()}}) for name, at in modem.PROTECT.items()}
        with path.open("wb") as file:
            for at, data in parts.items():
                file.seek(at)
                file.write(data)
        return path

    def test_each_file_comes_from_its_place(self) -> None:
        files = modem.collect(self.image({"NVD_IMEI": {"A": b"1"}, "CALIBRAT": {"B": b"2"}}))
        self.assertEqual(files, {
            **{f"modem/firmware/{name}": name.encode() for name in modem.FIRMWARE},
            "modem/protect_f/md/protect_f": b"protect_f", "modem/protect_s/md/protect_s": b"protect_s",
            "nvram/APCFG/APRDEB/WIFI": b"w", "nvram/md/NVRAM/NVD_IMEI/A": b"1", "nvram/md/NVRAM/CALIBRAT/B": b"2"})

    def test_a_backup_without_modem_settings_is_refused(self) -> None:
        with self.assertRaises(SystemExit):
            modem.collect(self.image({"NVD_IMEI": {"A": b"1"}}))

    def test_only_the_phone_service_may_read_the_settings(self) -> None:
        packed = modem.pack({"modem/firmware/x": b"1", "modem/mode": b"all\n", "nvram/md/NVRAM/NVD_IMEI/A": b"2"})
        with tarfile.open(fileobj=io.BytesIO(packed)) as tar:
            modes = {item.name: item.mode for item in tar}
            self.assertEqual({item.gid for item in tar}, {modem.RADIO})
            self.assertEqual(tar.extractfile("modem/mode").read(), b"all\n")
        self.assertEqual((modes["nvram/md/NVRAM/NVD_IMEI/A"], modes["nvram/md/NVRAM/NVD_IMEI"], modes["modem/firmware/x"]), (0o660, 0o770, 0o644))
        self.assertNotIn("nvram", modes)  # Android's own folder: it keeps its owner


class BootImage(Folder):
    def test_what_goes_in_comes_out(self) -> None:
        kernel, files = os.urandom(5000), os.urandom(3000)
        path = self.file("boot.img", make_bootimg.boot_image(make_bootimg.mtk_wrap(kernel, "KERNEL"), make_bootimg.mtk_wrap(files, "ROOTFS")))
        self.assertEqual((make_bootimg.read_kernel(path), make_bootimg.read_ramdisk(path)), (kernel, files))
        self.assertEqual(path.stat().st_size % make_bootimg.PAGE, 0)
        with mock.patch("builtins.print"):
            self.assertTrue(make_bootimg.verify(path))

    def test_the_bootloader_gets_the_addresses_it_needs(self) -> None:
        head = make_bootimg.boot_image(b"k" * 100, b"r" * 200)
        self.assertEqual(struct.unpack_from("<8s8I", head), (b"ANDROID!", 100, 0x10008000, 200, 0x11000000, 0, 0x10F00000, 0x10000100, 2048))

    def test_a_cut_image_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            make_bootimg.mtk_unwrap(make_bootimg.mtk_wrap(b"x" * 100, "KERNEL")[:-1])

    def test_start_up_files_keep_their_rights(self) -> None:
        root = self.folder / "root"
        root.mkdir()
        (root / "init").write_bytes(b"#!x")
        (root / "init").chmod(0o755)
        (root / "text").write_bytes(b"abc")
        (root / "text").chmod(0o600)
        (root / "link").symlink_to("/init")
        packed = make_bootimg.make_ramdisk(root)
        self.assertEqual(packed, make_bootimg.make_ramdisk(root))
        data, at, found = gzip.decompress(packed), 0, {}
        while data[at:at + 6] == b"070701":
            field = [int(data[at + 6 + 8 * i:at + 14 + 8 * i], 16) for i in range(13)]
            name = data[at + 110:at + 109 + field[11]].decode()
            body = at + 110 + field[11] + -(110 + field[11]) % 4
            found[name] = (oct(field[1]), field[9:11], data[body:body + field[6]])
            at = body + field[6] + -field[6] % 4
        self.assertEqual(found, {
            "dev": ("0o40755", [0, 0], b""), "dev/console": ("0o20600", [5, 1], b""), "init": ("0o100755", [0, 0], b"#!x"),
            "text": ("0o100644", [0, 0], b"abc"), "link": ("0o120777", [0, 0], b"/init"), "TRAILER!!!": ("0o0", [0, 0], b"")})


class Pictures(Folder):
    def png(self, rows: logo.Picture) -> Path:
        """One row with each of PNG's five ways to write it."""
        raw, before = b"", bytes(len(rows[0]) * 3)
        for y, row in enumerate(rows):
            now, how, line = b"".join(bytes(p) for p in row), y % 5, bytearray()
            for i, value in enumerate(now):
                a, b, c = now[i - 3] if i >= 3 else 0, before[i], before[i - 3] if i >= 3 else 0
                near = min((a, b, c), key=lambda v: abs(a + b - c - v))
                line.append((value - (0, a, b, (a + b) // 2, near)[how]) & 255)
            raw, before = raw + bytes([how]) + line, now
        parts = ((b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 2, 0, 0, 0)), (b"IDAT", zlib.compress(raw)), (b"IEND", b""))
        return self.file("x.png", b"\x89PNG\r\n\x1a\n" + b"".join(struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d)) for n, d in parts))

    def table(self) -> bytes:
        """The tablet's area with pictures of the right sizes."""
        sizes = {i: 600 * 1024 * 2 for i in (*logo.LOGOS, *logo.PLUGGED, *logo.CHARGING, logo.FULL)} | {logo.BAR: 270}
        head = struct.pack("<II4s", logo.MAGIC, 0, b"LOGO").ljust(logo.SECTOR, b"\xff")
        return logo.pack(head, [bytes([i]) * sizes.get(i, 50) for i in range(logo.COUNT)])

    def test_a_png_is_read_point_by_point(self) -> None:
        rows = [[tuple(os.urandom(3)) for _ in range(4)] for _ in range(10)]
        self.assertEqual(logo.png(self.png(rows)), rows)

    def test_the_picture_is_turned_the_right_way(self) -> None:
        wide = [[(0, 0, 0)] * logo.WIDTH for _ in range(logo.HEIGHT)]
        wide[0][0] = (255, 0, 0)  # top left on the wide tablet: the right end of the first row in the storage
        turned = logo.turned(wide)
        self.assertEqual([i // 2 for i in range(0, len(turned), 2) if turned[i:i + 2] != b"\0\0"], [logo.HEIGHT - 1])
        self.assertEqual(turned[2 * (logo.HEIGHT - 1):][:2], struct.pack("<H", 0xF800))

    def test_new_pictures_fit_and_the_others_stay(self) -> None:
        area = self.table()
        self.assertEqual(len(area), logo.SIZE)
        old = logo.unpack(area)
        new = logo.lineage(old)
        again = logo.unpack(logo.pack(area, new))
        self.assertEqual(again, new)
        ours = {*logo.LOGOS, *logo.PLUGGED, *logo.CHARGING, logo.BAR, logo.FULL}
        self.assertEqual({i for i in range(logo.COUNT) if old[i] != again[i]}, ours)

    def test_another_table_is_refused(self) -> None:
        area = self.table()
        for wrong in (bytes(logo.SIZE), area[:8] + b"XXXX" + area[12:], area[:logo.SECTOR] + struct.pack("<I", 38) + area[logo.SECTOR + 4:]):
            with self.assertRaises((SystemExit, zlib.error)):
                logo.unpack(wrong)
        with self.assertRaises(SystemExit):
            logo.pack(area, [os.urandom(logo.SIZE)])


class Apps(Folder):
    def app(self) -> Path:
        path = self.folder / "x.apk"
        with zipfile.ZipFile(path, "w") as package:
            package.writestr("stored", b"0123456789", zipfile.ZIP_STORED)
            package.writestr("packed", b"abc" * 1000, zipfile.ZIP_DEFLATED)
            package.writestr("last", b"untouched", zipfile.ZIP_DEFLATED)
        data = path.read_bytes()
        end = data.rindex(b"PK\5\6")
        directory, = struct.unpack_from("<I", data, end + 16)
        size = 100 + 24
        block = struct.pack("<Q", size) + bytes(100) + struct.pack("<Q", size) + b"APK Sig Block 42"
        path.write_bytes(data[:directory] + block + data[directory:end + 16] + struct.pack("<I", directory + len(block)) + data[end + 20:])
        return path

    def test_changed_files_are_in_and_the_rest_is_as_before(self) -> None:
        def longer(content: bytearray) -> None:
            content += b"more"

        def other(content: bytearray) -> None:
            content[0:1] = b"X"

        new = apk.repack(self.app(), {"stored": other, "packed": longer})
        with zipfile.ZipFile(io.BytesIO(new)) as package:
            self.assertIsNone(package.testzip())
            self.assertEqual({name: package.read(name) for name in package.namelist()}, {"stored": b"X123456789", "packed": b"abc" * 1000 + b"more", "last": b"untouched"})
        self.assertNotIn(b"APK Sig Block 42", new)

    def test_what_cant_work_is_refused(self) -> None:
        def longer(content: bytearray) -> None:
            content += b"more"

        for changes in ({"stored": longer}, {"nothing": longer}):
            with self.assertRaises(SystemExit):
                apk.repack(self.app(), changes)


class Update(unittest.TestCase):
    def test_every_check_it_asks_for_exists(self) -> None:
        names = re.findall(r'^@check\("([^"]+)"', (ROOT / "tests/tablet/check.py").read_text(), re.M)
        self.assertGreater(len(names), 25)
        for word in {*update.TESTS.values(), "stays up"}:
            self.assertTrue(any(word in name.lower() for name in names), word)

    def test_names_with_spaces(self) -> None:
        self.assertEqual(update.parse("644 0 0 label sum a file\nnot a line"), {"a file": "644 0 0 label sum"})


class Copying(Folder):
    def test_a_backup_goes_on_where_it_stopped(self) -> None:
        there = os.urandom(3 * MIB + 512)
        asked: list[int] = []

        class App(backup.Storage):
            def __init__(self) -> None:
                pass

            def read(self, area: int, mib: int, count: int = MIB) -> bytes:
                asked.append(mib)
                return there[mib * MIB:mib * MIB + count]

        out = self.file("copy", there[:MIB + 1000])  # the second megabyte was cut
        with mock.patch("builtins.print") as said:
            backup.copy(App(), 0, out, None)
        self.assertEqual(out.read_bytes(), there)
        self.assertIn(hashlib.sha256(there).hexdigest(), said.call_args.args[0])
        self.assertEqual(asked, [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
