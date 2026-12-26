![A 7 inch tablet showing a comic page, and the iBall logo. iBall Slide 3G 7271-HD70: Android 8.1 for a 2014 tablet, so it can be a reader.](docs/img/banner.svg)

<p align="center">
  <img alt="Status: early, Android 8.1 starts" src="https://img.shields.io/badge/status-early%2C%20Android%208.1%20starts-e4a02e">
  <img alt="Android 8.1" src="https://img.shields.io/badge/Android-8.1-34a853?logo=android&logoColor=white">
  <img alt="LineageOS 15.1" src="https://img.shields.io/badge/LineageOS-15.1-167c80?logo=lineageos&logoColor=white">
  <img alt="Linux 3.10" src="https://img.shields.io/badge/Linux-3.10-333333?logo=linux&logoColor=white">
  <img alt="MediaTek MT8312" src="https://img.shields.io/badge/MediaTek-MT8312-ec9430?logo=mediatek&logoColor=white">
  <img alt="C" src="https://img.shields.io/badge/drivers-C-a8b9cc?logo=c&logoColor=white">
  <img alt="Python 3" src="https://img.shields.io/badge/tools-Python%203-3776ab?logo=python&logoColor=white">
  <a href="LICENSE"><img alt="Licence: Apache 2.0" src="https://img.shields.io/badge/licence-Apache%202.0-4a5f5a"></a>
</p>

# iBall Slide 3G 7271-HD70

The iBall Slide 3G 7271-HD70 is a 7 inch tablet from 2014 that stopped at Android 4.4. This project ports LineageOS 15.1 (Android 8.1) to it, so it can run current apps again. The aim is full support for every part of the tablet; its first use is a reader for manga and books.

> [!WARNING]
> LineageOS 15.1 is installed on one tablet and replaces Android 4.2 there. Cameras and 3G don't work, and there is no ready-made download: you build the images yourself. Copy the whole storage first.

## Status

| | |
|---|---|
| **Works on the tablet** | Android 8.1 with its home screen, graphics, screen and backlight, touch, automatic rotation, speaker, microphone, vibration, Wi-Fi, the power key, battery and charging |
| **Runs, not fully checked** | Volume keys (right in software, but the buttons of the test tablet are worn out), Bluetooth, GPS, headphone detection, sleep, file transfer over USB |
| **Built, not tried** | SD card, USB sticks |
| **Open** | Cameras, 3G, compass, FM radio, hardware video decoding |

The home screen is there 65 seconds after a restart, and 6 GB are free for apps and files. [docs/status.md](docs/status.md) lists every part and how it was checked.

The screen and touch drivers are new. [`compare_drivers.py`](tools/compare_drivers.py) runs the stock driver and the new one in a small ARM interpreter and compares every pin change, register write and delay: 9 checks, about 5,400 steps. The one difference left is on purpose: a control link that the stock driver names but never uses.

## The tablet

| | |
|---|---|
| Chip | MediaTek MT8312 (MT6582 family), two Cortex-A7 cores at 1.3 GHz, Mali-400 MP |
| Memory | 1 GB, with 8 GB of storage |
| Screen | 7 inch, 1024 x 600 |
| Touch | Silead GSLx680 |
| Stock software | Android 4.2.2, with an official update to 4.4.2 |
| Bootloader | Starts unsigned images, but refuses to flash `recovery` |

Pins, addresses and timings are in [docs/hardware.md](docs/hardware.md).

## How it fits together

The port starts from the LineageOS 15.1 trees for the [Highscreen Zera F](https://github.com/DeVviL/android_device_highscreen_giraffe), a phone with nearly the same chip. This repository holds what is different on the tablet.

Android itself is not compiled here. [`rom/assemble.py`](rom/assemble.py) takes a finished official LineageOS 15.1 for another 32-bit phone, removes that phone's drivers, and adds the graphics, sound and radio files for this chip plus the settings in `rom/`. That takes seconds instead of hours.

| Path | What it is |
|---|---|
| [`patches/kernel/`](patches/kernel) | The changes to the kernel, to apply on top of [`android_kernel_mediatek_giraffe`](https://github.com/DeVviL/android_kernel_mediatek_giraffe) |
| [`rom/`](rom) | The assembler for the Android system, its start-up files and settings |
| [`testboot/`](testboot) | A tiny system for the first start: colour bars, a report and a shell over USB, then back to Android by itself |
| [`tools/`](tools) | Python scripts to read the stock kernel, build images, check drivers, back up the tablet, install LineageOS and put the original back |
| [`extras/`](extras) | Rougher working scripts from the bring-up |
| [`docs/`](docs) | [What works](docs/status.md), [how to work on it](docs/development.md), [the hardware](docs/hardware.md), [where it can go](docs/upstream.md) |

## Build the kernel

You need Linux with `gcc-arm-none-eabi` 4.9, `make` and `bc`, and the official Android 4.4 firmware for your tablet.

```sh
git clone -b lineage-15.1 https://github.com/DeVviL/android_kernel_mediatek_giraffe kernel
cd kernel
git checkout 0098cf45910887acf06610755c672937a84bde31
git am ../android_device_iball_7271hd70/patches/kernel/*.patch

# The touch chip's firmware belongs to Silead, so you take it from your own stock image.
python3 ../android_device_iball_7271hd70/tools/extract_touch_firmware.py boot.img \
    drivers/input/touchscreen/mediatek/gslx680/gslx680_fw.h

export ARCH=arm CROSS_COMPILE=arm-none-eabi-
make iball_7271hd70_defconfig
make -j"$(nproc)" zImage
```

Patch 9 is a debugging aid: it keeps the kernel log where the stock Android can show it after a failed start. Leave it out of a finished build.

## Try it on the tablet

This was done on the stock Android 4.2.2, with USB debugging on. It replaces the recovery slot and leaves Android itself alone.

```sh
# 1. Build and install the storage app. It needs Android 4.2, see docs/hardware.md.
python3 tools/storage_app/build.py --help

# 2. Copy the whole storage to your computer, before anything is written.
python3 tools/backup.py ~/iball-backup

# 3. Write a test image to the recovery slot and start it once.
python3 tools/recovery.py testboot.img --backup ~/iball-backup
adb reboot recovery
```

The test system draws colour bars, shows your touches and key presses on them, sends a report over USB serial and offers a shell there. Three minutes after the computer goes quiet it restarts into Android. If a kernel stops earlier, the watchdog restarts the tablet after about 30 seconds, and `adb shell cat /proc/last_kmsg` shows how far it got.

## Install LineageOS

This replaces Android 4.2 and erases the tablet. You need the storage app and the backup from above, and images made by [`extras/build.sh`](extras/build.sh).

```sh
# 1. Put the rescue system into the recovery slot and start it.
python3 tools/recovery.py rescue.img --backup ~/iball-backup
adb reboot recovery

# 2. Check everything, then install.
python3 tools/install.py BUILD_DIR --backup ~/iball-backup --check
python3 tools/install.py BUILD_DIR --backup ~/iball-backup --replace-android

# Later: a new system, apps and files stay.
python3 tools/install.py BUILD_DIR

# Back to the original Android 4.2, with empty apps and settings.
python3 tools/restore.py ~/iball-backup/mmcblk0.img
```

The rescue system runs from memory. The tablet starts it by itself when Android has not finished starting after 10 minutes, so it can be repaired over USB.

## Contributing

If you own this tablet, a report of what works is the most useful thing you can send. Changes to drivers should keep `compare_drivers.py` passing, or say why the stock behaviour is wrong. [AGENTS.md](AGENTS.md) is the starting point for people and coding agents alike: where things are, the checks and the rules.

Please don't send stock firmware, backups or files taken from them. A backup holds your tablet's IMEI and calibration data.

## Licence

This repository is under the [Apache License 2.0](LICENSE), apart from the kernel patches, which are under the [GPL 2.0](patches/kernel/COPYING) like the kernel. The touch filter in patch 4, `gsl_point_id.c`, is Silead's code as published in other makers' GPL kernel releases; the file itself has no licence header.

This is a hobby project. It is not made or supported by iBall, MediaTek or LineageOS, and their names belong to them.
