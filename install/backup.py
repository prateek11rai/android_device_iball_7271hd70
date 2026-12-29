#!/usr/bin/env python3
"""Copy the tablet's whole storage to this computer from running Android 4.2.

Needs the app from install/storage_app installed. Nothing on the storage is
changed. A stopped run continues where it was. The app's server keeps running
until the tablet restarts, and only answers adb.

Apps and settings keep changing during the copy, so that area is not a clean
copy: install/restore.py starts it empty. Copy important app data on its own.

  backup.py OUT_DIR              everything
  backup.py OUT_DIR --firmware   only the parts before Android's own partitions
"""
import argparse
import hashlib
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

MIB = 1 << 20
FIRMWARE_END = 0x3D80000
# mmcblk0boot1 stays out: only root may read it.
AREAS = {"mmcblk0boot0": 1, "mmcblk0": 0}
APP = "org.example.iballstorage/android.app.NativeActivity"


def adb(*args: str) -> str:
    return subprocess.run(["adb", *args], check=True, capture_output=True, text=True).stdout.strip()


class Storage:
    def __init__(self) -> None:
        port = int(adb("forward", "tcp:0", "localabstract:iball-storage"))
        self.socket = self._connect(port)
        if self.socket is None:
            adb("shell", "am", "start", "-n", APP)
            time.sleep(2)
            self.socket = self._connect(port)
        if self.socket is None:
            raise SystemExit("the storage app does not answer")

    def _connect(self, port: int) -> socket.socket | None:
        # adb accepts the connection even when nothing listens on the tablet.
        link = socket.create_connection(("127.0.0.1", port), 10)
        try:
            link.sendall(struct.pack("<4I", 0, 0, 512, 0))
            if link.recv(516, socket.MSG_WAITALL)[:4] == struct.pack("<i", 512):
                return link
        except OSError:
            pass
        link.close()
        return None

    def exactly(self, count: int) -> bytes:
        data = bytearray()
        while len(data) < count:
            piece = self.socket.recv(count - len(data))
            if not piece:
                raise SystemExit("the tablet closed the connection; run it again to continue")
            data += piece
        return bytes(data)

    def read(self, area: int, mib: int, count: int = MIB) -> bytes:
        self.socket.sendall(struct.pack("<4I", area, mib, count, 0))
        size, = struct.unpack("<i", self.exactly(4))
        if size < 0:
            raise SystemExit(f"area {area}, {mib} MiB: error {-size}")
        return self.exactly(size)


def copy(storage: Storage, area: int, out: Path, end: int | None) -> None:
    out.touch()
    done = out.stat().st_size // MIB
    started, first = time.monotonic(), done
    with out.open("r+b") as file:
        file.seek(done * MIB)
        while end is None or done * MIB < end:
            data = storage.read(area, done, MIB if end is None else min(MIB, end - done * MIB))
            file.write(data)
            done += 1
            if done % 16 == 0:
                speed = (done - first) / (time.monotonic() - started)
                print(f"\r{out.name}: {done} MiB, {speed:.1f} MiB/s ", end="", flush=True)
            if len(data) < MIB:
                break
        file.truncate()
    with out.open("rb") as file:
        digest = hashlib.sha256()
        while data := file.read(MIB):
            digest.update(data)
    print(f"\r{out.name}: {out.stat().st_size} bytes, sha256 {digest.hexdigest()}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("--firmware", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    storage = Storage()
    for name, area in AREAS.items():
        firmware = args.firmware and area == 0
        copy(storage, area, args.out / f"{name}{'-firmware' if firmware else ''}.img", FIRMWARE_END if firmware else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
