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

Android 8.1 for a 7 inch tablet from 2014 that iBall left at Android 4.4. It is an official LineageOS build for another phone, the OnePlus One, with that phone's drivers taken out and this tablet's put in. Android itself is not compiled. **[How it is made](docs/how-it-is-made.md)** says which build, where it comes from, and what is patched for which reason.

Everything is done over USB: a full backup first, then the installation, and a tested way back.

## What works

| | Part | Known so far |
|---|---|---|
| ✅ | Screen, touch, rotation, graphics | 60 pictures a second |
| ✅ | Wi-Fi, speaker, microphone, vibration, sleep | |
| ✅ | Both cameras with flash, photos and video | |
| ✅ | Video playback and recording by the chip | H.264, MPEG-4, H.263; up to 1280x720 without a dropped picture |
| ✅ | 3G modem: SIM, signal, network search | |
| 🟡 | Battery level and charging | No full charge seen yet |
| 🟡 | Bluetooth, GPS, FM radio, compass, headphones, files over USB | They start and answer; nobody has paired, listened or gone outside yet |
| ⚪ | Calls, SMS, mobile data, memory card, USB sticks | Built, never tried |

✅ works · 🟡 runs, partly checked · ⚪ built, never tried

All of this is from one tablet. [Every part, and how it was checked](docs/status.md).

## Two builds

Both are in every release, with the same kernel.

| | Home screen | Apps | Browser |
|---|---|---|---|
| **Full** | ![Full build: home screen](docs/img/screens/full-home.png) | ![Full build: apps](docs/img/screens/full-apps.png) | ![Full build: browser](docs/img/screens/full-browser.png) |
| **Small** | ![Small build: home screen](docs/img/screens/slim-home.png) | ![Small build: apps](docs/img/screens/slim-apps.png) | ![Small build: browser](docs/img/screens/slim-browser.png) |

- **Full:** LineageOS with its apps and every part of the tablet.
- **Small:** for reading, videos, music and the web. [45 things less](rom/slim/remove.txt), dark, and it vibrates instead of ringing. It has no phone app, FM radio, location or hotspot, and starts in airplane mode with Wi-Fi on; switch that off for 3G.

## What you need

| | To install | To build |
|---|---|---|
| Computer | A Mac was tried; Linux should work | A Mac with Apple silicon |
| Free space | 10 GB, for the backup | 20 GB |
| `adb` | Yes | To try it on the tablet |
| Python | 3.10 or newer. No packages | The same |
| Other tools | None | `colima`, `docker`, `llvm`, `brotli` |
| Tablet | With its original Android 4.2.2, charged | Not needed |

On a Mac: `brew install android-platform-tools python`. The Python that macOS brings is 3.9, too old; `python3 --version` shows yours. With [uv](https://docs.astral.sh/uv/) you choose the version for one command and install nothing else: put `uv run --python 3.12` in front, as in `uv run --python 3.12 sh rom/build.sh`.

## Install it

> [!WARNING]
> - **Installing erases the tablet.** The backup in step 1 is your way back, and the 3G modem needs its settings from it.
> - **Only for the 7271-HD70.** Other iBall Slide tablets have another screen and touch chip, and may not start again.
> - **The releases so far are pre-releases.** Take the newest one: up to v0.1.3 they charge the battery too high.

From the [releases page](https://github.com/prateek11rai/android_device_iball_7271hd70/releases), get the `full` or `slim` zip, `storage.apk` and `SHA256SUMS`. The entry called "archive" is [iBall's original firmware](firmware/README.md), not this port.

```sh
# this repository, in the release's version; put the downloads into its folder
git clone --branch VERSION https://github.com/prateek11rai/android_device_iball_7271hd70
cd android_device_iball_7271hd70

# check and unpack them (full or slim)
shasum -a 256 -c SHA256SUMS --ignore-missing
unzip iball-7271hd70-full-VERSION.zip -d images

# 1. back up the whole tablet
adb install storage.apk
python3 install/backup.py ~/iball-backup

# 2. the rescue system
python3 install/recovery.py images/rescue.img --backup ~/iball-backup
adb reboot recovery

# 3. LineageOS
python3 install/install.py images --backup ~/iball-backup --replace-android
```

Later versions: `python3 install/install.py images`. Apps and files stay. [Installing](docs/installing.md) explains each step, what to do when one fails, and [the way back to Android 4.2](docs/installing.md#back-to-android-42).

## Build it yourself

```sh
# git and a compiler, if you don't have them, and the other tools
xcode-select --install
brew install colima docker llvm brotli python android-platform-tools

git clone https://github.com/prateek11rai/android_device_iball_7271hd70
cd android_device_iball_7271hd70

# once: download and check all parts
sh rom/inputs/prepare.sh

# a few minutes; later without --kernel, 20 seconds
sh rom/build.sh --kernel
```

The images are then in `local/images/full/`. The small build: `sh rom/build.sh --slim`. More in [building](docs/building.md).

## Change it

| You want to | Look at |
|---|---|
| Change a setting, add or remove an app | [Make it yours](docs/customizing.md) |
| Work on a driver | [The kernel's repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70) |
| Try a change on the tablet and test all hardware in two minutes | [Working on the port](docs/development.md) |
| Know the pins, addresses and storage layout | [The hardware](docs/hardware.md) |
| Port another tablet with this chip | [`vendor/`](vendor), the kernel, and `python3 tests/run.py tablet --group chip` |
| Tell us how it runs on your tablet, or send a change | [Contributing](CONTRIBUTING.md) |
| Let a coding agent work on it | [AGENTS.md](AGENTS.md) |

| Folder | What is in it |
|---|---|
| [`rom/`](rom) | Makes the images: what is taken out, put in and edited |
| [`kernel/`](kernel) | Which kernel is used, and how it is compiled |
| [`vendor/`](vendor) | MediaTek's closed files |
| [`install/`](install) | Backup, install, update, restore |
| [`tests/`](tests) | All tests, with one command: `python3 tests/run.py` |
| [`debug/`](debug) | Tools for looking into a problem |
| [`firmware/`](firmware) | About iBall's own firmware |

## Know before you install

- **It is old software.** Apart from the browser engine, Android's last security fixes are from October 2018. Don't use it for banking.
- **Switch it off when you won't use it for a while,** overnight for example. Asleep it uses too much: a full battery lasts about 30 hours. Starting takes about 45 seconds. [Why](docs/status.md).
- **USB gives full control.** Anyone with a cable can start the rescue system. If you build it with your own key, it accepts only your computer.
- **Your IMEI stays yours.** The modem needs the IMEI and calibration from your own backup. They are in no image and no download.
- **It is not an official LineageOS** and [can't become one](docs/upstream.md).

## Whose work this is

- [LineageOS](https://lineageos.org) made the system, on top of Google's Android.
- [DeVviL](https://github.com/DeVviL) ported LineageOS to the [Highscreen Zera F](https://github.com/DeVviL/android_device_highscreen_giraffe), where the kernel and the chip files come from.
- The kernel is the work of thousands of people; [its front page](https://github.com/prateek11rai/android_kernel_iball_7271hd70#whose-work-this-is) names them.

**Licence:** [Apache 2.0](LICENSE), except `vendor/`, which belongs to MediaTek and its suppliers and is under no open licence. The kernel is GPL 2.0, and LineageOS keeps its own terms. This is a hobby project, not made or supported by iBall, MediaTek or LineageOS.
