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
| **All in one** | `sh rom/build.sh --try`, with `--slim` for the small build: builds, sends what changed, and runs only the checks that belong to it | 1 to 1½ min; 3 with new start-up files |
| Build | `sh rom/build.sh`, after a kernel change `sh rom/build.sh --kernel` | 20 to 40 s |
| Send what changed | `python3 install/update.py local/images/full`; `--check` only lists it | An app 5 s, other files 35 s, a new kernel or start-up file 75 to 100 s |
| Install everything | `python3 install/install.py local/images/full`; apps and files stay. Only needed when Android doesn't start | 4 to 10 min |
| Rescue system, when it changed | `python3 install/install.py local/images/full --rescue-only` | 1 min |
| Check | `python3 debug/check.py` for the hardware, `python3 debug/speed.py --restart` for speed and memory | 75 s, 2 to 3 min |
| Read | `adb shell dmesg`, `adb logcat` | |

The kernel is a git clone of [our kernel repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70) in `local/kernel`; set `KERNEL` to use another one. Commit changes there first. After pushing them, write the new commit into `kernel/COMMIT`.

The first installation replaces Android 4.2 and needs `--backup` and `--replace-android`. `install/restore.py` puts the original back.

`update.py` works while Android runs. The tablet keeps a list of its files (`/system/etc/port-files.txt`), and only what differs from the new build is sent and checked. After you changed files on the tablet by hand, add `--thorough`: it then reads every file, which takes a minute.

## Tests that need no tablet

| Command | What it checks |
|---|---|
| `python3 rom/check_images.py` | The finished images of both builds, in seconds: every file, library, service, link, app and script, and that the small build is the full one except for what `rom/slim/` says. With `--since VERSION` also what changed since that release, and what still needs a tablet |
| `sh kernel/build/check.sh` | Builds the kernel and runs 18 parts of its drivers next to iBall's: screen, touch, cameras, charging, battery, processor |

They can't replace the tablet: nothing imitates its chips, and MediaTek's closed drivers only run on them. But they say when a test there would show nothing new.

## Tests that need nobody at the tablet

`python3 debug/check.py` checks the whole tablet in about two minutes; see [debug/README.md](../debug/README.md). `python3 debug/check.py video 3g` runs only what has these words in its name. The whole of it is for a new kernel and before a release, like `debug/speed.py`; for anything else `--try` picks the right ones. These go deeper:

| Test | What it proves |
|---|---|
| `screenrecord /sdcard/x.mp4`, then `ffmpeg -v error -i x.mp4 -f null -` on the computer | The encoder's file has no damage |
| `debug/tests/ril_data.c`, part of `check.py` | Mobile data from Android's request to the network interface, with a modem played by the program. It does **not** prove that a network accepts it |
| `debug/tests/compass_sim.c` | The compass's learning, with made-up turns |
| `dmesg \| grep kd_sensorlist` after `stop cameraserver; start cameraserver` | Which camera chips answer, by number |
| `echo -wdout 65 1 > /sys/devices/virtual/misc/mtgpio/pin` with the back camera's preview open | The back camera, also when the tablet lies on it: the light shines into the picture. Write 0 afterwards |
| `debug/tests/turn_test.sh` | Android turns the picture and injected taps. It does **not** prove the drivers' own directions |
| `cat /dev/input/eventN > FILE`, then `debug/tests/strokes.py FILE` | Lists what a real finger did. This is the proof for touch. It also shows what was typed, **passwords too**: record only for a test, and delete the file |

### SELinux

A new service, device file or folder in `/data` needs a line in [`rom/sepolicy/`](../rom/sepolicy): what it is in `file_contexts`, what may use it in `iball.te`. `python3 debug/denials.py` lists what was refused since the start, already in the form of a rule. Look first whether the file only has the wrong label. `rom/sepolicy/policy.py ask POLICY SOURCE TARGET CLASS` says what the finished policy allows; there is no source of the base's policy here, so `policy.py` adds to the compiled one.

Programs for the tablet are built without an NDK: `debug/build.sh` compiles them with clang and links them in the VM.

## Traps that cost time

- **Simulated input proves nothing about a driver.** Injected taps and made-up sensor values skip the driver. Rotation and swiping were both reported fine this way, and both were wrong.
- **Stock 4.2 and 4.4 turn things in different places.** 4.2 counts the upright tablet as normal (`ro.sf.hwrotation=270`) and turns touch in Android. The 4.4 touch driver turns positions itself. LineageOS counts the wide tablet as normal and turns touch in Android, so drivers have to report plain panel positions.
- **A library loaded by Android's main process can stop the whole system.** MediaTek's GPS library waits forever when `mnld` isn't running; an old sensor library makes the process abort. Try a new one in a separate program first, as `debug/tests/gps.c` does.
- **MediaTek's files come in sets.** The scaler library of the 15.1 set talks to a kernel interface that this kernel doesn't have, and four camera libraries need files that were never published. The set for LineageOS 14.1 fits, see `vendor/README.md`.
- **The camera files expect Android 7's insides.** Buffers, callbacks and some functions differ in 8.1. `rom/libcamadapter/adapter.c` translates; a crash in `cameraserver` usually means that something is missing there.
- **The video files are of two ages.** The decoder is from the Android 5 set, the driver below it from the Android 6 set, and every MT6582 port has this pair. That is why they decode in software. `rom/libcodecs/codecs.c` answers what the driver gets wrong, and `DECODER_CODE` in `rom/assemble.py` lists the changed instructions.
- **The video encoder relied on empty memory** and failed now and then. `setprop libc.debug.malloc.options fill_on_alloc` with `libc.debug.malloc.program omx@1.0-service`, then a restart of the `mediacodec` service, fills new memory with junk and makes such faults show every time. Set both to `""` afterwards.
- **SELinux: `setenforce 1` said yes and did nothing.** The base kernel sets the wanted value to 0 before using it. Always read `getenforce` back.
- **A folder without a label is closed to everyone** once SELinux enforces. `rom/assemble.py` stops when a file or folder has none.
- **"No refusals in the log" doesn't mean that nothing broke.** With SELinux blocking, the modem never started because it couldn't write the setting `ccci.decrypt.state`, and the line about it had already left the kernel's short log. Run the whole test bed with blocking on, and `debug/denials.py` right after a start.
- **The small build doesn't stand for the full one.** It passed everything with SELinux blocking, while the full one didn't start: `mnld` wasn't allowed to bind its socket, and Android's main process waits for it. After a change to the rules, start both. If one hangs: `adb root`, `setenforce 0`, `stop; start`, then `debug/denials.py` shows everything at once.
- **SELinux makes the linker ignore `LD_PRELOAD`** when init starts a service in its own domain. The cameras were gone until `init` got `noatsecure` for `cameraserver`.
- **The kernel can't map an ION buffer by its normal address** for the picture converter (`M4U ... Bad address`). Give it the hardware address.
- **Compiled files live in `/system/lib`**, not `/system/vendor/lib`, even most of MediaTek's. A test copy in the wrong place is never loaded: check `/proc/PID/maps`.
- **The start-up program passes a refresh rate of 1,000,000.** Android believed it and drew without any timing, so nearly every picture came late. The kernel now ignores it; `dumpsys SurfaceFlinger | grep refresh-rate` has to say 60.
- **The parts of Android 8.1 rely on each other without checking.** Taking away Wi-Fi Direct alone made the display service crash at every start, because Cast was still on. Watch `adb logcat -b crash` after removing something.
- **`adb` is off while the tablet charges switched off**, and only the power key starts Android then. To test it hands-free, let `rom/ramdisk/first.sh` save what you want to see to `p6` after 40 seconds and call `/sbin/restart`.
- **Android switches the camera's clock pins off** when it closes a camera. A test program that asks the chips afterwards gets no answer, although the cameras work.
- **Don't keep `/system` writable longer than needed.** Android's own tools then leave compiled copies in `/system/framework/oat`. `update.py --thorough` finds and removes them.
- **Android's own `dd` has no `conv=notrunc` or `conv=fsync`** and stops with an error. Use `/sbin/busybox dd`, and never hide its messages.
- **Android doesn't notice a changed app after an update without `--wipe`.** It keeps what it read from each app in `/data/system/package_cache` and compares only the date of the app's folder, which is 2009 in every build. Pages that a build switches on or off stayed as they were. `install.py` and `update.py` clear that folder; do the same after changing an app by hand.
- **Something that works can still have the wrong numbers.** The battery charged and showed a level, with the base phone's settings, 0.15 V too high. The kernel repository's `compare_drivers.py` now compares charging, battery tables and processor voltages with the stock kernel. Anything the base phone sets for its own board needs the same.
- **Reading `/proc/mtk_battery_cmd/current_cmd` stops charging** until the next start, MediaTek's kernel does this on purpose. `echo "0 0"` into it charges again.
- **The shared storage is a file system of its own (sdcardfs).** What works on `/data` can fail there: overwriting a file did, up to v0.1.4, and the storage test only ever wrote new ones. `check.py shared` tests it.
- **A connected cable keeps the tablet awake**, so nothing tested over USB ever sleeps. Versions up to v0.1.3 passed every test and restarted within seconds of the first real sleep. `check.py deep` now starts one through `/sys/module/mt_sleep/parameters/slp_now`. Before a release, also pull the cable out, press the power key, wait a minute, and look for a new `SYSTEM_BOOT` in `dumpsys dropbox`.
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
- **An empty first page stops the launcher.** After a turn it stays at `mWorkspaceLoading=true` (`adb shell dumpsys activity org.lineageos.trebuchet`) and ignores every long press until it is started again.
- **`input draganddrop` lets go of an icon too early**: it moves before the launcher sees the long press. Send the touch with `sendevent` and hold it for a second.
- **One adb watcher at a time.** Two servers on the computer fight over the tablet.
