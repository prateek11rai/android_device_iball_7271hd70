# Kernel

The Linux kernel talks to the hardware. Its source is in [its own repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70), a fork of the kernel for the Highscreen Zera F, a phone with nearly the same chip. Our changes are the commits on top, one topic each.

| Path | What it is |
|---|---|
| `COMMIT` | The commit of our kernel that this version is built from |
| `build/` | Compiles the kernel in the Linux VM. `check.sh` builds and then compares the drivers |
| `tools/tested.py` | Writes the last test run into the kernel repository's [list of tests](https://github.com/prateek11rai/android_kernel_iball_7271hd70/blob/android-8.1/.github/TESTED.md) |
| `tools/kernel_info.py` | Prints what a stock kernel says about itself: version, settings, names of drivers |
| `tools/extract_touch_firmware.py` | Took Silead's touch firmware out of the stock kernel. The kernel repository contains the result |

The tools that study the stock kernel and compare our drivers with it are [in the kernel's repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70/tree/android-8.1/tools/iball-7271hd70). `check.sh` here uses them from your clone in `local/kernel`.

[docs/building.md](../docs/building.md) has the build, [docs/hardware.md](../docs/hardware.md) the pins and addresses behind the drivers.
