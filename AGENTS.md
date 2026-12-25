# Agent guide

LineageOS 15.1 (Android 8.1) port for the iBall Slide 3G 7271-HD70, a 2014 MediaTek MT8312 tablet, to be used as a reader. Read `README.md` for the state of each part and `docs/hardware.md` before touching a driver.

## Layout

- `patches/kernel/`: `git format-patch` output on top of `DeVviL/android_kernel_mediatek_giraffe`, branch `lineage-15.1`, commit `0098cf45`. Change the kernel in a clone and export again; don't edit patches by hand.
- `testboot/`: `init` and `serve`, busybox shell scripts for the first-start ramdisk. A static 32-bit ARM busybox goes in at `/bin/busybox`.
- `tools/`: standalone Python scripts, standard library only, except `fastboot_mtk.py` (pyusb).

## Checks

- Drivers: `python3 tools/make_elf.py` on the stock kernel, then `python3 tools/compare_drivers.py STOCK.elf vmlinux`. Every line must say PASS. Needs `llvm-objdump` on `PATH`.
- Pins: `python3 tools/pins.py vmlinux`. Every pin listed must match `docs/hardware.md`; the base phone's wiring differs.
- Images: `python3 tools/make_bootimg.py verify STOCK_IMAGE` must rebuild it byte for byte.
- After a failed build, delete the old `zImage` first, or the checks run on the previous kernel.

## Rules

- **Hands-free.** The owner can't be asked to hold buttons. Every step on the tablet has to start over USB and return to Android by itself, including when it fails.
- **Backup first.** Write nothing to `boot`, `nvram`, `protect_f`, `protect_s`, `pro_info`, `uboot` or the preloader before a checked copy of the whole storage exists. `fastboot_mtk.py` only allows `recovery`; keep it so.
- **Never commit** stock firmware, backups, files taken from them, `gslx680_fw.h`, serial numbers or IMEIs.
- Say what was tested and where. "Builds", "matches stock" and "works on the tablet" are three different claims.
- Plain English in the docs, short comments in code, exact type annotations in Python.
- Kernel code is GPL 2.0 and keeps its origin in the file header. Everything else is Apache 2.0.
- Commit in logical steps. Don't push; the owner does.
