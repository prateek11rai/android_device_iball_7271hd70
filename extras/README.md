# Extras

Working scripts from the bring-up, kept together while the port is in progress. The loop that uses them is in [docs/development.md](../docs/development.md). They are rougher than [`tools/`](../tools) and expect the working files in `local/`, which git ignores: backups, firmware, ROM images and logs.

| Script | What it does |
|---|---|
| `kernel-build/check.sh` | Builds the kernel in a Linux VM and compares its drivers with the stock ones |
| `parget.sh`, `ota_sig.py`, `sdat.py` | Download a LineageOS zip in parts, verify its signature, unpack its system image |
| `vm-unpack.sh`, `vm-link.sh`, `vm-assemble.sh` | Mount that system in the VM, link the small libraries in `rom/`, run [`rom/assemble.py`](../rom/assemble.py) |
| `elfneed.py` | Lists libraries and functions that compiled files need and the ROM doesn't have |
| `vm-overlay.sh`, `push81.sh` | Pack only the files that changed since the last full copy and send them, with a new recovery image |
| `try81.sh` | Starts LineageOS from the recovery slot and follows it over USB |
| `hold.sh` | Asks a trial start for more time before it returns to Android 4.2 |
| `selftest/`, `vm-program.sh` | Programs that test sound and GPS on the tablet without anyone there, and the script that links them |
| `tap.py` | Taps things on the screen by their text over adb and lists what is shown |
| `strokes.py` | Lists the finger strokes and key presses that a trial start recorded |
| `turn_test.sh` | Runs on the tablet: simulates turning it and checks screen, taps and scrolling |
| `try.sh`, `boot_test.py`, `lastlog.sh`, `sh.py`, `serial_cmd.py` | The same for the small test system: start, log, run a command |
| `regs.py`, `blink.py`, `blpower.py` | Read display registers and test the backlight |
| `logo.py` | Draws the start-up pictures stored in a backup |
| `kernel_info.py`, `mtk_serial.py`, `fastboot_probe.sh` | Look at stock images and the bootloader |
