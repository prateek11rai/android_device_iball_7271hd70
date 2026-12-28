#!/usr/bin/env python3
"""Turn a finished LineageOS 15.1 for another 32-bit phone into one for this tablet.

Run as root on Linux. It copies the other phone's system, removes that phone's
own drivers, and adds this chip's compiled files plus the settings in rom/.

  assemble.py --base MOUNTED_SYSTEM --base-ramdisk DIR --chip CHIP_FILES
              --ion LIBION --suspend LIBSUSPEND --sensors LIBSENSORS --curl LIBCURL
              --camadapter LIBCAMADAPTER --codecs LIBCODECS --ril LIBMODEM_RIL --recovery RECOVERY_FILES
              --restart PROGRAM --busybox FILE --out DIR [--adb-key KEY.pub]

It leaves system.img, ramdisk/ for the boot slot and rescue/ for the recovery
slot in DIR. With --adb-key that computer may connect from the first start, as
root; without it Android asks on the screen, and the rescue system lets any
computer in.
"""
import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # python3 -I leaves it out
import apk  # noqa: E402
import browser_app  # noqa: E402
import camera_app  # noqa: E402
import home_screen  # noqa: E402
sys.path.insert(0, str(HERE / "sepolicy"))
from policy import Policy  # noqa: E402

SYSTEM_SIZE = 870400 * 1024  # the tablet's own system partition

# Loaded by name at run time, so nothing links to them.
CHIP_ROOTS = (
    "lib/egl/libEGL_mali.so", "lib/egl/libGLESv1_CM_mali.so", "lib/egl/libGLESv2_mali.so",
    "lib/hw/gralloc.mt6582.so", "lib/hw/hwcomposer.mt6582.so", "lib/hw/lights.default.so",
    "lib/hw/audio.primary.mt6582.so", "lib/libbt-vendor.so", "lib/hw/gps.default.so", "xbin/mnld",
    "lib/hw/camera.mt6582.so", "lib/libcam_platform.so", "lib/libcam.device1.so",
    "lib/libstagefrighthw.so", "lib/libMtkOmxCore.so", "lib/libMtkOmxVdec.so", "lib/libMtkOmxVenc.so",
    "lib/libfmjni.so", "lib/libfmcust.so",
)
# Never published. rom/libcodecs has what the video decoder needs of them, under the first name.
CODECS = "libcodecs.so"
MISSING = ("libgui_ext.so", "libmmprofile.so", "libmhalImageCodec.so")
# What the video decoder calls and rom/libcodecs answers first, under a name that starts with x.
DECODER_CALLS = (
    b"eVDecDrvGetParam", b"eVDecDrvQueryCapability", b"gralloc_extra_query", b"ion_mmap", b"ion_munmap",
    b"_ZN12DpBlitStream12setDstBufferEPPvS1_Pjj",
    b"_ZN12DpBlitStream12setDstConfigEiiii13DP_COLOR_ENUM15DP_PROFILE_ENUM17DpInterlaceFormatP6DpRect8DpSecureb",
)
# Its code for pictures that go to the screen: place, old and new bytes, why. See rom/libcodecs.
DECODER_CODE = (
    (0x80BA, "1c50", "1c20", "keep decoded pictures in own memory"),
    (0x80A2, "2857", "2827", "convert them for the screen"),
    (0x13882, "2323", "24e0", "tell Android that they are YV12"),
    (0x14182, "cb69012b37d1", "d4f8fc2100bf", "own memory: as large as the decoder needs, not as the screen's buffer"),
    (0x141C2, "f1f784e9", "aff30080", "don't clear the screen's buffer with that size"),
    (0x141CC, "f1f77ee9", "aff30080", "the same for its brightness"),
    (0xCD3A, "1dd1", "00bf", "converter: use the hardware's address, it can't map these buffers itself"),
    (0xCDFC, "0fd1", "00bf", "the same, second format"),
    (0xCE3E, "0fd1", "00bf", "the same, third format"),
    (0xCF36, "012f", "bf42", "the same for the target"),
    (0xCF5A, "2bd1", "00bf", "the same for the target"),
)
# The video encoder rounds a width that is no multiple of 16, then writes a damaged file. Refuse it instead.
ENCODER_CODE = (
    (0x703A, "0f37", "00bf", "don't round the width"),
    (0x7044, "27f00f06", "3e0720d1", "leave with an error if it isn't a multiple of 16"),
    (0x704C, "6e437008", "6f437808", "size of a picture from the width as it is"),
)
# Between two apps there can be nothing to show, only Android's empty base picture. The composer ignored that one and kept
# the picture before it. Android waited for that picture's memory after five more, and the screen froze for good.
COMPOSER_CODE = (
    (0x13F74, "06d8", "06d2", "show it: from one layer on, not from two"),
    (0x1446A, "40f20381", "c0f00381", "prepare it: the same"),
    (0x145D0, "b9f1000f3fd0bcf1000f3dd0", "4ff0010c11b1b9f1000f3cd0", "without app layers the base picture is needed, too"),
)
# In the start-up files. The modem's own files are in /data/modem, see rom/system/etc/iball/modem.sh; the kernel
# looks in /custom first, Android reads /odm.
LINKS = {
    "custom/etc/firmware": "/data/modem/firmware", "protect_f": "/data/modem/protect_f",
    "protect_s": "/data/modem/protect_s", "odm/etc/permissions": "/data/modem/permissions",
}
LIST = "etc/port-files.txt"  # what is installed, see list_files()
OLDER = "lineage-14.1"  # files in here go before those with the same name, see vendor/README.md
# Radio start-up: the kernel reads the firmware from /etc/firmware.
RADIO_FILES = (
    "bin/wmt_loader", "bin/6620_launcher", "etc/firmware/ROMv1_patch_1_0_hdr.bin",
    "etc/firmware/ROMv1_patch_1_1_hdr.bin", "etc/firmware/WIFI_RAM_CODE_SOC", "etc/firmware/WMT_SOC.cfg",
    "etc/mtk_omx_core.cfg",  # which library has which video codec
    "bin/ccci_fsd", "bin/ccci_mdinit",  # 3G: the modem's files and its start
    *(f"etc/firmware/mt6627/mt6627_fm_v{version}_{part}.bin" for version in range(1, 6) for part in ("patch", "coeff")),
)
VENDOR_DIRS = ("lib/hw/",)  # libMali opens /system/lib/egl by its full path

REMOVE = """
addon.d recovery-from-boot.p bin/install-recovery.sh etc/init/lineage-updates.rc
vendor/app vendor/firmware vendor/framework vendor/lib/egl vendor/lib/libstagefrighthw.so
vendor/bin/adsprpcd vendor/bin/hci_qcomm_init vendor/bin/init.qcom.bt.sh vendor/bin/irsc_util
vendor/bin/loc_launcher vendor/bin/mm-qcamera-daemon vendor/bin/mpdecision vendor/bin/netmgrd
vendor/bin/qmuxd vendor/bin/qseecomd vendor/bin/radish vendor/bin/rfs_access vendor/bin/rmt_storage
vendor/bin/sensors.qcom vendor/bin/thermal-engine vendor/bin/time_daemon vendor/bin/wcnss_service
vendor/lib/libbt-vendor.so vendor/etc/init/rild.rc
vendor/bin/hw/android.hardware.power@1.0-service-qti
vendor/etc/init/android.hardware.power@1.0-service-qti.rc
vendor/etc/media_codecs.xml vendor/etc/media_codecs_performance.xml
app/NfcNci priv-app/Tag priv-app/qcrilmsgtunnel priv-app/ConfigPanel priv-app/Updater priv-app/LineageSetupWizard app/Email
vendor/etc/permissions/android.hardware.sensor.gyroscope.xml vendor/etc/permissions/android.hardware.sensor.light.xml
vendor/etc/permissions/android.hardware.sensor.proximity.xml vendor/etc/permissions/android.hardware.sensor.stepcounter.xml
vendor/etc/permissions/android.hardware.sensor.stepdetector.xml vendor/etc/permissions/android.hardware.compass.xml
vendor/etc/permissions/android.hardware.camera.flash-autofocus.xml
vendor/etc/permissions/android.hardware.nfc.xml vendor/etc/permissions/android.hardware.nfc.hce.xml
vendor/etc/permissions/com.android.nfc_extras.xml vendor/etc/permissions/android.hardware.telephony.gsm.xml
vendor/etc/permissions/android.hardware.audio.low_latency.xml vendor/etc/permissions/handheld_core_hardware.xml
etc/permissions/org.lineageos.livedisplay.xml vendor/etc/permissions/qcnvitems.xml vendor/etc/permissions/qcrilhook.xml vendor/etc/permissions/com.dsi.ant.antradio_library.xml
""".split()
REMOVE_GLOBS = ("vendor/lib/hw/*.msm8974.so", "vendor/lib/hw/nfc_nci.*", "lib/hw/camera.msm8974.so")
BUSYBOX_NAMES = """[ ash awk base64 basename blockdev cat chmod chown cmp cp cut date dd df dirname dmesg du echo env expr
false find free grep gunzip gzip head hexdump id kill ln ls md5sum mkdir mknod mkswap mount mv od pidof printf ps pwd
readlink reboot rm rmdir sed seq sh sha256sum sleep sort stat sync tail tar tee test touch tr true umount uname uniq
uptime usleep vi wc which xargs zcat""".split()
MANIFEST_DROP = ("nfc", "power")

# Settings that belong to the other phone.
PROP_DROP = re.compile(
    r"^(qcom\.|ro\.qualcomm|ro\.qc\.|ro\.qti|ro\.bluetooth|audio\.|audio_hal|af\.|persist\.(audio|hwc|radio|data|timed)"
    r"|ro\.vendor\.ext|mm\.|media\.aac|rild\.|ro\.ril|ro\.data|ro\.use_data|telephony\.|ro\.build\.expect"
    r"|ro\.expect|ro\.telephony|ro\.product\.(model|brand|name|device|manufacturer|board)=|ro\.board\.platform"
    r"|ro\.build\.product|ro\.lineage\.device|ro\.sf\.lcd|ro\.opengles|dalvik\.vm\.heap|dalvik\.vm\.isa\.arm\.variant)")


# The switches LineageOS offers under the clock. Its edit screen builds each one, and LiveDisplay's crashes without its service.
TILES = ("wifi,cell,battery,dnd,flashlight,rotation,bt,airplane,nfc,location,hotspot,inversion,saver,work,cast,night,adb_network,"
         "ambient_display,caffeine,heads_up,livedisplay,reading_mode,sync,usb_tether,volume_panel,profiles")

# What the other phone has and this tablet doesn't: Settings would offer switches for it that do nothing.
# LiveDisplay is gone for the same reason (REMOVE); Android's Night Light does its work with the graphics chip.
# The numbers are Android's kinds of values: 16 a number, 18 yes or no.
# Cast: without this the small build stops at the start, because slim.xml takes away what Cast sends through.
SLIM_ONLY = {"config_enableWifiDisplay"}
SETTINGS = {
    "framework-res.apk": {18: {"config_supportDoubleTapWake": 0, "config_automatic_brightness_available": 0, "config_intrusiveNotificationLed": 0,
                               "config_setColorTransformAccelerated": 1, "config_enableWifiDisplay": 0}},
    "org.lineageos.platform-res.apk": {
        16: {"config_deviceHardwareKeys": 64, "config_deviceLightCapabilities": 0},  # 64: volume keys only
        18: {"config_proximityCheckOnWake": 0, "config_proximityCheckOnWakeEnabledByDefault": 0}},
}


def tiles(slim: bool) -> str:
    """The switches that work here. Cast finds nothing in the small build, see SLIM_ONLY."""
    gone = {"livedisplay", "cast"} if slim else {"livedisplay"}
    return ",".join(name for name in TILES.split(",") if name not in gone)


def undefined(path: Path) -> list[str]:
    """DT_NEEDED names of a 32-bit ELF file."""
    data = path.read_bytes()
    if data[:5] != b"\x7fELF\x01":
        return []
    offset, = struct.unpack_from("<I", data, 28)
    count, = struct.unpack_from("<H", data, 44)
    segments = [struct.unpack_from("<8I", data, offset + 32 * i) for i in range(count)]
    names: list[int] = []
    strings = 0
    for kind, start, _, _, size, *_ in segments:
        if kind != 2:
            continue
        for i in range(size // 8):
            tag, value = struct.unpack_from("<iI", data, start + 8 * i)
            if tag == 0:
                break
            if tag == 1:
                names.append(value)
            elif tag == 5:
                strings = next(value - s[2] + s[1] for s in segments if s[0] == 1 and s[2] <= value < s[2] + s[4])
    return [data[strings + n:data.index(b"\0", strings + n)].decode() for n in names]


def own_labels() -> dict[str, str]:
    """The labels in rom/sepolicy/file_contexts for files in /system."""
    pairs = re.findall(r"^/system/(\S+)\s+u:object_r:(\w+):s0$", (HERE / "sepolicy/file_contexts").read_text(), re.M)
    return {name.replace("\\", ""): label for name, label in pairs}


def install(source: Path, target: Path, label: str, mode: int = 0o644) -> None:
    missing = [folder for folder in target.parents if not folder.exists()]
    for folder in reversed(missing):
        folder.mkdir()
        finish(folder, label, 0o755)
    shutil.copyfile(source, target)
    finish(target, label, mode)


def finish(target: Path, label: str, mode: int) -> None:
    os.chown(target, 0, 0)
    os.chmod(target, mode)
    os.setxattr(target, "security.selinux", f"u:object_r:{label}:s0\0".encode())


def rewrite(path: Path, text: str) -> None:
    """Replace the content and keep owner, mode and label."""
    with path.open("w") as file:
        file.write(text)


def chip_file(chip: Path, name: str) -> Path:
    special = chip / OLDER / name
    return special if special.exists() else chip / name


def add_chip_files(system: Path, chip: Path) -> None:
    here = {p.name for d in ("lib", "vendor/lib") for p in (system / d).glob("*.so")}
    todo, done = list(CHIP_ROOTS), set()
    while todo:
        name = todo.pop()
        if name in done:
            continue
        done.add(name)
        for need in undefined(chip_file(chip, name)):
            if need not in here and need not in MISSING:
                if not chip_file(chip, f"lib/{need}").exists():
                    raise SystemExit(f"{name} needs {need}, which is in neither tree")
                todo.append(f"lib/{need}")
    for name in sorted(done):
        vendor = name.startswith(VENDOR_DIRS)
        label = "same_process_hal_file" if vendor else "system_file"
        install(chip_file(chip, name), system / ("vendor/" + name if vendor else name), label,
                0o755 if name.startswith("xbin/") else 0o644)
    for name in RADIO_FILES:
        install(chip / name, system / name, "system_file", 0o755 if name.startswith("bin/") else 0o644)
    print(len(done), "chip files:", *sorted(Path(n).name for n in done))


def patch_text(path: Path, old: bytes, new: bytes, times: int) -> None:
    """Replace a whole string inside a compiled file by one that is not longer."""
    data = path.read_bytes()
    if data.count(b"\0" + old + b"\0") != times or len(new) > len(old):
        raise SystemExit(f"{path.name}: {old.decode()} not found {times} times")
    with path.open("r+b") as file:
        file.write(data.replace(b"\0" + old + b"\0", b"\0" + new.ljust(len(old), b"\0") + b"\0"))


def patch_cameras(path: Path) -> None:
    """Name this tablet's camera chips in MediaTek's list, in the order of the kernel's list.

    The file belongs to a phone with other chips. GC0329, GC2035 and SP2529 do their own picture
    processing and have no other data in here. The OV5648 does, and gets that of another chip.
    """
    count, size = 4, 56  # an entry: ID, name (32 bytes), five words that lead to its data
    data = path.read_bytes()
    start = data.index(struct.pack("<I32s", 0xC4, b"hi257yuv"))
    hi257, sp2518, _, ov8825 = (data[start + i * size:start + (i + 1) * size] for i in range(count))
    chips = ((0x5648, b"ov5648mipi", ov8825), (0xC0, b"gc0329yuv", hi257),
             (0x2035, b"gc2035mipiyuv", sp2518), (0x25, b"sp2529mipiyuv", sp2518))
    entries = b"".join(struct.pack("<I32s", chip, name) + old[36:] for chip, name, old in chips)
    data = data[:start] + entries + data[start + count * size:]
    # How far the pictures are turned: 90 and 270 count from an upright device, LineageOS from the wide tablet.
    turned, view = struct.pack("<3I", 90, 270, 90), struct.pack("<4I", 40, 41, 42, 43)
    if data.count(turned + view) != 1:
        raise SystemExit("cameras: the orientation isn't where it was")
    with path.open("r+b") as file:
        file.write(data.replace(turned + view, bytes(len(turned)) + view))


def patch_decoder(path: Path) -> None:
    """The video decoder: send some calls to rom/libcodecs and hand pictures to the screen in a format apps can use."""
    for name in MISSING:
        patch_text(path, name.encode(), CODECS.encode(), 1)
    for call in DECODER_CALLS:
        patch_text(path, call, b"x" + call[1:], 1)
    patch_code(path, DECODER_CODE)


def patch_encoder(path: Path) -> None:
    """The video encoder: clean memory from rom/libcodecs, loaded in place of a library it doesn't call."""
    patch_text(path, b"libhardware.so", CODECS.encode(), 1)
    patch_text(path, b"_Znwj", b"xZnwj", 1)  # operator new
    patch_code(path, ENCODER_CODE)


def patch_code(path: Path, places: tuple[tuple[int, str, str, str], ...]) -> None:
    """Change instructions, only where the expected ones are."""
    data = bytearray(path.read_bytes())
    for at, old, new, why in places:
        before, after = bytes.fromhex(old), bytes.fromhex(new)
        if data[at:at + len(before)] != before or len(after) != len(before):
            raise SystemExit(f"{path.name}: other code at {at:#x} ({why})")
        data[at:at + len(after)] = after
    path.write_bytes(data)


def patch_libraries(system: Path) -> None:
    patch_cameras(system / "lib/libcameracustom.so")
    patch_decoder(system / "lib/libMtkOmxVdec.so")
    patch_encoder(system / "lib/libMtkOmxVenc.so")
    patch_code(system / "vendor/lib/hw/hwcomposer.mt6582.so", COMPOSER_CODE)
    # The zygote refuses to fork with an unknown file open, and the GPU files open /proc/ged.
    patch_text(system / "lib/libandroid_runtime.so", b"/dev/dri/renderD129", b"/proc/ged", 1)
    # The base phone's name is what others see over Bluetooth. The new one must not be longer.
    patch_text(system / "lib/hw/bluetooth.default.so", b"OnePlus One", b"iBall Slide", 1)
    # Android turns Wi-Fi on by naming a firmware; this chip has a device file that takes "1".
    wifi = system / "vendor/lib/libwifi-hal.so"
    patch_text(wifi, b"/sys/module/wlan/parameters/fwpath", b"/dev/wmtWifi", 2)
    patch_text(wifi, b"sta", b"1", 1)


def make_slim(system: Path) -> None:
    """The small build: the full one without what rom/slim/remove.txt lists, with the files and settings next to it."""
    for line in (HERE / "slim/remove.txt").read_text().splitlines():
        name = line.partition("#")[0].strip()
        if not name:
            continue
        path = system / name
        if not path.exists():
            raise SystemExit(f"rom/slim/remove.txt: {name} is not in the full build")
        shutil.rmtree(path) if path.is_dir() else path.unlink()
    add_files(system, HERE / "slim/system")
    with zipfile.ZipFile(system / "app/WallpaperPicker/WallpaperPicker.apk") as app:
        wallpaper = system / "media/wallpaper.jpg"
        wallpaper.write_bytes(app.read("res/drawable-nodpi-v4/urban_nightroad.jpg"))
        finish(wallpaper, "system_file", 0o644)
    change_app(system / "priv-app/Trebuchet/Trebuchet.apk", home_screen.tidy)
    change_app(system / "priv-app/Settings/Settings.apk",
               lambda path: apk.repack(path, {"res/xml/system_dashboard_fragment.xml": lambda page: apk.drop_entry(page, "backup_settings")}))
    props = system / "build.prop"
    rewrite(props, props.read_text() + "\n" + (HERE / "slim/build.prop").read_text())


def add_files(system: Path, folder: Path) -> None:
    for source in sorted(folder.rglob("*")):
        name = source.relative_to(folder)
        if source.is_file() and str(name) != "build.prop" and not source.name.startswith("."):
            install(source, system / name, "system_file", 0o755 if source.suffix == ".sh" else 0o644)


def renew_web(system: Path, folder: Path) -> None:
    """LineageOS's newest browser engine for Android 8, its present list of trusted certificate authorities, and
    today's emoji. Those of 2018 fail on many of today's sites."""
    install(folder / "emoji.ttf", system / "fonts/NotoColorEmoji.ttf", "system_file")
    install(folder / "webview.apk", system / "app/webview/webview.apk", "system_file")
    store = system / "etc/security/cacerts"
    for old in store.iterdir():
        old.unlink()
    for new in sorted((folder / "certificates").iterdir()):
        install(new, store / new.name, "system_file")
    if not 100 < len(list(store.iterdir())) < 250:
        raise SystemExit("certificates: too few or too many")


def configure(table: bytearray, kinds: dict[int, dict[str, int]], slim: bool) -> None:
    for kind, values in kinds.items():
        apk.set_values(table, kind, {name: value for name, value in values.items() if slim or name not in SLIM_ONLY})


def change_app(path: Path, change: Callable[[Path], bytes]) -> None:
    data = change(path)
    with path.open("r+b") as file:
        file.write(data)
        file.truncate()


def label_files(system: Path) -> None:
    for name, label in own_labels().items():
        if (system / name).exists():
            finish(system / name, label, (system / name).stat().st_mode & 0o7777)
    for path in system.rglob("*"):
        if "security.selinux" not in os.listxattr(path, follow_symlinks=False):
            raise SystemExit(f"{path.relative_to(system)} has no label")


def list_files(system: Path) -> str:
    """One line per file, for install/update.py: rights, owner, group, label, sum or link target, name."""
    lines: list[str] = []
    for path in sorted(system.rglob("*")):
        name = path.relative_to(system)
        if path.is_dir() and not path.is_symlink() or str(name) == LIST:
            continue
        stat = path.lstat()
        label = os.getxattr(path, "security.selinux", follow_symlinks=False).decode().rstrip("\0")
        what = "->" + os.readlink(path) if path.is_symlink() else hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()
        lines.append(f"{stat.st_mode & 0o7777:o} {stat.st_uid} {stat.st_gid} {label} {what} {name}\n")
    return "".join(lines)


def build_props(system: Path) -> None:
    path = system / "build.prop"
    kept = [line for line in path.read_text().splitlines() if not PROP_DROP.match(line)]
    rewrite(path, "\n".join(kept) + "\n\n" + (HERE / "system/build.prop").read_text())


def manifest(system: Path) -> None:
    path = system / "vendor/manifest.xml"
    text = path.read_text()
    for name in [f"android.hardware.{n}" for n in MANIFEST_DROP] + ["vendor.lineage.power"]:
        text, hits = re.subn(r"\s*<hal [^>]*>\s*<name>" + re.escape(name) + r"</name>.*?</hal>", "", text, flags=re.S)
        if hits != 1:
            raise SystemExit(f"manifest: {name} found {hits} times")
    rewrite(path, text)


def assemble(args: argparse.Namespace) -> None:
    image, system = args.out / "system.img", args.out / "mnt"
    system.mkdir(parents=True, exist_ok=True)
    subprocess.run(["umount", system], stderr=subprocess.DEVNULL)
    image.unlink(missing_ok=True)
    with image.open("wb") as file:
        file.truncate(SYSTEM_SIZE)
    # Only features that both the 3.10 kernel and Android 8.1's tools know.
    subprocess.run(["mke2fs", "-q", "-F", "-t", "ext4", "-b", "4096", "-m", "0", "-N", "8192", "-L", "system", "-M", "/system",
                    "-O", "none,has_journal,ext_attr,dir_index,filetype,extent,sparse_super,large_file", image], check=True)
    subprocess.run(["mount", "-o", "loop", image, system], check=True)
    try:
        subprocess.run(["cp", "-a", f"{args.base}/.", system], check=True)
        for name in REMOVE:
            path = system / name
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            elif path.exists() or path.is_symlink():
                path.unlink()
            else:
                raise SystemExit(f"not in the base: {name}")
        for pattern in REMOVE_GLOBS:
            for path in system.glob(pattern):
                path.unlink()
        install(args.ion, system / "lib/libion.so", "system_file")
        install(args.suspend, system / "lib/libsuspend.so", "system_file")
        install(args.sensors, system / "vendor/lib/hw/sensors.mt6582.so", "vendor_file")
        install(args.curl, system / "lib/libcurl.so", "system_file")
        install(args.camadapter, system / "lib/libcamadapter.so", "system_file")
        install(args.codecs, system / "lib" / CODECS, "system_file")
        install(args.ril, system / "vendor/lib/libmodem-ril.so", "vendor_file")
        add_chip_files(system, args.chip)
        patch_libraries(system)
        build_props(system)
        manifest(system)
        # With this capability the loader ignores its settings for the chip files.
        os.removexattr(system / "bin/surfaceflinger", "security.capability")
        add_files(system, HERE / "system")
        renew_web(system, args.web)
        change_app(system / "priv-app/Snap/Snap.apk", camera_app.fit)
        change_app(system / "app/Jelly/Jelly.apk", browser_app.correct)
        change_app(system / "priv-app/SystemUI/SystemUI.apk",
                   lambda path: apk.repack(path, {"resources.arsc": lambda table: apk.shorten_text(table, TILES, tiles(args.slim))}))
        for name, kinds in SETTINGS.items():
            change_app(system / "framework" / name, lambda path, kinds=kinds: apk.repack(path, {"resources.arsc": lambda table: configure(table, kinds, args.slim)}))
        if args.slim:
            make_slim(system)
        label_files(system)
        (args.out / "files.txt").write_text(list_files(system))
        install(args.out / "files.txt", system / LIST, "system_file")
        usage = os.statvfs(system)
        print("system uses", (usage.f_blocks - usage.f_bfree) * usage.f_bsize >> 20, "of", usage.f_blocks * usage.f_bsize >> 20, "MB")
    finally:
        subprocess.run(["umount", system], check=True)
    subprocess.run(["e2fsck", "-fn", image], check=True, stdout=subprocess.DEVNULL)


def copy(source: Path, target: Path, mode: int) -> None:
    shutil.copyfile(source, target)
    target.chmod(mode)


def ramdisk(args: argparse.Namespace) -> None:
    out = args.out / "ramdisk"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(args.base_ramdisk, out, symlinks=True)
    for path in [*out.glob("*bacon*"), *out.glob("*qcom*")]:
        path.unlink()
    for source in (HERE / "ramdisk").iterdir():
        if source.name.startswith("."):
            continue
        if source.name == "default.prop":
            keep = [line for line in (out / "default.prop").read_text().splitlines()
                    if not line.startswith(("persist.sys.usb.config", "ro.bootimage", "ro.com.google"))]
            mine = "persist.sys.usb.config=adb\npersist.sys.root_access=2\n" if args.adb_key else "persist.sys.usb.config=none\n"
            (out / "default.prop").write_text("\n".join(keep) + "\n" + source.read_text() + mine)
        else:
            copy(source, out / ("sbin" if source.suffix == ".sh" else "") / source.name,
                 0o644 if source.name.startswith(("ueventd", "fstab")) else 0o750)
    extend_policy(out)
    for name, goal in LINKS.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / name).symlink_to(goal)
    copy(args.busybox, out / "sbin/busybox", 0o750)
    copy(args.restart, out / "sbin/restart", 0o750)
    (out / "init").rename(out / "init.android")
    (out / "sbin/first.sh").rename(out / "init")
    if args.adb_key:
        copy(args.adb_key, out / "adb_keys", 0o644)


def extend_policy(out: Path) -> None:
    """SELinux: the base's policy and lists, plus what rom/sepolicy/ adds."""
    policy = Policy.read((out / "sepolicy").read_bytes())
    policy.add((HERE / "sepolicy/iball.te").read_text(), "iball.te")
    (out / "sepolicy").write_bytes(policy.write())
    for name in ("file_contexts", "property_contexts"):
        with (out / f"nonplat_{name}").open("a") as file:
            file.write("\n" + (HERE / "sepolicy" / name).read_text())


def rescue(args: argparse.Namespace) -> None:
    out, base = args.out / "rescue", args.recovery
    shutil.rmtree(out, ignore_errors=True)
    for name in ("sbin", "etc", "system/bin", "tmp", "proc", "sys", "dev", "mnt", "data", "cache"):
        (out / name).mkdir(parents=True)
    copy(base / "init", out / "init", 0o750)
    copy(base / "sbin/adbd", out / "sbin/adbd", 0o750)
    copy(base / "sbin/mke2fs_static", out / "sbin/mke2fs", 0o750)
    copy(base / "etc/mke2fs.conf", out / "etc/mke2fs.conf", 0o644)
    copy(base / "ueventd.rc", out / "ueventd.rc", 0o644)
    for path in [base / "sepolicy", *base.glob("*_contexts")]:
        copy(path, out / path.name, 0o644)
    copy(HERE / "rescue/init.rc", out / "init.rc", 0o750)
    copy(HERE / "rescue/rescue.sh", out / "sbin/rescue.sh", 0o750)
    copy(args.restart, out / "sbin/restart", 0o750)
    copy(args.busybox, out / "sbin/busybox", 0o750)
    for name in BUSYBOX_NAMES:
        (out / "sbin" / name).symlink_to("busybox")
    (out / "system/bin/sh").symlink_to("/sbin/busybox")
    (out / "sbin/ueventd").symlink_to("../init")
    if args.adb_key:
        copy(args.adb_key, out / "adb_keys", 0o644)
    (out / "default.prop").write_text(
        "ro.debuggable=1\nro.secure=0\nro.build.type=userdebug\nservice.adb.root=1\npersist.sys.root_access=3\n"
        f"ro.adb.secure={1 if args.adb_key else 0}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--base", "--base-ramdisk", "--chip", "--ion", "--suspend", "--sensors", "--curl", "--camadapter", "--codecs", "--ril",
                 "--recovery", "--restart", "--busybox", "--web", "--out"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--adb-key", type=Path, help="your computer's public key, so it may connect")
    parser.add_argument("--slim", action="store_true", help="the small system, see rom/slim/")
    args = parser.parse_args()
    ramdisk(args)
    rescue(args)
    assemble(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
