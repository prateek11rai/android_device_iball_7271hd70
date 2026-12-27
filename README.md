![iBall Slide 3G 7271-HD70: LineageOS 15.1, Android 8.1. A technical drawing of the tablet with its chips named.](docs/img/banner.svg)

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

**[What works](#what-works)** · **[Install](#install-it)** · **[Build](#build-it-yourself)** · **[Change it](#build-on-top-of-it)** · **[The kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70)** · **[Help](CONTRIBUTING.md)**

## What works

| | |
|---|---|
| **Works** | Screen, touch, rotation, graphics, both cameras with flash and video, video playback and recording in hardware, Wi-Fi, speaker, microphone, vibration, power key, sleep, 3G modem with SIM, signal and network search |
| **Runs, not fully checked** | Charging and battery level, compass, FM radio, Bluetooth, GPS, headphones, file transfer over USB |
| **Built, not tried** | Calls, SMS, mobile data, SD card, USB sticks |

[docs/status.md](docs/status.md) lists every part, how it was checked and what is known about it. The home screen is there about a minute after a restart.

## Two builds

Every release has both, made from the same commit. They use the same kernel and are installed the same way.

| | Home screen | Apps | Browser |
|---|---|---|---|
| **Full** | ![Full build: home screen](docs/img/screens/full-home.png) | ![Full build: apps](docs/img/screens/full-apps.png) | ![Full build: browser](docs/img/screens/full-browser.png) |
| **Small** | ![Small build: home screen](docs/img/screens/slim-home.png) | ![Small build: apps](docs/img/screens/slim-apps.png) | ![Small build: browser](docs/img/screens/slim-browser.png) |

| | For | Command | State |
|---|---|---|---|
| **Full** | Everyone: LineageOS with its apps and every part of the tablet | `sh rom/build.sh` | Ready to use |
| **Small** | Reading, videos, music and the web, on a tablet with 1 GB of memory. Browser, files, music, gallery, camera, clock, calculator and SMS, and you add the apps you want. Dark, vibrates instead of ringing, no FM radio, location, compass, Cast, hotspot or backup; the screen stays on for 5 minutes. It starts in airplane mode to save battery, with Wi-Fi and Bluetooth on: switch that off for 3G | `sh rom/build.sh --slim` | Ready to use. [`rom/slim/`](rom/slim) lists what it leaves out and changes |

## Install it

> [!WARNING]
> Installing erases the tablet, and it has been done on one tablet so far. Make the full backup first: it is your way back, and the 3G modem needs its settings from it.

**You need**

- the tablet with its original Android 4.2.2, charged, and a USB cable;
- a computer with `adb` and Python 3.10 or newer. On a Mac: `brew install android-platform-tools python`;
- 10 GB of free space for the backup;
- the images, from the [releases page](https://github.com/prateek11rai/android_device_iball_7271hd70/releases) or [your own build](#build-it-yourself). **The releases so far are pre-releases**: tested on one tablet, by one person. Take the newest one: up to v0.1.3 they charge the battery too high. The entry called "archive" is [iBall's original firmware](firmware/README.md), not this port.

**Then**

| Step | From a release | From your own build |
|---|---|---|
| Get this repository | `git clone --branch VERSION https://github.com/prateek11rai/android_device_iball_7271hd70` | You have it |
| Get the images | Download the `full` or `slim` zip, `storage.apk` and `SHA256SUMS`; check with `shasum -a 256 -c SHA256SUMS --ignore-missing`; unpack the zip into `images/` | They are in `local/images/full/` |
| 1. Back up the whole tablet | `adb install storage.apk`<br>`python3 install/backup.py ~/iball-backup` | The same |
| 2. Rescue system | `python3 install/recovery.py images/rescue.img --backup ~/iball-backup`<br>`adb reboot recovery` | The same with `local/images/full` |
| 3. Install | `python3 install/install.py images --backup ~/iball-backup --replace-android` | The same with `local/images/full` |
| Update later | `python3 install/install.py images`; apps and files stay | `python3 install/update.py local/images/full`, much faster |

[docs/installing.md](docs/installing.md) explains each step and what to do when something goes wrong. To return to Android 4.2: [the way back](docs/installing.md#back-to-android-42). For a tablet without a backup there is [iBall's official firmware](firmware/README.md), as a last resort.

## Build it yourself

This needs a **Mac with Apple silicon** and about 20 GB of free space. Android itself is not compiled, so it takes minutes, not hours.

```sh
xcode-select --install                                                    # git and a compiler, if you don't have them
brew install colima docker llvm brotli python android-platform-tools      # everything else
git clone https://github.com/prateek11rai/android_device_iball_7271hd70
cd android_device_iball_7271hd70
sh rom/inputs/prepare.sh                                                  # once: downloads about 1 GB and checks it
sh rom/build.sh --kernel                                                  # a few minutes
```

The images are then in `local/images/full/`. [docs/building.md](docs/building.md) explains what is fetched, from where, and how it is checked.

## Build on top of it

| You want to | Change | Then run |
|---|---|---|
| Add, remove or replace an app or a system file | `rom/system/` for new files, the list `REMOVE` in [`rom/assemble.py`](rom/assemble.py) for what goes | `sh rom/build.sh` |
| Change a setting of the system | [`rom/system/build.prop`](rom/system/build.prop), `rom/ramdisk/` for the start-up | `sh rom/build.sh` |
| Make the small build smaller, or yours | [`rom/slim/`](rom/slim) | `sh rom/build.sh --slim` |
| Work on a driver | [The kernel's repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70), cloned in `local/kernel` | `sh rom/build.sh --kernel` |
| Try it on the tablet | | `python3 install/update.py local/images/full` sends only what changed, in seconds to a minute |
| Check that all hardware still works | | `python3 debug/check.py`, about two minutes |
| Pack images for other people | | `sh rom/release.sh VERSION` |

[docs/development.md](docs/development.md) has the whole loop and the traps that already cost time. **For another tablet with this chip**, start with [`vendor/`](vendor), [the kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70) and `python3 debug/check.py --group chip`; the screen, touch and pins in [docs/hardware.md](docs/hardware.md) are this tablet's own.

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
| [`debug/`](debug) | **Test bed:** one command checks all hardware in about two minutes. Also the tiny test system from the time before Android started |
| [`docs/`](docs) | [Installing](docs/installing.md), [building](docs/building.md), [making it yours](docs/customizing.md), [what works](docs/status.md), [the hardware](docs/hardware.md), [working on the port](docs/development.md), [what other projects could use](docs/upstream.md) |

## Know before you install

- **It is old software.** The last Android security fixes in it are from October 2018. Don't use it for banking or anything else that matters.
- **USB gives full control.** Anyone who can plug the tablet into a computer can start the rescue system. Built with your key it accepts only your computer; without one, any computer.
- **It is not an official LineageOS**, and can't become one: [docs/upstream.md](docs/upstream.md) says why.

## Questions

**Does it run on other tablets?** No. Even other iBall Slide models have another screen and touch chip, and a wrong image may leave them unable to start. Much of the kernel and the chip files can help other devices with an MT6582 family chip.

**Why Android 8.1 and not newer?** The kernel and the closed chip files come from a port of 8.1 to a phone with nearly the same chip. Nobody has tried them with a newer one here.

**Where are the browser's tabs?** Behind Android's square button, at the bottom right: each tab is a card of its own there, next to your open apps. Tap one to switch, ✕ closes it. A new one is in the browser's menu, the three dots.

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
