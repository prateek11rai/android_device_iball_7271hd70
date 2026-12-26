# Building the images

The result is three files in `local/port81/build/`: `boot.img`, `system.img` and `rescue.img`. Everything the build downloads or makes stays in `local/`, which git ignores.

## What you need

A Mac with Apple silicon, about 20 GB of free space, and these tools:

```sh
brew install colima docker llvm brotli android-platform-tools
```

`colima` runs a small Linux machine named `rom`. The kernel is compiled there with GCC 4.9, and the system image is put together there. Other computers were not tried. On Linux the scripts would need small changes, mostly to leave `colima ssh` out.

## 1. Download two files

| File | Where | SHA-256 |
|---|---|---|
| LineageOS 15.1 for the OnePlus One, 15 October 2018 (366 MB) | [archive.org](https://archive.org/details/lineage-15.1-20181015-nightly-bacon-signed) | `636cd3a9f227b676695b77ebdc9cf048c5ef6da8b848dd2d802aa759ab486123` |
| The tablet's official Android 4.4 firmware, `iBall_Slide_3G_7271_HD70_KK_V07_MT6582_V2.11_20140904.zip` (733 MB) | [MediaFire](https://www.mediafire.com/file/tpur4jiahp7h5ji/iBall_Slide_3G_7271_HD70_KK_V07_MT6582_V2.11_20140904.zip/file), an unofficial copy | `0293624dc332f190954d73bfb134a832a8b42fa3f6270b9873983a61695cb326` |

LineageOS no longer hosts builds this old. The copy was checked with [LineageOS's own public key](https://github.com/LineageOS/update_verifier), and `rom/inputs/ota_sig.py` repeats that check.

The firmware is only read, never installed. Two things come out of its `boot.img`: the touch chip's firmware and the stock kernel that our drivers are compared with.

## 2. Prepare, once

```sh
sh rom/inputs/prepare.sh LINEAGE.zip FIRMWARE.zip
```

It checks both files, starts the Linux machine, unpacks LineageOS, and fetches the rest at fixed versions:

| What | From |
|---|---|
| Kernel for the Highscreen Zera F, then our patches on top | [`android_kernel_mediatek_giraffe`](https://github.com/DeVviL/android_kernel_mediatek_giraffe) at `0098cf45` |
| Closed graphics, sound and radio files for this chip | [`android_vendor_highscreen_giraffe`](https://github.com/DeVviL/android_vendor_highscreen_giraffe) at `df35c145` |
| Compiler | Ubuntu 16.04 with `gcc-arm-none-eabi`, see [`kernel/build/Dockerfile`](../kernel/build/Dockerfile) |
| busybox for the rescue system | Docker's official image `busybox:1.36-musl` for 32-bit ARM |

Start it again if it stops half way; finished steps are skipped. After the downloads it took two and a half minutes here, with the Linux machine already installed.

Then copy your computer's public adb key: `cp ~/.android/adbkey.pub local/`. It decides two things:

| | With the key | Without it |
|---|---|---|
| Rescue system | Accepts only your computer | Accepts every computer |
| Android | USB debugging is on from the first start | USB debugging is off until you turn it on by hand |

## 3. Build

```sh
sh rom/build.sh --kernel   # the first time, and after a kernel change
sh rom/build.sh            # after any other change
```

The first command takes a few minutes, the second about 20 seconds. With `--kernel` it also runs our screen and touch drivers and the stock ones in a small ARM interpreter and compares every pin change, register write and delay. Every line has to say `PASS`.

The same inputs give the same system files, start-up files and libraries every time. The kernel differs from build to build, because Linux writes the build time into it.

Then go on with [installing.md](installing.md).

## The storage app

The first installation also needs a small app for Android 4.2, because that system gives no root access. It is signed with the public test keys from Android's source, which iBall used for the tablet; [hardware.md](hardware.md#writing-without-root) explains it. Download `platform.pk8` and `platform.x509.pem` from [`target/product/security`](https://android.googlesource.com/platform/build/+/refs/tags/android-4.2.2_r1/target/product/security/), put them in one folder, then:

```sh
sh install/storage_app/build.sh KEY_FOLDER storage.apk
```
