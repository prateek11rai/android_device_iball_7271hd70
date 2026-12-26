#!/usr/bin/env python3
"""Give LineageOS what the tablet's 3G modem and radio chip need, from the backup of the same tablet.

  modem.py BACKUP_DIR                 copy the files; 3G is on after the next start
  modem.py BACKUP_DIR --signal-only   the same, but calls, SMS and mobile data are refused
  modem.py --signal-only | --all      change that later, without the backup
  modem.py --off | --on               switch 3G off or on, from the next start
  modem.py --state                    what the modem does now

Wi-Fi, Bluetooth and GPS get this tablet's own addresses and calibration too.
Without them Wi-Fi works with a new address after every start.

The modem runs the firmware that came with Android 4.2, and needs the radio
calibration, SIM lock data and IMEI of this one tablet. They are in no image and
no download. The tablet has to run LineageOS with USB debugging; install.py calls
this by itself when it is given the backup.
"""
import argparse
import hashlib
import io
import struct
import subprocess
import tarfile
import tempfile
from pathlib import Path

from ext4 import Area
from update import shell

from install import DATA_ENTRY, EBR1, SECTOR, SYSTEM_START

PROTECT = {"protect_f": 0x900000, "protect_s": 0x1300000}
FIRMWARE = ("modem_1_wg_n.img", "catcher_filter_1_wg_n.bin")
CHIP = ("WIFI", "WIFI_CUSTOM", "BT_Addr", "GPS")  # the radio chip's settings, in nvram/APCFG/APRDEB
RADIO = 1001  # the group of Android's phone service
STAGE = "/data/local/tmp/modem.tar"


def collect(image: Path) -> dict[str, bytes]:
    """File name below /data to content."""
    with image.open("rb") as file:
        file.seek(EBR1 + DATA_ENTRY + 8)
        data_start = EBR1 + struct.unpack("<I", file.read(4))[0] * SECTOR
    system, data = Area(image, SYSTEM_START), Area(image, data_start)
    files = {f"modem/firmware/{name}": system.read(f"etc/firmware/{name}") for name in FIRMWARE}
    for name, start in PROTECT.items():
        files |= {f"modem/{name}/md/{k}": v for k, v in Area(image, start).files("md").items()}
    settings = data.files("nvram/md/NVRAM")
    if not any(name.startswith("NVD_IMEI/") for name in settings) or not any(name.startswith("CALIBRAT/") for name in settings):
        raise SystemExit("the backup has no modem settings: was it made from a tablet that had started Android 4.2?")
    chip = {f"nvram/APCFG/APRDEB/{k}": v for k, v in data.files("nvram/APCFG/APRDEB").items() if k in CHIP}
    return files | chip | {f"nvram/md/NVRAM/{k}": v for k, v in settings.items()}


def pack(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        folders = {str(p) for name in files for p in Path(name).parents} - {".", "nvram"}
        for name in sorted(folders):
            entry = tarfile.TarInfo(name)
            entry.type, entry.gid = tarfile.DIRTYPE, RADIO
            entry.mode = 0o755 if name in ("modem", "modem/firmware") or name.startswith("nvram/APCFG") else 0o770
            tar.addfile(entry)
        for name, content in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.size, entry.gid = len(content), RADIO
            entry.mode = 0o644 if name.startswith(("modem/firmware/", "modem/mode", "nvram/APCFG/")) else 0o660
            tar.addfile(entry, io.BytesIO(content))
    return out.getvalue()


def copy(backup: Path, signal_only: bool) -> None:
    folder = next((p for p in (backup, backup / "full") if (p / "mmcblk0.img").exists()), None)
    if folder is None:
        raise SystemExit("no mmcblk0.img in the backup folder")
    files = collect(folder / "mmcblk0.img") | {"modem/mode": b"signal\n" if signal_only else b"all\n"}
    if shell("cat /sys/kernel/ccci/boot") != "md1:0":
        shell("mkdir -p /data/modem && touch /data/modem/off")
        raise SystemExit("the modem is running and would write over the files. It is off from the next start: restart, then run this again")
    with tempfile.NamedTemporaryFile() as file:  # only this user may read it
        file.write(pack(files))
        file.flush()
        subprocess.run(["adb", "push", file.name, STAGE], check=True, capture_output=True, timeout=120)
    shell(f"chmod 600 {STAGE}; rm -rf /data/modem /data/nvram/md; tar xf {STAGE} -C /data; e=$?; rm {STAGE}; [ $e = 0 ]")
    shell("sync")
    there = dict(reversed(line.split(maxsplit=1)) for line in
                 shell("cd /data; find modem nvram -type f -print0 | xargs -0 md5sum").splitlines())
    wrong = [name for name, content in files.items() if there.get(name) != hashlib.md5(content, usedforsecurity=False).hexdigest()]
    if wrong:
        raise SystemExit(f"{len(wrong)} files arrived damaged; run it again")
    print(f"PASS  {len(files)} files for the modem copied and checked. 3G starts with the next restart"
          f"{', for signal only' if signal_only else ''}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("backup", type=Path, nargs="?")
    parser.add_argument("--signal-only", action="store_true")
    for name in ("--all", "--on", "--off", "--state"):
        parser.add_argument(name, action="store_true")
    args = parser.parse_args()
    subprocess.run(["adb", "root"], check=False, capture_output=True)
    subprocess.run(["adb", "wait-for-device"], check=True, timeout=60)
    if args.backup:
        copy(args.backup, args.signal_only)
    elif args.signal_only or args.all:
        shell(f"[ -d /data/modem/firmware ] && echo {'signal' if args.signal_only else 'all'} > /data/modem/mode && chmod 644 /data/modem/mode && sync")
        print("Calls, SMS and mobile data are", "refused" if args.signal_only else "possible", "from the next start")
    elif args.off:
        shell("mkdir -p /data/modem; touch /data/modem/off; sync")
        print("3G is off from the next start")
    elif args.on:
        shell("rm -f /data/modem/off; sync")
        print("3G is on from the next start")
    elif args.state:
        print(shell("cat /sys/kernel/ccci/boot; getprop iball.modem.mode; ls /data/modem; dmesg | grep 'modem: '; true"))
    else:
        parser.error("BACKUP_DIR, --signal-only, --all, --on, --off or --state")


if __name__ == "__main__":
    main()
