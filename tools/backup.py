#!/usr/bin/env python3
"""Copy the tablet's whole storage to this computer, checking every piece.

The tablet must be running the testboot image, which shows up as a USB serial
port. Nothing is written to the tablet. A stopped run continues where it was.

  backup.py /dev/cu.usbmodemXXXX OUT_DIR [--mib N]
"""
import argparse
import hashlib
import os
import select
import sys
import termios
import time
import tty
from pathlib import Path

MIB = 1024 * 1024
STEP = 8
PARTS = ("mmcblk0boot0", "mmcblk0boot1", "mmcblk0")


class Link:
    def __init__(self, fd: int) -> None:
        self.fd = fd
        self.buffer = b""

    def write(self, text: str) -> None:
        os.write(self.fd, text.encode())

    def _fill(self, timeout: float) -> bool:
        if not select.select([self.fd], [], [], timeout)[0]:
            return False
        data = os.read(self.fd, 65536)
        self.buffer += data
        return bool(data)

    def line(self, timeout: float = 20) -> str:
        while b"\n" not in self.buffer:
            if not self._fill(timeout):
                raise TimeoutError("the tablet went quiet")
        raw, self.buffer = self.buffer.split(b"\n", 1)
        return raw.decode("ascii", "replace").strip()

    def exactly(self, size: int, timeout: float = 10) -> bytes:
        parts, have = [self.buffer], len(self.buffer)
        self.buffer = b""
        while have < size:
            if not self._fill(timeout):
                raise TimeoutError(f"{size - have} bytes missing")
            parts.append(self.buffer)
            have += len(self.buffer)
            self.buffer = b""
        data = b"".join(parts)
        self.buffer = data[size:]
        return data[:size]

    def drain(self) -> None:
        while self._fill(1):
            self.buffer = b""
        self.buffer = b""

    def start_server(self) -> None:
        self.drain()
        self.write("exec sh /serve\n")
        while self.line() != "READY":
            pass

    def ask(self, text: str) -> str:
        self.write(text + "\n")
        return self.line()


def fetch(link: Link, device: str, skip: int, count: int, tries: int = 5) -> bytes:
    for attempt in range(tries):
        try:
            digest, size = link.ask(f"load {device} {skip} {count}").split()
            zeros = bytes(int(size))
            if hashlib.md5(zeros).hexdigest() == digest:
                return zeros
            link.write("send\n")
            data = link.exactly(int(size))
            if hashlib.md5(data).hexdigest() == digest:
                return data
            print(f"  piece at {skip} MiB arrived damaged, again ({attempt + 1})")
        except (TimeoutError, ValueError) as error:
            print(f"  piece at {skip} MiB: {error}, again ({attempt + 1})")
        link.drain()
    raise SystemExit(f"gave up at {device} {skip} MiB; run it again to continue")


def copy(link: Link, name: str, out: Path, limit: int | None) -> None:
    total = int(link.ask(f"size {name}"))
    if limit is not None:
        total = min(total, limit * MIB)
    out.touch()
    # Only whole pieces count as done.
    done = out.stat().st_size // (STEP * MIB) * STEP
    started, first = time.monotonic(), done
    with out.open("r+b") as file:
        file.seek(done * MIB)
        while done * MIB < total:
            count = min(STEP, -(-(total - done * MIB) // MIB))
            data = fetch(link, f"/dev/{name}", done, count)
            if len(data) != min(count * MIB, total - done * MIB):
                raise SystemExit(f"{name}: short read at {done} MiB")
            file.write(data)
            done += count
            speed = (done - first) / max(time.monotonic() - started, 0.001)
            print(f"\r{name}: {done} of {-(-total // MIB)} MiB, {speed:.1f} MiB/s ", end="", flush=True)
        file.truncate(total)
    with out.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    print(f"\n{name}: {total} bytes, sha256 {digest}")
    sums = out.parent / "SHA256SUMS"
    others = [x for x in sums.read_text().splitlines() if not x.endswith(f"  {out.name}")] if sums.exists() else []
    sums.write_text("\n".join([*others, f"{digest}  {out.name}"]) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("port")
    parser.add_argument("out", type=Path)
    parser.add_argument("--mib", type=int, help="stop after this many MiB of each part")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    fd = os.open(args.port, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(fd)
    termios.tcflush(fd, termios.TCIOFLUSH)
    link = Link(fd)
    link.start_server()
    for name in PARTS:
        copy(link, name, args.out / f"{name}.img", args.mib)
    print(link.ask("reboot"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
