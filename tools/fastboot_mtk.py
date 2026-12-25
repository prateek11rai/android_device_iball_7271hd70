#!/usr/bin/env python3
"""Talk to this tablet's bootloader, which the stock fastboot tool can't keep up with.

Opening the port again resets the packet counter on the computer but not on
the tablet, so the bootloader drops the first command. This client keeps one
connection open and sends a command again when nothing comes back.

  fastboot_mtk.py COMMAND...        for example: getvar:version reboot
  fastboot_mtk.py --flash recovery IMAGE [COMMAND...]

Needs pyusb.
"""
import argparse
import sys
from pathlib import Path

import usb.core
import usb.util

VENDOR, PRODUCT = 0x0BB4, 0x0C01
CHUNK = 16 * 1024
FLASHABLE = ("recovery",)


class Bootloader:
    def __init__(self) -> None:
        device = usb.core.find(idVendor=VENDOR, idProduct=PRODUCT)
        if device is None:
            raise SystemExit("no tablet in fastboot mode")
        interface = device.get_active_configuration()[(0, 0)]
        ends = {usb.util.endpoint_direction(e.bEndpointAddress): e for e in interface}
        self.reader, self.writer = ends[usb.util.ENDPOINT_IN], ends[usb.util.ENDPOINT_OUT]

    def _reply(self, timeout_ms: int) -> str | None:
        try:
            return bytes(self.reader.read(512, timeout_ms)).decode("ascii", "replace")
        except usb.core.USBTimeoutError:
            return None

    def command(self, text: str, tries: int = 4, timeout_ms: int = 1500) -> str:
        for _ in range(tries):
            self.writer.write(text.encode(), timeout_ms)
            reply = self._reply(timeout_ms)
            while reply is not None and reply.startswith("INFO"):
                print(f"  {reply[4:]}")
                reply = self._reply(timeout_ms)
            if reply is not None:
                return reply
        return "no reply"

    def flash(self, partition: str, image: bytes) -> str:
        # Prove the connection first: a lost "download:" must not be followed by data.
        if not self.command("getvar:version").startswith("OKAY"):
            return "no reply"
        reply = self.command(f"download:{len(image):08x}", tries=1, timeout_ms=5000)
        if reply != f"DATA{len(image):08x}":
            return f"download refused: {reply}"
        for start in range(0, len(image), CHUNK):
            self.writer.write(image[start:start + CHUNK], 5000)
        reply = self._reply(20000)
        if reply is None or not reply.startswith("OKAY"):
            return f"transfer failed: {reply}"
        return self.command(f"flash:{partition}", tries=1, timeout_ms=60000)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--flash", nargs=2, metavar=("PARTITION", "IMAGE"))
    parser.add_argument("commands", nargs="*")
    args = parser.parse_args()
    if args.flash and args.flash[0] not in FLASHABLE:
        parser.error(f"only {', '.join(FLASHABLE)} may be flashed")

    tablet = Bootloader()
    if args.flash:
        reply = tablet.flash(args.flash[0], Path(args.flash[1]).read_bytes())
        print(f"flash {args.flash[0]}: {reply}")
        if not reply.startswith("OKAY"):
            return 1
    for command in args.commands:
        print(f"{command}: {tablet.command(command)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
