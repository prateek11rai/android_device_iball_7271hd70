# Working on the port

This is the loop used on macOS with a Linux VM. The scripts are in [`extras/`](../extras) and expect the working files in `local/`, which git ignores.

## The two systems on the tablet

| | Stock Android 4.2.2 | LineageOS 15.1, trial |
|---|---|---|
| Where it is | Internal storage; never changed | Files in `/storage/sdcard0/iball81/`, started by the image in the recovery slot |
| How to start it | `adb reboot` from LineageOS, about 60 seconds | `adb reboot recovery` from 4.2, 70 to 95 seconds |
| adb | Shell user | Root |
| How to tell | `adb shell getprop ro.build.version.release` says 4.2.2 | says 8.1.0 |

A trial start goes back to 4.2 by itself: after 12 minutes, unless `extras/hold.sh MINUTES` asks for more, and also when Android never finishes starting. Without USB power it stays on, so the tablet can be used by hand.

LineageOS sees that folder as `/hostfs/iball81`. Everything else in internal storage is locked against writing.

## Change something and try it

| Step | Command | Time |
|---|---|---|
| Kernel | Commit in the kernel clone, move the old `local/mtk-work/zImage` away, `sh extras/kernel-build/check.sh` | 15 s |
| System | `colima ssh -p rom -- sh -c "sh $PWD/extras/vm-assemble.sh && sh $PWD/extras/vm-overlay.sh"` | 15 s |
| Install, from 4.2 | `sh extras/push81.sh`: sends the changed files and writes the recovery slot | 10 s |
| Start | `sh extras/try81.sh 95`, then `sh extras/hold.sh 60` | 95 s |
| Read | `/hostfs/iball81/log/`: `kernel.txt`, `logcat.txt`, `state.txt`, `display.txt`, `input.txt`; the run before is in `log.old` | |

After a kernel change, export the patches again: `git format-patch 0098cf45 -o ../patches/kernel`.

## Tests that need nobody at the tablet

| Test | What it proves |
|---|---|
| `extras/selftest/sound.c` | Speaker and microphone |
| `extras/selftest/gps.c` | The GPS receiver answers |
| `echo 1000 > /sys/class/timed_output/vibrator/enable` while reading the motion sensor | Vibration |
| `extras/turn_test.sh` | Android turns the picture and injected taps. It does **not** prove the drivers' own directions |
| `extras/strokes.py touch.bin` | Lists what a real finger did. This is the proof for touch. Recording shows what was typed, **passwords too**, so it is off: create an empty `iball81/strokes` before a start to record `touch.bin` and `keys.bin` once, and delete them afterwards |

Programs for the tablet are built without an NDK: compile with clang for `armv7a-linux-androideabi`, then link in the VM with `extras/vm-program.sh`.

## Traps that cost time

- **Simulated input proves nothing about a driver.** Injected taps and made-up sensor values skip the driver. Rotation and swiping were both reported fine this way, and both were wrong.
- **Stock 4.2 and 4.4 turn things in different places.** 4.2 counts the upright tablet as normal (`ro.sf.hwrotation=270`) and turns touch in Android. The 4.4 touch driver turns positions itself. LineageOS counts the wide tablet as normal and turns touch in Android, so drivers have to report plain panel positions.
- **A library loaded by Android's main process can stop the whole system.** MediaTek's GPS library waits forever when `mnld` isn't running; an old sensor library makes the process abort. Try a new one in a separate program first, as `selftest/gps.c` does.
- **`libnvram` waits for `service.nvram_init=Ready`**, which MediaTek's settings service would set.
- **New kernel files must be committed** before a build: the VM gets a diff against `0098cf45`.
- **`getevent` holds its output back** when it writes to a file. Copy the raw events with `cat` instead.
- **`pkill -f WORD` in `adb shell` also stops the shell** that holds the word. Use process numbers.
- **One adb watcher at a time.** Two servers on the computer fight over the tablet.
