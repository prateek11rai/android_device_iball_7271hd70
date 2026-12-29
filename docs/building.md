# Building the images

The result is three files in `local/images/full/`: `boot.img`, `system.img` and `rescue.img`. Everything the build downloads or makes stays in `local/`, which git ignores.

## What you need

A Mac with Apple silicon, about 20 GB of free space, and these tools:

```sh
xcode-select --install
brew install colima docker llvm brotli python android-platform-tools
```

| Tool | For |
|---|---|
| Xcode's command line tools | `git`, and a small helper for the USB connection |
| `colima`, `docker` | A small Linux machine named `rom`. The kernel is compiled there with GCC 4.9, and the system image is put together there. Docker Desktop isn't needed |
| `llvm` | Compiles the small libraries in `rom/`, and reads drivers when they are compared |
| `brotli` | Unpacks LineageOS |
| `python` | Version 3.10 or newer. macOS brings 3.9, which is too old |
| `android-platform-tools` | `adb`, to talk to the tablet |

No Python packages are needed. To use another Python for one command, put [uv](https://docs.astral.sh/uv/) in front: `uv run --python 3.12 sh rom/build.sh`. Other computers were not tried. On Linux the scripts would need small changes, mostly to leave `colima ssh` out.

## 1. LineageOS

The next step downloads it by itself: our copy first, then archive.org, which can be very slow. A stopped download goes on where it was. To get it by hand:

| File | Where | SHA-256 |
|---|---|---|
| LineageOS 15.1 for the OnePlus One, 15 October 2018 (366 MB) | [Our archive](https://github.com/prateek11rai/android_device_iball_7271hd70/releases/tag/official-firmware-kk-v07) or [archive.org](https://archive.org/details/lineage-15.1-20181015-nightly-bacon-signed) | `636cd3a9f227b676695b77ebdc9cf048c5ef6da8b848dd2d802aa759ab486123` |

LineageOS no longer hosts builds this old. The file was checked with [LineageOS's own public key](https://github.com/LineageOS/update_verifier), and `rom/inputs/ota_sig.py` repeats that check.

[How it is made](how-it-is-made.md) says more about this build, and what happens to it.

## 2. Prepare, once

```sh
sh rom/inputs/prepare.sh                 # downloads LineageOS
sh rom/inputs/prepare.sh LINEAGE.zip     # or uses your file
```

It checks your tools and the file, starts the Linux machine, unpacks LineageOS, and fetches the rest at fixed versions:

| What | From |
|---|---|
| [Our kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70), at the commit in [`kernel/COMMIT`](../kernel/COMMIT) | GitHub |
| Compiler | Ubuntu 16.04 with `gcc-arm-none-eabi`, see [`kernel/build/Dockerfile`](../kernel/build/Dockerfile) |
| Google's reference phone library and Android's C headers, for `rom/libril` | [LineageOS on GitHub](https://github.com/LineageOS/android_hardware_ril), fixed commits in `rom/inputs/prepare.sh` |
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
sh rom/build.sh --slim     # the small system, in local/images/slim
```

The first command takes a few minutes, the others about 20 seconds. With `--kernel` it also runs our screen, touch, camera and battery drivers in a small ARM interpreter, and compares every pin change, register write and delay with what iBall's kernel does. Every line has to say `PASS`. That record and the tool are [in the kernel's repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70/tree/android-8.1/tools/iball-7271hd70), so iBall's firmware isn't needed.

The same inputs give the same system files, start-up files and libraries every time. The kernel differs from build to build, because Linux writes the build time into it.

Then go on with [installing.md](installing.md).

## The storage app

The first installation also needs a small app for Android 4.2, because that system gives no root access. It is signed with the public test keys from Android's source, which iBall used for the tablet; [hardware.md](hardware.md#writing-without-root) explains it. Download `platform.pk8` and `platform.x509.pem` from [`target/product/security`](https://android.googlesource.com/platform/build/+/refs/tags/android-4.2.2_r1/target/product/security/), put them in one folder, then:

```sh
sh install/storage_app/build.sh KEY_FOLDER storage.apk
```

## Images for a release

```sh
cp storage.apk local/
python3 rom/privacy.py learn       # once, tablet connected: the numbers a release must not hold
sh rom/release.sh VERSION          # and again with --slim
python3 rom/check_images.py --release --since OLD_VERSION   # both builds: nothing missing, and what changed
```

This builds from the committed state, **without your adb key**, and leaves the zip, the storage app and `SHA256SUMS` in `local/release/VERSION/`. Such images accept every computer in the rescue system, and USB debugging in Android is off until it is turned on by hand. The release text starts from `.github/release_notes.md`; the tag has to be the commit that is named in the zip.
