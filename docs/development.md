# Working on the port

This is the loop used on macOS with a Linux VM. The scripts are in [`extras/`](../extras) and expect the working files in `local/`, which git ignores.

## The two systems on the tablet

| | LineageOS 15.1 | Rescue system |
|---|---|---|
| Where it is | Boot slot, and the partitions `p5` (system), `p6` (cache), `p7` (apps and files) | Recovery slot; runs from memory and mounts nothing |
| How to start it | Turn the tablet on; from rescue `adb shell restart` | `adb reboot recovery`; from rescue `adb shell restart recovery` |
| adb | After `adb root`, root | Root |
| How to tell | `adb shell getprop ro.build.version.release` says 8.1.0 | `adb devices` says `recovery` |

When Android hasn't finished starting after 10 minutes, the tablet restarts into the rescue system by itself (`rom/ramdisk/first.sh`). The rescue system goes back to Android after 15 minutes in which nobody touched `/tmp/alive`. So a bad build can always be repaired over USB, without buttons.

## Change something and try it

| Step | Command | Time |
|---|---|---|
| Build | `sh extras/build.sh`, after a kernel change `sh extras/build.sh --kernel` | 20 to 40 s |
| Install and start | `python3 tools/install.py local/port81/build`; apps and files stay | 3 to 4 min |
| Rescue system, when it changed | `python3 tools/install.py local/port81/build --rescue-only` | 1 min |
| Read | `adb shell dmesg`, `adb logcat` | |

Kernel changes have to be committed in the kernel clone first. Export the patches afterwards: `git format-patch 0098cf45 -o ../patches/kernel`.

The first installation replaces Android 4.2 and needs `--backup` and `--replace-android`. `tools/restore.py` puts the original back.

## Tests that need nobody at the tablet

| Test | What it proves |
|---|---|
| `extras/selftest/sound.c` | Speaker and microphone |
| `extras/selftest/gps.c` | The GPS receiver answers |
| `echo 1000 > /sys/class/timed_output/vibrator/enable` while reading the motion sensor | Vibration |
| `extras/turn_test.sh` | Android turns the picture and injected taps. It does **not** prove the drivers' own directions |
| `cat /dev/input/eventN > FILE`, then `extras/strokes.py FILE` | Lists what a real finger did. This is the proof for touch. It also shows what was typed, **passwords too**: record only for a test, and delete the file |

Programs for the tablet are built without an NDK: compile with clang for `armv7a-linux-androideabi`, then link in the VM with `extras/vm-program.sh`.

## Traps that cost time

- **Simulated input proves nothing about a driver.** Injected taps and made-up sensor values skip the driver. Rotation and swiping were both reported fine this way, and both were wrong.
- **Stock 4.2 and 4.4 turn things in different places.** 4.2 counts the upright tablet as normal (`ro.sf.hwrotation=270`) and turns touch in Android. The 4.4 touch driver turns positions itself. LineageOS counts the wide tablet as normal and turns touch in Android, so drivers have to report plain panel positions.
- **A library loaded by Android's main process can stop the whole system.** MediaTek's GPS library waits forever when `mnld` isn't running; an old sensor library makes the process abort. Try a new one in a separate program first, as `selftest/gps.c` does.
- **`libnvram` waits for `service.nvram_init=Ready`**, which MediaTek's settings service would set.
- **New kernel files must be committed** before a build: the VM gets a diff against `0098cf45`.
- **`getevent` holds its output back** when it writes to a file. Copy the raw events with `cat` instead.
- **`pkill -f WORD` in `adb shell` also stops the shell** that holds the word. Use process numbers.
- **A Mac can miss the tablet coming back** after a restart and keeps a dead entry ("device not responding" in adb's log). It looks like a hung tablet. `extras/usbreset.c` makes the Mac look again; `tools/install.py` does it by itself.
- **Android 4.2's adb reports success for every command.** Ask for text, not for the exit code.
- **The USB connection drops now and then**, also in the rescue system: the tablet's log shows the computer going silent, and nothing on the tablet stops. `install.py` and `restore.py` connect again and repeat the step.
- **A backup made in running Android is not a clean copy of `p7`** (apps and settings): small files that were just written hold zeros. Android 4.2 hangs while starting with them. System, firmware and shared storage are fine.
- **`am start -W` may never return** for an activity that closes at once. Give it a time limit.
- **One adb watcher at a time.** Two servers on the computer fight over the tablet.
