# How it is made

There is no LineageOS for this tablet. Android is built for one device at a time, because the screen, touch, graphics, radio and cameras all need their own drivers, and we found none that iBall published.

Most of Android is the same on every device, though. So this port takes a **finished, official LineageOS for another phone**, takes out what belongs to that phone, and puts in what this tablet needs. **Android itself is not compiled.** Only the kernel, seven small libraries and a tiny restart program are.

All of this happens on your computer. The tablet receives finished images, and nothing is patched on it.

- [Where LineageOS comes from](#where-lineageos-comes-from)
- [Everything the build downloads](#everything-the-build-downloads)
- [How it is patched](#how-it-is-patched)
- [What is patched, and why](#what-is-patched-and-why)

## Where LineageOS comes from

| | |
|---|---|
| **Version** | LineageOS 15.1, which is Android 8.1.0 (`OPM7.181005.003`) with the security fixes of 5 October 2018 |
| **Made for** | The OnePlus One, code name `bacon` |
| **Built by** | LineageOS, on 15 October 2018: an official nightly build |
| **File** | `lineage-15.1-20181015-nightly-bacon-signed.zip`, 366 MB |
| **Downloaded from** | [archive.org](https://archive.org/details/lineage-15.1-20181015-nightly-bacon-signed), because LineageOS no longer hosts builds this old. An unchanged copy is in [our archive](https://github.com/prateek11rai/android_device_iball_7271hd70/releases/tag/official-firmware-kk-v07), which is faster |
| **SHA-256** | `636cd3a9f227b676695b77ebdc9cf048c5ef6da8b848dd2d802aa759ab486123` |

**Is the copy genuine?** LineageOS signs its builds. The signature in this file was checked once against [LineageOS's own public key](https://github.com/LineageOS/update_verifier), with [`ota_sig.py`](../rom/inputs/ota_sig.py), and it is good. The build then accepts only a file with exactly this SHA-256.

**Why this phone?** Three things have to fit, and they do: it runs the same Android version as the drivers we have, it is a 32-bit ARM device like the tablet, and it keeps its drivers in folders inside the system instead of a separate partition, which the tablet doesn't have.

**Why Android 8.1?** The kernel and MediaTek's driver files come from [DeVviL's port of 8.1](https://github.com/DeVviL/android_device_highscreen_giraffe) to a phone with nearly the same chip, the Highscreen Zera F.

## Everything the build downloads

[`rom/inputs/prepare.sh`](../rom/inputs/prepare.sh) does this once. Every item is fixed to one version, so everyone builds from the same parts.

| What | Version | From | Checked by |
|---|---|---|---|
| LineageOS for the OnePlus One | 15.1, 15 October 2018 | Our archive, or archive.org | SHA-256 |
| [Our kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70), Linux 3.10.108 | The commit in [`kernel/COMMIT`](../kernel/COMMIT) | GitHub | Commit |
| Browser engine (WebView) | 138, July 2025: the last one for Android 8 | LineageOS's code review server | SHA-256 |
| Trusted certificate authorities | LineageOS's list, commit `41c76cdb` | GitHub | Commit |
| Emoji | Noto 2.051 | Google's GitHub | SHA-256 |
| Google's reference phone library, Android's C headers | LineageOS's copies, three fixed commits | GitHub | Commit |
| Compiler | GCC 4.9.3 from Ubuntu 16.04 | Docker Hub, Ubuntu | Docker and Ubuntu |
| busybox | 1.36, 32-bit ARM | Docker Hub | SHA-256 |

Not downloaded, because it is in this repository: MediaTek's closed files in [`vendor/`](../vendor), whose [readme](../vendor/README.md) says where each one comes from, and LineageOS's [FM radio app](../rom/README.md#the-fm-radio-app).

## How it is patched

```
LineageOS's zip → unpack → take out → put in → edit → system.img
```

[`rom/assemble.py`](../rom/assemble.py) does it in one go, in about 20 seconds. This is what happens to the files of the system, in the full build:

| | Files | What |
|---|---|---|
| **Untouched** | 2,163 | LineageOS exactly as it was published: 90 % of its 2,404 files |
| **Taken out** | 87 | The phone's drivers and services, and apps that make no sense here |
| **Put in** | 101 | 89 closed files for this chip, 6 libraries of ours, 5 settings and scripts, 1 app |
| **Replaced** | 10 | Browser engine, emoji, a library of ours, 7 settings files |
| **Edited** | 10 | Single values or instructions inside a finished file |
| **Certificates** | 112 | The list of 2018 made way for the present one |

**Editing a finished file** means changing a name, a number or a few machine instructions in it, without its source. Every such place in the build script states what has to be there before. If it finds anything else, the build stops instead of guessing.

The same inputs give the same files every time. The list with a checksum for each is `files.txt` in every release, and `/system/etc/port-files.txt` on the tablet.

## What is patched, and why

### Edited in LineageOS

| File | Change | Why |
|---|---|---|
| `libandroid_runtime.so` | One path: `/dev/dri/renderD129` became `/proc/ged` | Android refuses to start apps while it has a file open that it doesn't know. The graphics driver opens this one |
| `libwifi-hal.so` | Two paths and a word | Android switches Wi-Fi on by naming a firmware for a Qualcomm chip. MediaTek's wants a `1` written to `/dev/wmtWifi` |
| `bluetooth.default.so` | "OnePlus One" became "iBall Slide" | Other devices see this name |
| `Snap.apk`, the camera | Sizes of buttons and picture, and the direction it assumes before the first reading | The shutter button lay under the navigation bar, the picture had stripes at the sides, and the app crashed when a photo was taken before the tablet had been held up. [More](../rom/camera_app.py) |
| `Jelly.apk`, the browser | Two decisions | Logins couldn't return to the app they came from, and every address you opened was sent to the search engine. [More](../rom/browser_app.py) |
| `SystemUI.apk`, the bars and quick settings | LiveDisplay is out of the list of switches, in the small build Cast too | The pencil under the quick settings builds every switch in this list. LiveDisplay's crashed, because its service is taken out |
| `framework-res.apk`, `org.lineageos.platform-res.apk` | Eight switches | Settings offered things the tablet doesn't have: Home and Menu keys, notification light, light sensor, double-tap to wake. Night Light now uses the graphics chip |
| `build.prop` | The phone's lines out, [ours](../rom/system/build.prop) in | Name of the device, screen density, memory limits for 1 GB |
| `manifest.xml` | NFC and power service out | Android waits for services in this list, and these belonged to the phone |

`surfaceflinger`, which draws the screen, also lost a special right, because with it Android ignores the settings that MediaTek's graphics files need.

### Edited in MediaTek's files

| File | Change | Why |
|---|---|---|
| `libcameracustom.so` | The list of camera chips and their direction | It named the chips of another phone |
| `libMtkOmxVdec.so`, video decoder | 11 places in the code, and calls that now go to our `libcodecs` | It was made for MediaTek's own Android. Without this, video plays in software, at less than half the speed |
| `hwcomposer.mt6582.so`, which puts the picture on the screen | 3 places | It ignored a picture without any app in it, which Android draws for a moment when the system bar ends. It then never gave the memory of the last picture back, and after five more the whole tablet stood still |
| `libMtkOmxVenc.so`, video encoder | 3 places | It wrote damaged videos when the width was no multiple of 16. Now it refuses, and Android picks another size |

### Libraries written for this port

They stand between MediaTek's files, made for older versions of Android, and Android 8.1.

| Library | Why it is needed |
|---|---|
| [`libion`](../rom/libion) | Graphics memory. MediaTek's files call it in the way of Android 5 |
| [`libsuspend`](../rom/libsuspend) | Sleep. This old kernel has to be told to wake up as well, which Android 8.1 no longer does |
| [`libsensors`](../rom/libsensors) | Motion sensor and compass. MediaTek's own is so old that Android's main process stops when it loads it |
| [`libcamadapter`](../rom/libcamadapter) | Cameras. Functions of Android 7 that 8.1 no longer has |
| [`libcodecs`](../rom/libcodecs) | Video in hardware. What the decoder expects from MediaTek's own Android |
| [`libril`](../rom/libril) | 3G. Google's reference library, with what this modem does differently |
| [`libcurl`](../rom/libcurl) | A stand-in. The GPS files want to fetch data from MediaTek; every request fails, so nothing is sent |

### Put in from MediaTek

89 files for graphics, sound, cameras, video, Wi-Fi, Bluetooth, GPS, FM radio and the 3G modem. Their source isn't public. The build takes only what is needed, by following which file asks for which.

### Taken out

| What | Why |
|---|---|
| Qualcomm's drivers and services: graphics, sound, cameras, radio, sensors, GPS, power | For another chip |
| NFC, and claims to have a gyroscope, light sensor, step counter and more | Not in this tablet. Apps would offer what can't work |
| LineageOS's Updater | It would offer the OnePlus One's system |
| LineageOS's setup assistant | Not needed; the few settings it makes are in [`defaults.sh`](../rom/system/etc/iball/defaults.sh) |
| Email | Its screen for tablets crashes in this build of LineageOS |
| LiveDisplay | Needs the other phone's display. Android's Night Light does its work |

### Renewed, because 2018 is long ago

| What | Why |
|---|---|
| Browser engine: 138 instead of 69 | Many of today's sites don't work in the old one |
| Certificate authorities | Sites with newer certificates were refused |
| Emoji | Newer ones were missing |

The rest of Android keeps its security fixes of October 2018.

### Start-up files

LineageOS's, without the phone's own, plus [`rom/ramdisk/`](../rom/ramdisk):

| Change | Why |
|---|---|
| Where the system, data and memory card are; who may use which device; which services start | Different on every device |
| Rules for SELinux: [`rom/sepolicy/`](../rom/sepolicy) | So that it can stay on, blocking, with MediaTek's services |
| 512 MB of swap in compressed memory | The tablet has 1 GB |
| [`first.sh`](../rom/ramdisk/first.sh), before Android | If Android hasn't started after 10 minutes, the tablet goes to the rescue system by itself. Nobody has to hold buttons |

The rescue system in the recovery slot is built from parts of LineageOS's recovery, our kernel and [`rom/rescue/`](../rom/rescue).

### The kernel

This part is compiled, because its source exists. It starts from the kernel of the Highscreen Zera F. Our changes are in [its own repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70):

| Change | Why |
|---|---|
| Drivers for the screen, the chip in front of it, touch and cameras | The phone has others |
| Values for motion sensor, compass, keys, USB, storage layout | Wired differently here |
| 64-bit binder, ambient capabilities, shared storage | This LineageOS needs them, and the phone's kernel didn't have them |
| Battery: charged to 4.20 V, not 4.35 V | The phone has another battery. This one was charged too high |
| Storage keeps its power while asleep | The tablet restarted instead of sleeping |
| Overwriting shared files | Apps could create files but not change them |

[Drivers](https://github.com/prateek11rai/android_kernel_iball_7271hd70/blob/android-8.1/Documentation/iball-7271hd70/drivers.md) and [faults](https://github.com/prateek11rai/android_kernel_iball_7271hd70/blob/android-8.1/Documentation/iball-7271hd70/faults.md) there have the details. Every kernel build compares the screen, touch, camera and battery drivers step by step with iBall's original kernel.

### The small build

The full build, and then:

| Change | Where |
|---|---|
| 45 apps, services and features out | [`remove.txt`](../rom/slim/remove.txt), with the reasons |
| Its own settings: dark, quiet, airplane mode with Wi-Fi, no location | [`slim.sh`](../rom/slim/system/etc/iball/slim.sh), [`build.prop`](../rom/slim/build.prop) |
| Two apps edited: the home screen shows what is there, and Settings has no entry for backups | [`home_screen.py`](../rom/home_screen.py), `make_slim` in [`assemble.py`](../rom/assemble.py) |

To change any of this for your own version, see [make it yours](customizing.md). To build it, see [building](building.md).
