#!/usr/bin/env python3
"""The unit tests, several at the same time.

  run.py                 all of them
  run.py selftest        put faults into a copy of the tools, one by one, and see that the tests notice each

They are ordinary unittest files, so `python3 -m unittest` in this folder runs them too.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
AT_ONCE = min(os.cpu_count() or 2, 8)
# File, what is there, what a slip of the finger could make of it
FAULTS = (
    ("install/install.py", "0x1D80000, 0x2380000", "0x1D80000, 0x1D80000"),
    ("install/install.py", "SYSTEM_START, SYSTEM_SIZE = 0x3D80000", "SYSTEM_START, SYSTEM_SIZE = 0x3C80000"),
    ("install/install.py", "seek={offset // SECTOR} conv", "seek={offset // SECTOR + 1} conv"),
    ("install/install.py", 'if shell("md5sum /tmp/piece").split()[0] != md5(data):', "if False:"),
    ("install/install.py", "    if got != md5(data):", "    if False:"),
    ("install/install.py", "two[446:446 + 16]", "two[462:462 + 16]"),
    ("install/install.py", "done = tables and not old_apps()", "done = tables"),
    ("install/install.py", "EBR2: two, BOOT: boot", "EBR2: two, 0: boot"),
    ("install/install.py", "<= APPS * SECTOR", ">= APPS * SECTOR"),
    ("install/restore.py", "RECOVERY <= at + i < RECOVERY + SLOT", "RECOVERY <= at + i < RECOVERY"),
    ("install/recovery.py", "data[START % MIB:START % MIB + SIZE]", "data[:SIZE]"),
    ("install/logo.py", "START, SIZE, SECTOR = 0x3000000, 0x300000", "START, SIZE, SECTOR = 0x3000000, 0x380000"),
    ("install/logo.py", "wide[HEIGHT - 1 - x][y]", "wide[x][y]"),
    ("install/modem.py", '"protect_f": 0x900000', '"protect_f": 0x1300000'),
    ("install/modem.py", 'else 0o660', "else 0o666"),
    ("install/ext4.py", "elif a <= 0x8000:", "else:"),
    ("install/backup.py", "done = out.stat().st_size // MIB", "done = out.stat().st_size // MIB + 1"),
    ("install/update.py", '"mnld": "gps"', '"mnld": "satnav"'),
    ("rom/make_bootimg.py", "0x10008000, 0x11000000", "0x10008000, 0x10000000"),
    ("rom/make_bootimg.py", "0o100755 if os.access(path, os.X_OK) else 0o100644", "0o100644"),
    ("rom/apk.py", 'struct.pack_into("<I", tail, 16, len(body))', "pass"),
)


def names(suite: unittest.TestSuite) -> Iterator[str]:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from names(item)
        else:
            yield item.id()


def run(folder: Path, tests: list[str]) -> tuple[bool, str]:
    done = subprocess.run([sys.executable, "-B", "-W", "ignore::ResourceWarning", "-m", "unittest", "-f", *tests],
                          cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return done.returncode == 0, done.stderr


def selftest(tests: list[str]) -> int:
    def noticed(fault: tuple[str, str, str]) -> bool:
        name, there, wrong = fault
        with tempfile.TemporaryDirectory() as folder:
            for part in ("install", "rom", "docs", "tests"):
                shutil.copytree(ROOT / part, Path(folder, part), ignore=shutil.ignore_patterns("*.apk", "*.jpg", "bin", "clips", "screens", "__pycache__"))
            text = Path(folder, name).read_text()
            if text.count(there) != 1:
                raise SystemExit(f"{name}: not there once: {there}")
            Path(folder, name).write_text(text.replace(there, wrong))
            return not run(Path(folder, "tests/unit"), quick)[0]

    quick = [name for name in tests if "cut_short" not in name] + [name for name in tests if "second_partition" in name or "at_the_system" in name]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(noticed, FAULTS))
    for fault, seen in zip(FAULTS, found):
        print("found " if seen else "MISSED", f"{fault[0]}: {fault[2]}")
    print(f"{sum(found)} of {len(FAULTS)} as expected")
    return int(not all(found))


def main() -> int:
    sys.path.insert(0, str(HERE))
    tests = list(names(unittest.defaultTestLoader.discover(str(HERE))))
    if sys.argv[1:] == ["selftest"]:
        return selftest(tests)
    if sys.argv[1:]:
        print(__doc__)
        return 2
    with ThreadPoolExecutor(AT_ONCE) as pool:
        results = list(pool.map(lambda i: run(HERE, tests[i::AT_ONCE]), range(AT_ONCE)))
    for good, text in results:
        if not good:
            print(text)
    print(f"{len(tests)} tests" if all(good for good, _ in results) else "some of the tests failed")
    return int(not all(good for good, _ in results))


if __name__ == "__main__":
    sys.exit(main())
