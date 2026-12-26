![A 7 inch tablet showing a comic page, and the iBall logo. iBall Slide 3G 7271-HD70: LineageOS 15.1, Android 8.1, for a 2014 tablet.](docs/img/banner.svg)

<p align="center">
  <a href="docs/status.md"><img alt="Status: installed and running on one tablet" src="https://img.shields.io/badge/status-running%20on%20one%20tablet-34a853"></a>
  <img alt="Android 8.1" src="https://img.shields.io/badge/Android-8.1-34a853?logo=android&logoColor=white">
  <img alt="LineageOS 15.1" src="https://img.shields.io/badge/LineageOS-15.1-167c80?logo=lineageos&logoColor=white">
  <img alt="Linux 3.10" src="https://img.shields.io/badge/Linux-3.10-333333?logo=linux&logoColor=white">
  <img alt="MediaTek MT8312" src="https://img.shields.io/badge/MediaTek-MT8312-ec9430?logo=mediatek&logoColor=white">
  <a href="#licence"><img alt="Licence: Apache 2.0, kernel GPL 2.0" src="https://img.shields.io/badge/licence-Apache%202.0%20%2B%20GPL%202.0-4a5f5a"></a>
</p>

# LineageOS 15.1 for the iBall Slide 3G 7271-HD70

A complete Android 8.1 for a 7 inch tablet from 2014 whose last official Android is 4.4. Most current apps no longer run on that. With this they do, and the tablet's own hardware keeps working: screen, touch, cameras, Wi-Fi, sound, 3G modem.

Everything goes over the USB cable. No buttons to hold, a full backup first, and a tested way back to the original Android.

**[Download](#download)** · **[What works](#what-works)** · **[Install](docs/installing.md)** · **[Build](docs/building.md)** · **[The kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70)** · **[Help](CONTRIBUTING.md)**

## Download

There is no release of the port yet; the releases page only has [iBall's original firmware](firmware/README.md). The first one comes when the open points below are done; until then, [build it](docs/building.md) on a Mac. Releases will hold the finished images, so nobody has to build anything.

> [!WARNING]
> Installing erases the tablet, and it has been done on one tablet so far. Make the full backup first: it is your way back, and the 3G modem needs its settings from it.

## What works

| | |
|---|---|
| **Works** | Screen, touch, rotation, graphics, both cameras with flash and video, video playback and recording in hardware, Wi-Fi, speaker, microphone, vibration, power key, battery and charging, 3G modem with SIM, signal and network search |
| **Runs, not fully checked** | Compass, FM radio, Bluetooth, GPS, headphones, sleep, file transfer over USB |
| **Built, not tried** | Calls, SMS, SD card, USB sticks |
| **Doesn't work yet** | Mobile data |

[docs/status.md](docs/status.md) lists every part, how it was checked and what is known about it. The home screen is there about a minute after a restart.

## Two builds

| | For | State |
|---|---|---|
| **Full** | Everyone: LineageOS with its apps and every part of the tablet | This is what the repository builds today |
| **Slim** | A light system for reading, on a tablet with 1 GB of memory | Planned, after the full one |

## Install

You need the images, a computer with `adb`, and the tablet with its original Android 4.2. [docs/installing.md](docs/installing.md) has every step with what to do when something goes wrong.

1. **Back up** the whole tablet: `python3 install/backup.py ~/iball-backup`
2. **Put the rescue system** in the recovery slot: `python3 install/recovery.py …`
3. **Install**: `python3 install/install.py … --backup ~/iball-backup --replace-android`

To return to Android 4.2: [the way back](docs/installing.md#back-to-android-42). For a tablet without a backup there is [iBall's official firmware](firmware/README.md), as a last resort.

## Build it yourself

On a Mac with [Homebrew](https://brew.sh), after two downloads:

```sh
sh rom/inputs/prepare.sh LINEAGE.zip FIRMWARE.zip   # once
sh rom/build.sh --kernel
```

[docs/building.md](docs/building.md) explains what is fetched, from where, and how it is checked.

## How it is made

There is no LineageOS for this tablet. An Android system is built for one device: its screen, touch chip, graphics and Wi-Fi all need their own drivers, and no drivers from iBall could be found.

Most of Android is the same everywhere, though. So this project takes a **finished official LineageOS for another phone**, the OnePlus One, and replaces the parts that depend on the hardware. All of that happens on your computer, before anything is installed. The tablet receives finished images, and nothing is patched while it starts.

| Image | What it is | Where it comes from |
|---|---|---|
| `boot.img` | The Linux kernel with the drivers, and the files Android starts from | The kernel is compiled here, from a kernel for a phone with nearly the same chip [plus our changes](https://github.com/prateek11rai/android_kernel_iball_7271hd70). The start-up files are LineageOS's with [our settings](rom/ramdisk) |
| `system.img` | Android itself | LineageOS for the OnePlus One, without that phone's drivers, with the closed graphics, sound, radio and camera files for this chip and [a few small libraries](rom) written here |
| `rescue.img` | A small system in the recovery slot, for installing and repairing over USB | The same kernel, with parts of LineageOS's recovery |

This repository holds the recipe, the small libraries and the closed chip files. The build downloads the kernel and LineageOS.

## What is where

| Folder | What it is for |
|---|---|
| [`rom/`](rom) | Turns the OnePlus One's LineageOS into this tablet's, and makes the images |
| [`kernel/`](kernel) | Builds [our kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70), which has its own repository, and compares our drivers with the stock ones |
| [`vendor/`](vendor) | MediaTek's closed files for this chip |
| [`install/`](install) | Runs on your computer with the tablet on USB: backup, install, update, 3G, restore |
| [`firmware/`](firmware) | About iBall's official firmware |
| [`debug/`](debug) | **Test bed:** one command checks all hardware in a minute. Also the tiny test system from the time before Android started |
| [`docs/`](docs) | [Installing](docs/installing.md), [building](docs/building.md), [what works](docs/status.md), [the hardware](docs/hardware.md), [working on the port](docs/development.md), [what other projects could use](docs/upstream.md) |

## Know before you install

- **It is old software.** The last Android security fixes in it are from October 2018. Don't use it for banking or anything else that matters.
- **SELinux only reports, it doesn't block.** One of Android's protection layers is missing.
- **USB gives full control.** Anyone who can plug the tablet into a computer can start the rescue system. Built with your key it accepts only your computer; without one, any computer.
- **It is not an official LineageOS**, and can't become one: [docs/upstream.md](docs/upstream.md) says why.

## Questions

**Does it run on other tablets?** No. Even other iBall Slide models have another screen and touch chip, and a wrong image may leave them unable to start. Much of the kernel and the chip files can help other devices with an MT6582 family chip.

**Why Android 8.1 and not newer?** The kernel and the closed chip files come from a port of 8.1 to a phone with nearly the same chip. Nobody has tried them with a newer one here.

**Why does 3G need my backup?** The modem works only with the IMEI and radio calibration of its own tablet. They are in no image and no download.

**Why does the build use one exact commit of the kernel?** So that everyone who builds the same version of this repository gets the same kernel. The commit is in [`kernel/COMMIT`](kernel/COMMIT).

## Contributing

The most useful thing is a report from a second tablet, and next to it a test of calls, SMS or Bluetooth. [CONTRIBUTING.md](CONTRIBUTING.md) says how to send one, and how to send changes. Coding agents start at [AGENTS.md](AGENTS.md).

## Licence

- Everything except `vendor/`: [Apache License 2.0](LICENSE).
- [The kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70): GPL 2.0. Its touch filter `gsl_point_id.c` is Silead's code as other makers published it in their GPL kernels, without a licence header, and its touch firmware is Silead's.
- `vendor/` belongs to MediaTek and its suppliers and is under no open licence. LineageOS keeps its own terms.

## Built on the work of others

- [LineageOS](https://lineageos.org): the system itself, and Google's Android underneath it.
- [DeVviL](https://github.com/DeVviL): the LineageOS port for the [Highscreen Zera F](https://github.com/DeVviL/android_device_highscreen_giraffe), where our kernel and the chip files come from.
- The kernel also carries work of Christoph Lameter, Andy Lutomirski, Jorge Lucangeli Obes, bq, assusdan and Silead. [The kernel's front page](https://github.com/prateek11rai/android_kernel_iball_7271hd70) says who did what.

What others could use from here is listed in [docs/upstream.md](docs/upstream.md).

This is a hobby project. It is not made or supported by iBall, MediaTek or LineageOS, and their names belong to them.
