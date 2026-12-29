"""Where the installer writes, and what it does when something goes wrong on the way."""
import gzip
import os
import re
import struct
import unittest
from pathlib import Path
from unittest import mock

from simulated import MIB, ROOT, Tablet, noise

import backup
import install
import logo
import modem
import recovery
import restore

TABLES = b"\x55\xaa"


def table(start: int, size: int) -> bytes:
    """EBR1 with Android 4.2's area for apps."""
    data = bytearray(os.urandom(510) + TABLES)
    struct.pack_into("<II", data, install.DATA_ENTRY + 8, start, size)
    return bytes(data)


class Layout(unittest.TestCase):
    def test_the_scripts_and_the_documented_table_agree(self) -> None:
        page = (ROOT / "docs/hardware.md").read_text()
        rows = {name: [int(at, 16) for at in re.findall("0x[0-9a-f]+", row)] for name, row in re.findall(r"^\| (.*?) \| ((?:from )?0x.*?) \|", page, re.M)}
        self.assertEqual(rows["`boot`, `recovery`"], [install.BOOT, install.RECOVERY])
        self.assertEqual(rows["`protect_f`, `protect_s`"], list(modem.PROTECT.values()))
        self.assertEqual(rows["Android's own partitions"], [install.SYSTEM_START])
        self.assertEqual((recovery.START, recovery.SIZE), (install.RECOVERY, install.SLOT))

    def test_no_area_touches_another(self) -> None:
        """From the first modem area to the end of the system, in the order of the storage."""
        areas = [(at, at + 10 * MIB) for at in modem.PROTECT.values()]
        areas += [(0x1D20000, 0x1D80000), (install.BOOT, install.BOOT + install.SLOT), (install.RECOVERY, install.RECOVERY + install.SLOT),
                  (0x2F80000, 0x3000000), (logo.START, logo.START + logo.SIZE), (install.EBR2, install.EBR2 + 512),
                  (install.SYSTEM_START, install.SYSTEM_START + install.SYSTEM_SIZE)]
        for (_, end), (start, _) in zip(areas, areas[1:]):
            self.assertLessEqual(end, start)

    def test_restoring_knows_where_apps_and_files_begin(self) -> None:
        apps = install.EBR1 + 0x206800 * 512
        self.assertEqual(restore.CACHE, install.SYSTEM_START + install.SYSTEM_SIZE)
        self.assertEqual(restore.FILES_START, apps + install.APPS * 512)
        self.assertLessEqual(restore.APPS_BLOCKS * 4096, install.APPS * 512)


class PartitionTables(unittest.TestCase):
    def test_apps_and_files_become_one_area(self) -> None:
        one, two = table(0x206800, install.APPS), os.urandom(510) + TABLES
        new_one, new_two, before = install.merged(one, two)
        self.assertFalse(before)
        self.assertEqual(struct.unpack_from("<I", new_one, install.DATA_ENTRY + 12)[0], install.APPS + install.FILES)
        changed = [i for i in range(512) if new_one[i] != one[i]]
        self.assertTrue(set(changed) <= set(range(install.DATA_ENTRY + 12, install.DATA_ENTRY + 16)))
        self.assertEqual(new_two, two[:446] + bytes(16) + two[462:])

    def test_a_second_time_changes_nothing(self) -> None:
        one, two, _ = install.merged(table(0x206800, install.APPS), bytes(510) + TABLES)
        self.assertEqual(install.merged(one, two), (one, two, True))

    def test_another_tablets_tables_are_refused(self) -> None:
        good, two = table(0x206800, install.APPS), bytes(510) + TABLES
        for one, other in ((table(0x206801, install.APPS), two), (table(0x206800, install.APPS + 1), two), (good[:510] + b"xx", two), (good, bytes(512))):
            with self.assertRaises(SystemExit):
                install.merged(one, other)


class Writing(Tablet):
    def test_a_piece_lands_where_it_should_and_nowhere_else(self) -> None:
        before, data = os.urandom(4096), os.urandom(3 * 512)
        self.fill(install.BOOT - 1024, before)
        install.put(install.BOOT, data)
        self.assertEqual(self.on_disk(install.BOOT - 1024, 4096), before[:1024] + data + before[1024 + len(data):])
        self.assertEqual(self.disk.stat().st_size, self.size)
        self.assertEqual(install.read(install.BOOT, len(data)), data)

    def test_only_whole_sectors_and_small_pieces(self) -> None:
        for offset, size in ((512, 100), (100, 512), (0, install.PIECE + 512)):
            with self.assertRaises(ValueError):
                install.put(offset, bytes(size))
        self.assertEqual(self.log, [])

    def test_a_damaged_transfer_never_reaches_the_storage(self) -> None:
        self.cut = True
        with self.assertRaises(SystemExit):
            install.put(install.BOOT, os.urandom(4096))
        self.assertEqual(self.on_disk(install.BOOT, 4096), bytes(4096))
        self.cut, self.other = False, gzip.compress(bytes(4096))
        with self.assertRaises(SystemExit):
            install.put(install.BOOT, os.urandom(4096))
        self.assertEqual(self.writes(), 0)

    def test_a_wrong_write_is_noticed(self) -> None:
        real = install.shell

        def forgets(command: str, timeout: float = 60) -> str:
            return real(command.replace("of=", "of=/dev/null #"), timeout)

        with mock.patch.object(install, "shell", forgets), self.assertRaises(SystemExit):
            install.put(install.BOOT, os.urandom(4096))

    def test_a_lost_connection_is_tried_again(self) -> None:
        data = os.urandom(4096)
        for call in range(1, 3):
            self.lost = 2 * call
            install.put(install.RECOVERY, data)
            self.assertEqual(self.on_disk(install.RECOVERY, 4096), data)

    def test_the_sums_are_those_of_the_storage(self) -> None:
        """Also from the odd half megabyte where the system starts."""
        self.use(mock.patch.object(install, "PIECE", 8 * MIB))
        for start in (0, install.SYSTEM_START):
            data = os.urandom(MIB)
            self.fill(start + install.PIECE - MIB, data)
            self.assertEqual(install.sums(start, 2), [install.md5(self.on_disk(start + i * install.PIECE, install.PIECE)) for i in range(2)])

    def test_the_system_is_written_once(self) -> None:
        self.use(mock.patch.object(install, "PIECE", 8 * MIB))
        image = self.room / "system.img"
        image.write_bytes(noise(11 * MIB))
        with mock.patch.object(install, "SYSTEM_SIZE", image.stat().st_size):
            install.write_system(image)
            self.assertEqual(self.on_disk(install.SYSTEM_START, image.stat().st_size), image.read_bytes())
            self.assertEqual(self.on_disk(0, install.SYSTEM_START).strip(b"\0"), b"")
            writes = self.writes()
            install.write_system(image)
        self.assertEqual((writes, self.writes()), (2, 3))  # the short last piece is always written


class Backup(Tablet):
    def test_only_this_tablets_backup_is_accepted(self) -> None:
        self.fill(install.EBR1, table(0x206800, install.APPS))
        self.fill(install.EBR2, os.urandom(510) + TABLES)
        live = {at: self.on_disk(at, 512) for at in (0, install.EBR1, install.EBR2)}
        folder = self.room / "backup"
        folder.mkdir()
        with self.assertRaises(SystemExit):
            install.check_backup(folder, live, b"")
        image = folder / "mmcblk0.img"
        image.write_bytes(self.disk.read_bytes())
        install.check_backup(folder, live, b"")
        with image.open("r+b") as file:
            file.seek(install.EBR1)
            file.write(os.urandom(100))
        with self.assertRaises(SystemExit):
            install.check_backup(folder, live, b"")
        os.truncate(image, self.size - 512)
        with self.assertRaises(SystemExit):
            install.check_backup(folder, live, b"")

    def restored(self, *options: str) -> Path:
        """A backup, then a storage that differs from it in three places."""
        image = self.room / "original.img"
        self.fill(install.BOOT, b"original boot" * 100)
        self.fill(install.RECOVERY, b"original recovery" * 100)
        self.fill(70 * MIB, b"original file" * 100)
        image.write_bytes(self.disk.read_bytes())
        self.fill(install.BOOT, b"ours" * 1000)
        self.fill(install.RECOVERY, b"rescue system" * 1000)
        self.fill(70 * MIB, b"ours" * 1000)
        with mock.patch("sys.argv", ["restore.py", str(image), "--apps", *options]), mock.patch.object(restore, "wait"):
            self.assertEqual(restore.main(), 0)
        return image

    def test_restoring_keeps_the_rescue_system(self) -> None:
        image = self.restored()
        now, then = self.disk.read_bytes(), image.read_bytes()
        end = install.RECOVERY + install.SLOT
        self.assertTrue(now[:install.RECOVERY] == then[:install.RECOVERY] and now[end:] == then[end:])
        self.assertEqual(now[install.RECOVERY:install.RECOVERY + 13], b"rescue system")

    def test_restoring_everything(self) -> None:
        self.assertTrue(self.restored("--recovery-too").read_bytes() == self.disk.read_bytes())

    def test_checking_writes_nothing(self) -> None:
        self.restored("--check")
        self.assertEqual(self.writes(), 0)

    def test_a_backup_of_another_size_is_refused(self) -> None:
        image = self.room / "small.img"
        image.write_bytes(bytes(512))
        with mock.patch("sys.argv", ["restore.py", str(image)]), self.assertRaises(SystemExit):
            restore.main()


class Installation(Tablet):
    """install.py from its first line to its last, on a tablet that still has Android 4.2."""

    def setUp(self) -> None:
        super().setUp()
        self.use(mock.patch.object(install, "PIECE", 8 * MIB))
        self.use(mock.patch.object(install, "SYSTEM_SIZE", 10 * MIB))
        for name in ("modem_files", "label_again", "read_apps_again"):  # these mount the tablet's own areas
            self.use(mock.patch.object(install, name))
        (self.room / "battery").write_text("80")
        (self.room / "mounts").write_text("tmpfs /tmp tmpfs rw 0 0")
        (self.room / "new-size").write_text(str(install.APPS + install.FILES))
        self.fill(0, os.urandom(512))
        self.fill(install.BOOT, b"ANDROID!" + noise(install.SLOT - 8))
        self.fill(install.EBR1, table(0x206800, install.APPS))
        self.fill(install.EBR2, os.urandom(510) + TABLES)
        self.build, self.backup = self.room / "build", self.room / "backup"
        self.build.mkdir()
        self.backup.mkdir()
        (self.build / "boot.img").write_bytes(b"ANDROID!" + noise(4 * MIB))
        (self.build / "system.img").write_bytes(noise(install.SYSTEM_SIZE))
        (self.backup / "mmcblk0.img").write_bytes(self.disk.read_bytes())

    def install(self, *options: str) -> None:
        with mock.patch("sys.argv", ["install.py", str(self.build), *options]):
            install.main()

    def check_installed(self) -> None:
        old = (self.backup / "mmcblk0.img").read_bytes()
        wanted = bytearray(old)
        for at, data in ((install.BOOT, (self.build / "boot.img").read_bytes().ljust(install.SLOT, b"\0")), (install.SYSTEM_START, (self.build / "system.img").read_bytes()),
                         *zip((install.EBR1, install.EBR2), install.merged(old[install.EBR1:][:512], old[install.EBR2:][:512]))):
            wanted[at:at + len(data)] = data
        self.assertTrue(self.disk.read_bytes() == bytes(wanted))
        self.assertEqual(self.apps.read_bytes(), (self.room / "ours").read_bytes())

    def test_the_first_time(self) -> None:
        self.install("--backup", str(self.backup), "--replace-android")
        self.check_installed()

    def test_nothing_is_written_without_a_backup_and_a_clear_yes(self) -> None:
        for options in ((), ("--replace-android",), ("--backup", str(self.backup))):
            with self.assertRaises(SystemExit):
                self.install(*options)
        self.install("--backup", str(self.backup), "--check")
        self.assertEqual(self.writes(), 0)

    def test_an_update_keeps_the_apps(self) -> None:
        self.install("--backup", str(self.backup), "--replace-android")
        self.apps.write_bytes(self.apps.read_bytes() + b"somebody's files")
        (self.build / "boot.img").write_bytes(b"ANDROID!" + noise(3 * MIB))
        self.install()
        self.check_installed_with_files()

    def check_installed_with_files(self) -> None:
        self.assertTrue(self.apps.read_bytes().endswith(b"somebody's files"))
        self.assertEqual(self.on_disk(install.BOOT, 3 * MIB), (self.build / "boot.img").read_bytes()[:3 * MIB])

    def test_nothing_is_written_with_a_low_battery(self) -> None:
        (self.room / "battery").write_text("29")
        with self.assertRaises(SystemExit):
            self.install("--backup", str(self.backup), "--replace-android")
        self.assertEqual(self.writes(), 0)

    def cut_short(self, stop: int) -> None:
        """The cable is pulled out before this write, or in the middle of it. The same command again has to finish the work."""
        real, before, apps = install.put, self.disk.read_bytes(), self.apps.read_bytes()
        for half in (False, True):
            with self.subTest(half=half):
                self.disk.write_bytes(before)
                self.apps.write_bytes(apps)
                left = [stop]

                def put(offset: int, data: bytes) -> None:
                    left[0] -= 1
                    if not left[0]:
                        if half and len(data) > 512:
                            real(offset, data[:len(data) // 1024 * 512])
                        raise SystemExit("the cable was pulled out")
                    real(offset, data)

                with mock.patch.object(install, "put", put), self.assertRaises(SystemExit):
                    self.install("--backup", str(self.backup), "--replace-android")
                self.install("--backup", str(self.backup), "--replace-android")
                self.check_installed()

    def test_cut_short_at_the_boot_slot(self) -> None:
        self.cut_short(1)

    def test_cut_short_at_the_second_partition_table(self) -> None:
        self.cut_short(2)

    def test_cut_short_at_the_first_partition_table(self) -> None:
        self.cut_short(3)

    def test_cut_short_at_the_system(self) -> None:
        self.cut_short(4)

    def test_cut_short_at_the_end_of_the_system(self) -> None:
        self.cut_short(5)


class RecoverySlot(unittest.TestCase):
    def test_the_slot_is_cut_out_of_whole_megabytes(self) -> None:
        storage = {mib: struct.pack("<I", mib) * (MIB // 4) for mib in range(64)}

        class App(backup.Storage):
            def __init__(self) -> None:
                pass

            def read(self, area: int, mib: int, count: int = MIB) -> bytes:
                return storage[mib][:count]

        slot = recovery.read_slot(App())
        whole = b"".join(storage.values())
        self.assertEqual(slot, whole[recovery.START:recovery.START + recovery.SIZE])


if __name__ == "__main__":
    unittest.main()
