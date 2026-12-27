# Where this work can go

Checked on 25 December 2026 against LineageOS's own [device support requirements](https://github.com/LineageOS/charter/blob/main/device-support-requirements.md) and build list.

## An official LineageOS build: not possible

- LineageOS builds only versions 22.2, 23.2 and 24.0 today. Android 8.1 (15.1) is no longer built, and a newer version would be a new port.
- The requirements ask for everything that worked in the stock system, including cameras, 3G and GPS, with SELinux enforcing.
- The system has to be compiled from source. This one is assembled from a finished build.

## What can be offered

| What | Where | State |
|---|---|---|
| Kernel changes 11 to 13: 64-bit binder on 32-bit ARM, `sdcardfs` mount options, ambient capabilities | [`android_kernel_mediatek_giraffe`](https://github.com/DeVviL/android_kernel_mediatek_giraffe), the base kernel. They help any MT6582 device with Android 8 | Not offered yet. The repository was last changed in August 2020, so there may be no answer |
| Panel, touch, bridge and board patches | The same place, or a fork of the kernel for this tablet | Work on the tablet |
| This repository | Public on GitHub as an unofficial port | Private until the owner opens it |
| The video decoder and encoder fixes: `rom/libcodecs`, `DECODER_CODE` and `ENCODER_CODE` in `rom/assemble.py` | Any MT6582 port with these files, Android 6 and newer. They decode in software today | Works on the tablet, not offered yet |
| The sensor and sleep libraries in `rom/` | Any MT6582 device with Android 8.1 | Apache 2.0, one file each |

## Before anything is sent

- A person reads and understands every change, and answers the review. LineageOS's [rules for AI help](https://github.com/LineageOS/charter/blob/main/ai-coding-assistants.md) ask for this, and it is fair to any maintainer.
- Drivers are described from what the stock kernel does (pins, values, delays). No stock code or firmware goes in.
- Kernel changes stay GPL 2.0 and keep their origin, for example `UPSTREAM:` for the capabilities backport.
- Going public also means running `python3 rom/privacy.py` once more over the whole history and the published packages, and looking at every picture.
