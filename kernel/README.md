# Kernel

The Linux kernel talks to the hardware. Its source is in [its own repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70), a fork of the kernel for the Highscreen Zera F, a phone with nearly the same chip. Our changes are the commits on top, one topic each.

| Path | What it is |
|---|---|
| `COMMIT` | The commit of our kernel that this version is built from |
| `build/` | Compiles the kernel in the Linux VM. `check.sh` builds and then compares the drivers |
| `tools/compare_drivers.py` | Runs the stock screen and touch drivers and ours in a small ARM interpreter and compares every pin change, register write and delay |
| `tools/pins.py` | Lists the pins a kernel uses |
| `tools/kernel_info.py`, `kallsyms.py`, `make_elf.py` | Read a stock kernel: its version, its function names, and a form that `objdump` and `gdb` understand |
| `tools/extract_touch_firmware.py` | Took Silead's touch firmware out of the stock kernel. The kernel repository contains the result |

[docs/building.md](../docs/building.md) has the build, [docs/hardware.md](../docs/hardware.md) the pins and addresses behind the drivers.
