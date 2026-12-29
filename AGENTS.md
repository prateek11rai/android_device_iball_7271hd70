# Agent guide

LineageOS 15.1 (Android 8.1) port for the iBall Slide 3G 7271-HD70, a 2014 MediaTek MT8312 tablet. [`README.md`](README.md) explains what is built and why.

**Goal:** a full port, so that anyone who owns one can use all of it. Everything the tablet has should work, and nothing LineageOS brings is left out without a reason in `docs/status.md`.

**Two builds, nothing more, both in every release:** the full one, which has everything on by default, and the small one (`--slim`), for reading, videos, music and the web, which removes a lot and is quiet. It is only a list of what goes and a few settings in `rom/slim/`; whatever makes both better belongs in the full one. App settings and extensions are set up on the tablet and don't belong here.

## What can't be undone

- **`local/` can hold a backup with the tablet's IMEI.** Never delete, commit or publish it. The original Android 4.2 comes back from it with `install/restore.py`.
- **Backup first.** Write nothing to `boot`, `nvram`, `protect_f`, `protect_s`, `pro_info`, `uboot` or the preloader before a checked copy of the whole storage exists. The storage app only writes inside the recovery slot; keep it so.
- **Ask before erasing** apps and files, and before a restart when somebody uses the tablet. A new system without `--wipe` keeps apps and files.
- **Pushing, tags and releases need the owner's yes,** each time.
- **No calls, SMS or mobile data** on the owner's SIM. Their tablet runs with `--signal-only`; test with signal, network search and airplane mode, and hide long numbers when reading `logcat -b radio`: it shows the IMEI and SIM numbers.
- **Never commit** backups or anything from a tablet's own storage: IMEI, calibration, serial numbers, hardware addresses, `/data/nvram`, SIM and operator details, Wi-Fi names. Closed files are allowed only in `vendor/`; note there where they come from.
- **Nothing about the people and computers behind it** in files, pictures, commit messages or releases: no real names, private e-mail addresses, employers, home folders, computer names, keys or passwords. Commits use the GitHub noreply address. `tests/privacy.py` looks for all of this in every version of every file. It can't read pictures: look at each one. If something private was committed, tell the owner before anything else and don't push; what was already pushed counts as known to others, even after it is removed.
- **Nobody in the picture.** Camera tests use the back camera and numbers. Delete what a test took, and only that.

## Checks

| When | Run | Must hold |
|---|---|---|
| Before every commit | `python3 tests/run.py quick`, 2 s. The hook does it, where `sh tests/hooks/install.sh` could turn it on; it never replaces hooks that are already there. GitHub runs the tests again after a push | PASS |
| Before every push | `python3 tests/run.py`, 15 s. Once before that, with the tablet connected: `python3 tests/privacy.py learn` | PASS. A false alarm gets a narrow exception in the script, never a skipped check |
| After a change to the system | `sh rom/build.sh --try` (with `--slim` for the small build): builds, sends what changed, and runs the checks that belong to it | No FAIL |
| After a kernel change | `python3 tests/run.py kernel -v`, then `sh rom/build.sh --kernel --try` | Every line says PASS, or KNOWN for a difference that is there on purpose |
| New kernel, or before a release | `python3 tests/run.py tablet`, 2½ min; `tests/tablet/speed.py` when speed may have changed | No FAIL |
| After a change to a test | `python3 tests/run.py selftest` | Every fault is found |
| Pins | `python3 local/kernel/tools/iball-7271hd70/study/pins.py vmlinux`, with `llvm-objdump` on `PATH` | Every pin listed matches `docs/hardware.md`; the base phone's wiring differs |
| Image tools | `python3 rom/make_bootimg.py verify STOCK_IMAGE` | Rebuilds it byte for byte |

`run.py tablet` tests whatever build runs on the tablet, so nothing has to be built for it. Test only what changed: `run.py` lists what differs from the last release, and says whether one build on the tablet covers both.

## Read what your task needs

| Task | Read |
|---|---|
| Change a default, add or remove an app | [`docs/customizing.md`](docs/customizing.md). Add a line there when you add such a setting |
| Patch something in LineageOS | [`docs/how-it-is-made.md`](docs/how-it-is-made.md): where it comes from, and every patch with its reason. Add yours |
| Build from an empty clone, install, go back | [`docs/building.md`](docs/building.md), [`docs/installing.md`](docs/installing.md) |
| Try something on the tablet, or a fault you can't explain | [`docs/development.md`](docs/development.md): the loop, the two systems on the tablet, and traps that already cost time |
| Touch a driver, a pin, an address or the storage | [`docs/hardware.md`](docs/hardware.md), and the kernel's own [agent guide](https://github.com/prateek11rai/android_kernel_iball_7271hd70/blob/android-8.1/AGENTS.md) |
| Say what works, or fix what doesn't | [`docs/status.md`](docs/status.md): what works, how it was checked, what is open |
| Write or run a test | [`tests/README.md`](tests/README.md) |
| Make a release | [`docs/releasing.md`](docs/releasing.md), from top to bottom |
| Offer something to other projects | [`docs/upstream.md`](docs/upstream.md) |

Not sure which system the tablet runs? `adb shell getprop ro.build.version.release`: 8.1.0 is the port, 4.2.2 the stock system; nothing at all means the rescue system.

## Where things go

| Path | What to know |
|---|---|
| `rom/` | Makes the images. `build.sh` is the one command: `local/images/full`, with `--slim` `local/images/slim`. `assemble.py` turns a finished LineageOS 15.1 for another 32-bit phone into one for this tablet. `system/`, `ramdisk/`, `rescue/` hold the files it adds, `slim/` the small build, `lib*/` the small libraries written for it |
| `kernel/` | `COMMIT` is the commit of [our kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70) that a release uses; it may only name a pushed one. The code is in a clone, `local/kernel`: change and commit it there. `rom/build.sh --kernel` builds what is in that clone, pushed or not |
| `vendor/` | MediaTek's closed files, from `DeVviL/android_vendor_highscreen_giraffe` at `df35c145`. Don't edit them |
| `install/` | Backup, install, update, restore. Standalone Python, standard library only, except `fastboot_mtk.py` (pyusb, with its version in the file's head). `storage_app/` is the Android 4.2 app that `backup.py` and `recovery.py` talk to |
| `tests/` | **Every test and check, and nothing else.** `run.py` starts them all, `hooks/` holds the git hooks, `unit/` tests `install/` on a simulated tablet, `tablet/` is what needs the real one. A new test goes here and into `run.py` |
| `debug/` | Tools for looking into a problem, and `testboot/`, the tiny system used before Android started |
| `docs/` | What people read. One page for each question |
| `local/` | Ignored by git: downloads, build results, logs, backups |

No new folder at the top without the owner's yes.

## Rules

- **Hands-free.** The owner can't be asked to hold buttons. Every step on the tablet has to start over USB, and a failed one has to end in the rescue system by itself.
- **Raw offsets.** Nothing in the kernel may write to a raw eMMC address before the partition table in its log matches `docs/hardware.md`. A wrong start value once moved every access by 8 MB.
- **Say what was tested and where**, in the words of `docs/status.md`. "Builds", "matches stock", "runs" and "works" are different claims, and a simulated test is not a real one. Update `docs/status.md` in the same commit as the change.
- **Python:** standard library, exact type annotations, no `Any`. Short comments in code, plain English in the docs.
- Kernel code is GPL 2.0 and keeps its origin in the file header. `vendor/` keeps its makers' terms. Everything else is Apache 2.0.
- One topic in each commit.
