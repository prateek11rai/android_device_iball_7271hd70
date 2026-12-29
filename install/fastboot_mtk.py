#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyusb==1.3.1"]
# ///
"""Talk to this tablet's bootloader, which the stock fastboot tool can't keep up with.

Opening the port again resets the packet counter on the computer but not on
the tablet, so the bootloader drops the first command. This client keeps one
connection open and sends a command again when nothing comes back.

  uv run install/fastboot_mtk.py COMMAND...        for example: getvar:version reboot

uv fetches pyusb in the version named above. The computer also needs libusb
(brew install libusb).
"""
import argparse
import sys

import usb.core
import usb.util

VENDOR, PRODUCT = 0x0BB4, 0x0C01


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("commands", nargs="+")
    args = parser.parse_args()

    tablet = Bootloader()
    for command in args.commands:
        print(f"{command}: {tablet.command(command)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
