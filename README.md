![A 7 inch tablet showing a comic page, and the iBall logo. iBall Slide 3G 7271-HD70: Android 8.1 for a 2014 tablet, so it can be a reader.](docs/img/banner.svg)

<p align="center">
  <a href="docs/status.md"><img alt="Status: installed and running on one tablet" src="https://img.shields.io/badge/status-running%20on%20one%20tablet-34a853"></a>
  <img alt="Android 8.1" src="https://img.shields.io/badge/Android-8.1-34a853?logo=android&logoColor=white">
  <img alt="LineageOS 15.1" src="https://img.shields.io/badge/LineageOS-15.1-167c80?logo=lineageos&logoColor=white">
  <img alt="Linux 3.10" src="https://img.shields.io/badge/Linux-3.10-333333?logo=linux&logoColor=white">
  <img alt="MediaTek MT8312" src="https://img.shields.io/badge/MediaTek-MT8312-ec9430?logo=mediatek&logoColor=white">
  <a href="#licence"><img alt="Licence: Apache 2.0, kernel GPL 2.0" src="https://img.shields.io/badge/licence-Apache%202.0%20%2B%20GPL%202.0-4a5f5a"></a>
</p>

# LineageOS 15.1 for the iBall Slide 3G 7271-HD70

The iBall Slide 3G 7271-HD70 is a 7 inch tablet from 2014. Its last official Android is 4.4, which most current apps refuse to run on. This repository has everything needed to build LineageOS 15.1 (Android 8.1) for it, install it, and go back to the original.

The first use is a reader for manga and books. The aim is wider: every part of the tablet working, for anyone who still owns one.

> [!WARNING]
> Installing this erases the tablet. It has been done on one tablet so far. 3G doesn't work yet. Make the full backup first; it is also your way back.

## What works

| | |
|---|---|
| **Works** | Screen, touch, rotation, graphics, both cameras with flash and video, Wi-Fi, speaker, microphone, vibration, power key, battery and charging |
| **Runs, not fully checked** | Bluetooth, GPS, headphones, sleep, file transfer over USB |
| **Built, not tried** | SD card, USB sticks |
| **Doesn't work yet** | 3G, compass, FM radio, hardware video decoding |

The volume keys work in software, but the buttons of the test tablet are worn out. The home screen is there 65 seconds after a restart, and 6 GB are free. [docs/status.md](docs/status.md) lists every part and how it was checked.

## Why this repository exists

There is no LineageOS for this tablet. An Android system is built for one device: its screen, touch chip, graphics and Wi-Fi all need their own drivers, and no drivers from iBall could be found.

Most of Android is the same everywhere, though. So this project takes a **finished official LineageOS for another phone**, the OnePlus One, and replaces the parts that depend on the hardware. All of that happens on your computer, before anything is installed. The tablet receives finished images, and nothing is patched while it starts.

| Image | What it is | Where it comes from |
|---|---|---|
| `boot.img` | The Linux kernel with the drivers, and the files Android starts from | The kernel is compiled here, from a kernel for a phone with nearly the same chip [plus our changes](https://github.com/prateek11rai/android_kernel_iball_7271hd70). The start-up files are LineageOS's with [our settings](rom/ramdisk) |
| `system.img` | Android itself | LineageOS for the OnePlus One, without that phone's drivers, with the closed graphics, sound, radio and camera files for this chip and [five small libraries](rom) written here |
| `rescue.img` | A small system in the recovery slot, for installing and repairing over USB | The same kernel, with parts of LineageOS's recovery |

This repository holds the recipe, the small libraries and the closed chip files. The build downloads the kernel and LineageOS.

## What is where

| Folder | What it is for |
|---|---|
| [`kernel/`](kernel) | Builds [our kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70), which has its own repository, and compares our drivers with the stock ones |
| [`vendor/`](vendor) | MediaTek's closed files for this chip |
| [`rom/`](rom) | Turns the OnePlus One's LineageOS into this tablet's, and makes the images |
| [`install/`](install) | Runs on your computer with the tablet on USB: backup, install, update, restore |
| [`debug/`](debug) | Hardware tests, and the tiny test system from the time before Android started. You don't need it to build or install |
| [`docs/`](docs) | [Building](docs/building.md), [installing](docs/installing.md), [what works](docs/status.md), [the hardware](docs/hardware.md), [working on the port](docs/development.md), [where it can go](docs/upstream.md) |

## Build and install

You need a Mac with [Homebrew](https://brew.sh) and the tablet with its original Android 4.2.

1. **Build** the images: [docs/building.md](docs/building.md). After two downloads it is two commands:

   ```sh
   sh rom/inputs/prepare.sh LINEAGE.zip FIRMWARE.zip   # once
   sh rom/build.sh --kernel
   ```

2. **Back up** the whole tablet and **install**: [docs/installing.md](docs/installing.md). It works over USB, without holding buttons.
3. **Go back** to Android 4.2 any time with the backup: [the way back](docs/installing.md#back-to-android-42).

## Know before you install

- **It is old software.** The last Android security fixes in it are from October 2018. Don't use it for banking or anything else that matters.
- **SELinux only reports, it doesn't block.** One of Android's protection layers is missing.
- **USB gives full control.** Anyone who can plug the tablet into a computer can start the rescue system. Built with your key it accepts only your computer; without one, any computer.
- **It is not an official LineageOS**, and can't become one: [docs/upstream.md](docs/upstream.md) says why.

## Questions

**Is there a ready-made download?** Not yet. It comes with the first full release.

**Why does the build use one exact commit of the kernel?** So that everyone who builds the same version of this repository gets the same kernel. The commit is in [`kernel/COMMIT`](kernel/COMMIT).

**Why Android 8.1 and not newer?** The kernel and the closed chip files come from a port of 8.1 to a phone with nearly the same chip. Nobody has tried them with a newer one here.

**Does it run on other tablets?** No. Even other iBall Slide models have another screen and touch chip, and a wrong image may leave them unable to start. Much of the kernel and the chip files can help other tablets and phones with an MT6582 family chip.

## Contributing

The most useful thing is a report from a second tablet. [CONTRIBUTING.md](CONTRIBUTING.md) says how to send one, and how to send changes. Coding agents start at [AGENTS.md](AGENTS.md).

## Licence

- Everything except `vendor/`: [Apache License 2.0](LICENSE).
- [The kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70): GPL 2.0. Its touch filter `gsl_point_id.c` is Silead's code as other makers published it in their GPL kernels, without a licence header, and its touch firmware is Silead's.
- `vendor/` belongs to MediaTek and its suppliers and is under no open licence. LineageOS keeps its own terms.

## Thanks

- [LineageOS](https://lineageos.org), for the system.
- [DeVviL](https://github.com/DeVviL), whose LineageOS port for the [Highscreen Zera F](https://github.com/DeVviL/android_device_highscreen_giraffe) is the base for the kernel and the chip files.

This is a hobby project. It is not made or supported by iBall, MediaTek or LineageOS, and their names belong to them.
