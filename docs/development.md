# Working on the port

This is the loop used on macOS with a Linux VM. Set it up once with [building.md](building.md) and [installing.md](installing.md). Working files are in `local/`, which git ignores.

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
| Build | `sh rom/build.sh`, after a kernel change `sh rom/build.sh --kernel` | 20 to 40 s |
| Send what changed | `python3 install/update.py local/port81/build`; `--check` only lists it | An app 5 s, other files 35 s, a new kernel or start-up file 75 to 100 s |
| Install everything | `python3 install/install.py local/port81/build`; apps and files stay. Only needed when Android doesn't start | 4 to 10 min |
| Rescue system, when it changed | `python3 install/install.py local/port81/build --rescue-only` | 1 min |
| Read | `adb shell dmesg`, `adb logcat` | |

The kernel is a git clone of [our kernel repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70) in `local/kernel`; set `KERNEL` to use another one. Commit changes there first. After pushing them, write the new commit into `kernel/COMMIT`.

The first installation replaces Android 4.2 and needs `--backup` and `--replace-android`. `install/restore.py` puts the original back.

`update.py` works while Android runs. The tablet keeps a list of its files (`/system/etc/port-files.txt`), and only what differs from the new build is sent and checked. After you changed files on the tablet by hand, add `--thorough`: it then reads every file, which takes a minute.

## Tests that need nobody at the tablet

| Test | What it proves |
|---|---|
| `debug/tests/sound.c` | Speaker and microphone |
| `debug/tests/gps.c` | The GPS receiver answers |
| `debug/tests/video.c` | The chip's video decoder and encoder: speed, and the brightness of 64 fields to compare with the software codec |
| `screenrecord /sdcard/x.mp4`, then `ffmpeg -v error -i x.mp4 -f null -` on the computer | The encoder's file has no damage |
| `debug/tests/sensors.c`, `compass_sim.c` | Raw sensor values; the compass's learning with made-up turns |
| `debug/tests/fm.c` | The FM radio tunes, and its sound reaches Android |
| `debug/tests/cameras.c` | Which camera chips are there. Stop `cameraserver` first |
| `echo -wdout 65 1 > /sys/devices/virtual/misc/mtgpio/pin` with the back camera's preview open | The back camera, also when the tablet lies on it: the light shines into the picture. Write 0 afterwards |
| `echo 1000 > /sys/class/timed_output/vibrator/enable` while reading the motion sensor | Vibration |
| `debug/tests/turn_test.sh` | Android turns the picture and injected taps. It does **not** prove the drivers' own directions |
| `cat /dev/input/eventN > FILE`, then `debug/tests/strokes.py FILE` | Lists what a real finger did. This is the proof for touch. It also shows what was typed, **passwords too**: record only for a test, and delete the file |

Programs for the tablet are built without an NDK: compile with clang for `armv7a-linux-androideabi`, then link in the VM with `debug/tests/vm-program.sh`.

## Traps that cost time

- **Simulated input proves nothing about a driver.** Injected taps and made-up sensor values skip the driver. Rotation and swiping were both reported fine this way, and both were wrong.
- **Stock 4.2 and 4.4 turn things in different places.** 4.2 counts the upright tablet as normal (`ro.sf.hwrotation=270`) and turns touch in Android. The 4.4 touch driver turns positions itself. LineageOS counts the wide tablet as normal and turns touch in Android, so drivers have to report plain panel positions.
- **A library loaded by Android's main process can stop the whole system.** MediaTek's GPS library waits forever when `mnld` isn't running; an old sensor library makes the process abort. Try a new one in a separate program first, as `debug/tests/gps.c` does.
- **MediaTek's files come in sets.** The scaler library of the 15.1 set talks to a kernel interface that this kernel doesn't have, and four camera libraries need files that were never published. The set for LineageOS 14.1 fits, see `vendor/README.md`.
- **The camera files expect Android 7's insides.** Buffers, callbacks and some functions differ in 8.1. `rom/libcamadapter/adapter.c` translates; a crash in `cameraserver` usually means that something is missing there.
- **The video files are of two ages.** The decoder is from the Android 5 set, the driver below it from the Android 6 set, and every MT6582 port has this pair. That is why they decode in software. `rom/libcodecs/codecs.c` answers what the driver gets wrong, and `DECODER_CODE` in `rom/assemble.py` lists the changed instructions.
- **The kernel can't map an ION buffer by its normal address** for the picture converter (`M4U ... Bad address`). Give it the hardware address.
- **Compiled files live in `/system/lib`**, not `/system/vendor/lib`, even most of MediaTek's. A test copy in the wrong place is never loaded: check `/proc/PID/maps`.
- **Don't keep `/system` writable longer than needed.** Android's own tools then leave compiled copies in `/system/framework/oat`. `update.py --thorough` finds and removes them.
- **Android's own `dd` has no `conv=notrunc`** and stops with an error. Use `/sbin/busybox dd`, and never hide its messages.
- **`adb` forgets that it was root** after a lost connection. `adb root` again before trusting an empty answer.
- **Camera tests take pictures of people.** The front camera sees whoever sits at the tablet. Test with the back camera, look at numbers instead of pictures, and delete what was taken.
- **MediaTek's log is cut short** by Android as "chatty". `adb logcat -G 8M; adb logcat -P ""` shows all of it.
- **`libnvram` waits for `service.nvram_init=Ready`**, which MediaTek's settings service would set.
- **New kernel files must be committed** before a build: the VM gets a diff against `0098cf45`.
- **`getevent` holds its output back** when it writes to a file. Copy the raw events with `cat` instead.
- **`pkill -f WORD` in `adb shell` also stops the shell** that holds the word. Use process numbers.
- **A Mac can miss the tablet coming back** after a restart and keeps a dead entry ("device not responding" in adb's log). It looks like a hung tablet. `install/usbreset.c` makes the Mac look again; `install/install.py` does it by itself.
- **Android 4.2's adb reports success for every command.** Ask for text, not for the exit code.
- **The USB connection drops now and then**, also in the rescue system: the tablet's log shows the computer going silent, and nothing on the tablet stops. `install.py` and `restore.py` connect again and repeat the step.
- **A backup made in running Android is not a clean copy of `p7`** (apps and settings): small files that were just written hold zeros. Android 4.2 hangs while starting with them. System, firmware and shared storage are fine.
- **`am start -W` may never return** for an activity that closes at once. Give it a time limit.
- **One adb watcher at a time.** Two servers on the computer fight over the tablet.
