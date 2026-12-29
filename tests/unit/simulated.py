"""A made-up tablet for the installer's tests: a file stands for its storage, and a few lines here for `adb`.

The installer runs unchanged. Its commands for the tablet (dd, md5sum, gunzip...) really run, here on the computer,
with the tablet's paths turned into paths of a temporary folder. The real adb is never started.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "install"), str(ROOT / "rom")]
import install  # noqa: E402

MIB = 1 << 20
PATHS = (("/data/local/tmp/", ""), ("/tmp/", ""), ("/dev/block/mmcblk0", "disk"), ("/sys/block/mmcblk0/mmcblk0p7/size", "new-size"),
         ("/sys/block/mmcblk0/size", "size"), ("/sys/class/power_supply/battery/capacity", "battery"), ("/proc/sys/vm/drop_caches", "dropped"),
         ("/proc/mounts", "mounts"), ("/sbin/rescue.sh", "rescue"))
# What a computer doesn't have, or what mustn't run on it. Making a file system leaves its size there, as the real one does.
STAND_INS = """getprop() { echo 1; }; id() { echo 0; }; restart() { :; }; blockdev() { :; }; mount() { :; }; umount() { :; }
mke2fs() { for last; do :; done; [ "$last" != "$PWD/diskp7" ] || cp ours "$last"; }
"""


def noise(size: int) -> bytes:
    """No two blocks of 4 KB are the same, but it packs fast."""
    block = os.urandom(4080)
    return b"".join(block + at.to_bytes(16, "big") for at in range(size // 4096 + 1))[:size]


def superblock(blocks: int) -> bytes:
    """The start of an ext4 file system with that many blocks of 4 KB."""
    data = bytearray(4096)
    struct.pack_into("<I", data, 1024 + 4, blocks)
    struct.pack_into("<I", data, 1024 + 24, 2)
    struct.pack_into("<H", data, 1024 + 56, 0xEF53)
    return bytes(data)


class Tablet(unittest.TestCase):
    """A test with an empty made-up tablet of 80 MB."""
    size = 80 * MIB

    def setUp(self) -> None:
        self.room = Path(tempfile.mkdtemp(prefix="tablet-")).resolve()
        self.addCleanup(shutil.rmtree, self.room)
        self.disk, self.apps = self.room / "disk", self.room / "diskp7"
        with self.disk.open("wb") as file:
            file.truncate(self.size)
        self.apps.write_bytes(superblock(655104))  # Android 4.2's
        (self.room / "ours").write_bytes(superblock((install.APPS + install.FILES) // 8))
        (self.room / "size").write_text(str(self.size // 512))
        (self.room / "rescue").touch()
        self.log: list[str] = []
        self.lost = 0  # so many calls fail, as without a cable
        self.cut = False  # a file arrives, but not all of it
        self.other: bytes | None = None  # this arrives instead
        self.real_run = subprocess.run
        for change in (mock.patch("subprocess.run", self.run_program), mock.patch.object(install, "USB_RESET", self.room / "none"),
                       mock.patch("time.sleep"), mock.patch("builtins.print")):
            self.use(change)

    def use(self, change: "mock._patch[object]") -> None:
        """Until the end of this test."""
        change.start()
        self.addCleanup(change.stop)

    def here(self, text: str) -> str:
        for there, name in PATHS:
            text = text.replace(there, f"@ROOM@{name}")
        return text.replace("/sbin/busybox ", "").replace("@ROOM@", f"{self.room}/")

    def run_program(self, command: list[str], check: bool = False, timeout: float | None = None, capture_output: bool = False) -> subprocess.CompletedProcess[bytes]:
        """subprocess.run, for adb only."""
        program, what, *rest = map(str, command)
        self.assertEqual(program, "adb")
        self.log.append(" ".join([what, *rest]))
        done = subprocess.CompletedProcess(command, 0, b"", b"")
        if self.lost:
            self.lost -= 1
            done = subprocess.CompletedProcess(command, 1, b"", b"error: device not found")
        elif what == "push":
            data = Path(rest[0]).read_bytes()
            Path(self.here(rest[1])).write_bytes(self.other or (data[:100] if self.cut else data))
        elif what in ("shell", "exec-out"):
            done = self.real_run(["sh", "-c", STAND_INS + self.here(" ".join(rest))], cwd=self.room, capture_output=True, timeout=timeout)
        if check:
            done.check_returncode()
        return done

    def on_disk(self, offset: int, size: int) -> bytes:
        with self.disk.open("rb") as file:
            file.seek(offset)
            return file.read(size)

    def fill(self, offset: int, data: bytes) -> None:
        with self.disk.open("r+b") as file:
            file.seek(offset)
            file.write(data)

    def writes(self) -> int:
        """How many commands wrote to the storage."""
        return sum(" of=/dev/block/" in line for line in self.log)
