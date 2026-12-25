# Agent guide

LineageOS 15.1 (Android 8.1) port for the iBall Slide 3G 7271-HD70, a 2014 MediaTek MT8312 tablet, to be used as a reader. Read `README.md` for the state of each part and `docs/hardware.md` before touching a driver.

## Layout

- `patches/kernel/`: `git format-patch` output on top of `DeVviL/android_kernel_mediatek_giraffe`, branch `lineage-15.1`, commit `0098cf45`. Change the kernel in a clone and export again; don't edit patches by hand.
- `testboot/`: `init`, a busybox shell script for the first-start ramdisk. A static 32-bit ARM busybox goes in at `/bin/busybox`, and `paint` (from `build_paint.sh`) at `/bin/paint`; it draws touches and keys on the screen and logs them.
- `rom/`: `assemble.py` turns a finished LineageOS 15.1 for another 32-bit phone into one for this tablet; `ramdisk/` and `system/` hold the files it adds.
- `extras/`: rougher working scripts, listed in its README. They expect the working files in `local/`, which git ignores.
- `tools/`: standalone Python scripts, standard library only, except `fastboot_mtk.py` (pyusb). `storage_app/` is the Android 4.2 app that `backup.py` and `recovery.py` talk to.

## Checks

- Drivers: `python3 tools/make_elf.py` on the stock kernel, then `python3 tools/compare_drivers.py STOCK.elf vmlinux`. Every line must say PASS. The panel's control link is left out on purpose, see `docs/hardware.md`. Needs `llvm-objdump` on `PATH`.
- Pins: `python3 tools/pins.py vmlinux`. Every pin listed must match `docs/hardware.md`; the base phone's wiring differs.
- Images: `python3 tools/make_bootimg.py verify STOCK_IMAGE` must rebuild it byte for byte.
- On the tablet: write the image with `tools/recovery.py`, `adb reboot recovery`, then read the report on the USB serial port. If no port appears, wait for Android and read `/proc/last_kmsg`.
- After a failed build, delete the old `zImage` first, or the checks run on the previous kernel.

## Rules

- **Hands-free.** The owner can't be asked to hold buttons. Every step on the tablet has to start over USB and return to Android by itself, including when it fails.
- **Backup first.** Write nothing to `boot`, `nvram`, `protect_f`, `protect_s`, `pro_info`, `uboot` or the preloader before a checked copy of the whole storage exists. The storage app only writes inside the recovery slot; keep it so.
- **Raw offsets.** Nothing in the kernel may write to a raw eMMC address before the partition table in its log matches `docs/hardware.md`. A wrong start value once moved every access by 8 MB.
- **Never commit** stock firmware, backups, files taken from them, `gslx680_fw.h`, serial numbers or IMEIs.
- Say what was tested and where. "Builds", "matches stock" and "works on the tablet" are three different claims.
- Plain English in the docs, short comments in code, exact type annotations in Python.
- Kernel code is GPL 2.0 and keeps its origin in the file header. Everything else is Apache 2.0.
- Commit in logical steps. Don't push; the owner does.
