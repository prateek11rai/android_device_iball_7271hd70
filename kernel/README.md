# Kernel

The Linux kernel talks to the hardware. No kernel source for this tablet could be found, so this one starts from the kernel of the Highscreen Zera F, a phone with nearly the same chip. The patches add what is different on the tablet.

| Path | What it is |
|---|---|
| `patches/` | 20 changes, applied in order on top of [`android_kernel_mediatek_giraffe`](https://github.com/DeVviL/android_kernel_mediatek_giraffe) at commit `0098cf45910887acf06610755c672937a84bde31`. GPL 2.0 |
| `build/` | Compiles the kernel in the Linux VM. `check.sh` builds and then compares the drivers |
| `tools/compare_drivers.py` | Runs the stock screen and touch drivers and ours in a small ARM interpreter and compares every pin change, register write and delay |
| `tools/pins.py` | Lists the pins a kernel uses |
| `tools/kernel_info.py`, `kallsyms.py`, `make_elf.py` | Read a stock kernel: its version, its function names, and a form that `objdump` and `gdb` understand |
| `tools/extract_touch_firmware.py` | Takes Silead's touch firmware from your own copy of the stock firmware. It must never be committed |

## The patches

| Patches | What they do |
|---|---|
| 1, 5, 7, 8 | Build for this tablet: configuration, where its storage starts, parts switched off |
| 2, 3, 6, 10, 14 | Screen: the bridge chip, the panel and the picture layer |
| 4, 18 | Touch |
| 11, 12, 13 | What Android 8 expects from a kernel this old |
| 15, 16, 17, 19 | Motion sensor, keys, USB sticks |
| 20 | A restart that hangs is ended by the hardware |
| 9 | Debugging only: keeps the log of a failed start where stock Android can show it |

[docs/building.md](../docs/building.md) has the build, [docs/hardware.md](../docs/hardware.md) the pins and addresses behind the drivers.
