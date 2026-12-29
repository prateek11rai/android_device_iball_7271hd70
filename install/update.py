#!/usr/bin/env python3
"""Send only what changed to a tablet that runs this port already. For working on it; install.py is the full way.

  update.py BUILD_DIR              files that differ from the last install, and the kernel if it differs
  update.py BUILD_DIR --check      only list them
  update.py BUILD_DIR --test       then run the checks of tests/tablet/check.py that belong to what changed
  update.py BUILD_DIR --thorough   compare with the files themselves, not with the list on the tablet

It works while Android runs. Android restarts by itself when files changed (half a
minute), the whole tablet only for a new kernel or start-up files. The files come
out of system.img in the build VM.
"""
import argparse
import hashlib
import shlex
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from install import BOOT, DISK, SECTOR, SLOT, answers, find_again, wait

LIST = "etc/port-files.txt"
STAGE = "/data/local/tmp/update"
# Read once when the tablet starts, so a restart of Android alone isn't enough.
NEEDS_REBOOT = ("build.prop", "etc/init/", "vendor/etc/init/", "vendor/build.prop", "etc/selinux/", "vendor/etc/selinux/",
                "vendor/manifest.xml", "etc/firmware/", "bin/6620_launcher", "bin/wmt_loader")
APP_DIRS = ("app/", "priv-app/")
# Part of a file's name, and the checks to run after it changed. A new kernel gets all of them.
TESTS = {
    "modem": "3g", "ril": "3g", "ccci": "3g", "phone": "3g", "camera": "cameras", "libcam": "cameras", "Snap": "cameras",
    "codec": "video", "Omx": "video", "media_": "video", "sensors": "motion", "audio": "sound", "wifi": "wi-fi", "wpa": "wi-fi",
    "6620": "radio", "wmt": "radio", "bluetooth": "bluetooth", "libbt": "bluetooth", "FMRadio": "fm", "gps": "gps", "mnld": "gps",
    "SystemUI": "system bar", "hwcomposer.mt": "system bar", "gralloc": "graphics", "hwcomposer": "graphics", "egl/": "graphics", "lights": "backlight", "suspend": "backlight",
}


def shell(command: str, timeout: float = 120) -> str:
    """Run on the tablet; a lost USB connection is tried again, a failed command stops."""
    for _ in range(3):
        try:
            done = subprocess.run(["adb", "shell", f"{{ {command}\n}} && echo it-is-so"], check=False, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            done = None
        if done and done.stdout.rstrip().endswith("it-is-so"):
            return done.stdout.rstrip().removesuffix("it-is-so").rstrip()
        if done and answers("true"):
            raise SystemExit(f"failed on the tablet: {command[:80]}\n{done.stdout}{done.stderr}")
        find_again()
        time.sleep(6)
    raise SystemExit("the tablet doesn't answer")


def push(source: Path, target: str) -> None:
    subprocess.run(["adb", "push", source, target], check=True, capture_output=True, timeout=300)


def parse(text: str) -> dict[str, str]:
    """File name to everything else that is known about it."""
    return {parts[5]: " ".join(parts[:5]) for line in text.splitlines() if len(parts := line.split(" ", 5)) == 6}


def really_there() -> dict[str, str]:
    """The tablet's files, summed up one by one. Takes about a minute."""
    one = "cd /system; find . ! -type d -print0 | xargs -0"
    commands = (f"{one} stat -c '%a %u %g %n'", f"{one} ls -1dZ", "cd /system; find . -type f -print0 | xargs -0 md5sum",
                "cd /system; find . -type l | while read -r f; do echo \"$f\"; readlink \"$f\"; done")
    rights, labels, sums, links = (shell(command, timeout=600).splitlines() for command in commands)
    label = {name: text for text, name in (line.split(None, 1) for line in labels)}  # padded columns
    what = {name: total for total, _, name in (line.partition("  ") for line in sums)}
    what |= {name: f"->{target}" for name, target in zip(links[::2], links[1::2], strict=True)}
    found = {name.removeprefix("./"): f"{mode} {uid} {gid} {label.get(name.partition(' -> ')[0], '?')} {what.get(name, '?')}"
             for mode, uid, gid, name in (line.split(" ", 3) for line in rights)}
    found.pop(LIST, None)
    return found


def fetch(build: Path, names: list[str], archive: Path) -> None:
    """Take files out of system.img, in the VM: a Mac can't read this file system."""
    script = (f"set -e; sudo mkdir -p /mnt/new; sudo mount -o loop,ro,noload {shlex.quote(str(build / 'system.img'))} /mnt/new; "
              "sudo tar cf - -C /mnt/new --null -T - || true; sudo umount /mnt/new")
    with archive.open("wb") as out:
        subprocess.run(["colima", "ssh", "-p", "rom", "--", "sh", "-c", script], input="\0".join(names).encode(), stdout=out, check=True)


def put_files(build: Path, new: dict[str, str], changed: list[str], gone: list[str], android: bool) -> None:
    files = [name for name in changed if " ->" not in new[name]]
    lines = ["set -e", "mount -o remount,rw /system", *(["stop"] if android else [])]
    lines += [f"rm -f {shlex.quote(f'/system/{name}')}" for name in gone]
    lines += [f"rmdir -p {shlex.quote(f'/system/{folder}')} 2>/dev/null || true"
              for folder in sorted({str(Path(name).parent) for name in gone}, reverse=True)]
    for name in changed:
        mode, uid, gid, label, what = new[name].split(" ", 4)
        target = shlex.quote(f"/system/{name}")
        lines.append(f"mkdir -p {shlex.quote(str(Path('/system', name).parent))}")
        if what.startswith("->"):
            lines.append(f"rm -f {target}; ln -s {shlex.quote(what[2:])} {target}; chcon -h {label} {target}")
            continue
        # Next to its place first, then swapped in: a program that has the old file open keeps it. A large one makes room.
        lines.append(f"[ $(stat -c %s {shlex.quote(f'{STAGE}/{name}')}) -lt 20000000 ] || rm -f {target}")
        lines.append(f"cp {shlex.quote(f'{STAGE}/{name}')} {target}.new; chown {uid}:{gid} {target}.new; chmod {mode} {target}.new; "
                     f"chcon {label} {target}.new; [ $(md5sum < {target}.new | cut -c1-32) = {what} ]; mv -f {target}.new {target}")
    lines += [f"cp {STAGE}/list /system/{LIST}; chmod 644 /system/{LIST}; chcon u:object_r:system_file:s0 /system/{LIST}",
              f"rm -rf {STAGE}; sync; mount -o remount,ro /system || true"]
    with tempfile.TemporaryDirectory() as folder:
        archive, script = Path(folder, "files.tar"), Path(folder, "run.sh")
        shell(f"rm -rf {STAGE}; mkdir -p {STAGE}")
        if files:
            fetch(build, files, archive)
            push(archive, f"{STAGE}.tar")
            shell(f"tar xf {STAGE}.tar -C {STAGE} && rm {STAGE}.tar")
        push(build / "files.txt", f"{STAGE}/list")
        script.write_text("\n".join(lines) + "\n")
        push(script, f"{STAGE}.sh")
    shell(f"sh {STAGE}.sh && rm {STAGE}.sh", timeout=600)
    print(f"PASS  {len(changed)} files written and checked, {len(gone)} removed", flush=True)


def boot_differs(boot: bytes, start: int = 0, size: int = SLOT) -> bool:
    """Compare the boot slot, or a part of it, with a build."""
    there = shell(f"dd if={DISK} bs={SECTOR} skip={(BOOT + start) // SECTOR} count={size // SECTOR} 2>/dev/null | md5sum")[:32]
    return there != hashlib.md5(boot[start:start + size], usedforsecurity=False).hexdigest()


def kernel_differs(boot: bytes) -> bool:
    size, page = struct.unpack_from("<I", boot, 8)[0], struct.unpack_from("<I", boot, 36)[0]
    return boot_differs(boot, page, size // SECTOR * SECTOR)


def put_boot(boot: bytes) -> None:
    with tempfile.NamedTemporaryFile() as file:
        file.write(boot)
        file.flush()
        push(Path(file.name), "/data/local/tmp/boot.img")
    if shell("md5sum < /data/local/tmp/boot.img")[:32] != hashlib.md5(boot, usedforsecurity=False).hexdigest():
        raise SystemExit("the transfer to the tablet was damaged; run this again")
    shell(f"/sbin/busybox dd if=/data/local/tmp/boot.img of={DISK} bs={SECTOR} seek={BOOT // SECTOR} conv=notrunc 2>&1 && sync && "
          "echo 3 > /proc/sys/vm/drop_caches && rm /data/local/tmp/boot.img")
    if boot_differs(boot):
        raise SystemExit("FAIL  the boot slot differs after writing. Don't restart the tablet; run this again")
    print("PASS  boot slot written and read back", flush=True)


def test(changed: list[str], kernel: bool) -> int:
    words = [] if kernel else sorted({check for part, check in TESTS.items() if any(part in name for name in changed)} | {"stays up"})
    if set(changed) & {"etc/iball/defaults.sh", "etc/iball/slim.sh"}:
        print("NOTE  defaults.sh and slim.sh only run on the first start: this tablet keeps its settings. docs/customizing.md says how to try them", flush=True)
    print("checks:", ", ".join(words) or "all", flush=True)
    return subprocess.run([sys.executable, Path(__file__).parents[1] / "tests/tablet/check.py", *words], check=False).returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--thorough", action="store_true")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    build, began = args.build.resolve(), time.monotonic()

    new = parse((build / "files.txt").read_text())
    boot = (build / "boot.img").read_bytes().ljust(SLOT, b"\0")
    subprocess.run(["adb", "root"], check=False, capture_output=True)
    wait("[ $(id -u) = 0 ]", 60, "tablet")
    if shell("getprop ro.product.device") != "iball_7271hd70":
        raise SystemExit("this isn't a tablet with the port")
    known = "" if args.thorough else shell(f"cat /system/{LIST} 2>/dev/null || true")
    old = parse(known) or really_there()
    changed = [name for name in new if old.get(name) != new[name]]
    gone = [name for name in old if name not in new]
    slot = boot_differs(boot)
    kernel = slot and kernel_differs(boot)
    for name in changed + [f"{name} (removed)" for name in gone] + ["the kernel"] * kernel + ["the start-up files"] * (slot and not kernel):
        print("  ", name)
    if args.check or not (changed or gone or slot):
        print("nothing to do" if not (changed or gone or slot) else "nothing written")
        return 0

    reboot = slot or any(name.startswith(NEEDS_REBOOT) for name in changed + gone)
    android = not reboot and not all(name.startswith(APP_DIRS) and name in old and name in new for name in changed + gone)
    if changed or gone:
        put_files(build, new, changed, gone, android or reboot)
        if android or reboot:  # see read_apps_again() in install.py
            shell("rm -rf /data/system/package_cache")
    if slot:
        put_boot(boot)
    if reboot:
        subprocess.run(["adb", "reboot"], check=False, timeout=30)
        time.sleep(20)
        wait("[ $(getprop sys.boot_completed) = 1 ]", 180, "the tablet started again")
    elif android:
        shell("setprop service.bootanim.exit 0; start")
        time.sleep(5)
        wait("[ $(getprop init.svc.bootanim) = stopped ] && pidof system_server > /dev/null", 120, "Android started again")
    else:
        # A running app keeps its old files; ending it is enough.
        shell("for a in $(pm list packages -f | sed -n 's|^package:/system/\\(.*\\)/[^/]*=\\(.*\\)|\\1=\\2|p'); do "
              + "".join(f"[ ${{a%%=*}} = {shlex.quote(str(Path(name).parent))} ] && am force-stop ${{a#*=}}; " for name in changed) + "done; true")
    print(f"done after {time.monotonic() - began:.0f} s", flush=True)
    return test(changed + gone, kernel) if args.test else 0


if __name__ == "__main__":
    raise SystemExit(main())
