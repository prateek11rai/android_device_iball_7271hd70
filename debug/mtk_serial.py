"""Run mtkclient over the macOS serial port without losing bytes.

macOS claims the MediaTek boot-mode USB port for its own serial driver, so
mtkclient's libusb path needs root. Its serial path works unprivileged but
resets the port timeout before every read and discards the output queue after
every write, both of which lose bytes on macOS.

Usage: <mtkclient venv python> mtk_serial.py <mtk args> --serialport
Start it first, then reboot the tablet: one fresh boot per run. Reopening the
port on an already handshaked preloader (MTK_RESUME=1) tends to hang it.
"""
import os
import sys
import time

from mtkclient.Library.Connection import seriallib
from mtkclient.Library import Port as port_mod

POLL_S = 0.05
DEFAULT_DEADLINE_S = 5.0
_orig_handshake = port_mod.Port.run_serial_handshake


def _usbread(self: seriallib.SerialClass, resplen: int | None = None, maxtimeout: int = 0, timeout: int = 0,
             w_max_packet_size: int | None = None) -> bytes | bytearray:
    # Never touch device.timeout per call: on macOS that reconfigures the
    # port and drops bytes that arrive meanwhile.
    if self.device is None:
        return b""
    if self.device.timeout != POLL_S:
        self.device.timeout = POLL_S
    if resplen is None:
        resplen = self.device.in_waiting
    if timeout == 0 and maxtimeout != 0:
        timeout = maxtimeout / 1000
    deadline = time.monotonic() + (max(timeout, 0.1) if timeout else DEFAULT_DEADLINE_S)
    res = bytearray()
    while len(res) < resplen:
        chunk = self.device.read(resplen - len(res))
        if chunk:
            res.extend(chunk)
        elif time.monotonic() > deadline:
            break
    return res


def _write(self: seriallib.SerialClass, command: str | bytes, pktsize: int | None = None) -> bool:
    # Upstream calls flushOutput() after each write, which discards bytes that
    # are still queued. tcdrain() is no substitute: it can block forever.
    if isinstance(command, str):
        command = command.encode()
    data = bytes(command)
    step = pktsize or 512
    for pos in range(0, len(data), step):
        self.device.write(data[pos:pos + step])
    return True


def _usbwrite(self: seriallib.SerialClass, data: bytes, pktsize: int | None = None) -> bool:
    return _write(self, data, pktsize)


def _usbreadwrite(self: seriallib.SerialClass, data: bytes, resplen: int) -> bytes | bytearray:
    _write(self, data)
    return _usbread(self, resplen)


def _handshake(self: port_mod.Port) -> bool:
    # A preloader that was already handshaked answers commands directly.
    try:
        self.cdc.write(b"\xfd")
        reply = self.cdc.read(5, timeout=500)
        if len(reply) == 5 and reply[0] == 0xFD:
            self.info("Device already in command mode.")
            return True
    except Exception:
        pass
    return _orig_handshake(self)


def _handshake_and_drain(self: port_mod.Port) -> bool:
    # The preloader keeps sending "READY" until it is handshaked; leftovers
    # would be read as the reply to the first command.
    ok = _orig_handshake(self)
    if ok:
        time.sleep(0.2)
        self.cdc.device.reset_input_buffer()
    return ok


seriallib.SerialClass.usbread = _usbread
seriallib.SerialClass.write = _write
seriallib.SerialClass.usbwrite = _usbwrite
seriallib.SerialClass.usbreadwrite = _usbreadwrite
port_mod.Port.run_serial_handshake = _handshake_and_drain
if os.environ.get("MTK_RESUME") == "1":
    port_mod.Port.run_serial_handshake = _handshake

from mtkclient.mtk import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
