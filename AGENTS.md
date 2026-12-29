# Agent guide

LineageOS 15.1 (Android 8.1) port for the iBall Slide 3G 7271-HD70, a 2014 MediaTek MT8312 tablet. [`README.md`](README.md) explains what is built and why.

**Goal:** a full port, so that anyone who owns one can use all of it. Everything the tablet has should work, and nothing LineageOS brings is left out without a reason in `docs/status.md`.

**Two builds, nothing more, both in every release:** the full one, which has everything on by default, and the small one (`--slim`), for reading, videos, music and the web, which removes a lot and is quiet. It is only a list of what goes and a few settings in `rom/slim/`; whatever makes both better belongs in the full one. App settings and extensions are set up on the tablet and don't belong here.

## Start here

1. [`docs/status.md`](docs/status.md): what works, how it was checked, what is open.
2. [`docs/how-it-is-made.md`](docs/how-it-is-made.md): where LineageOS comes from, and every patch with its reason. Add a line there when you patch something. Then [`docs/building.md`](docs/building.md) and [`docs/installing.md`](docs/installing.md): from an empty clone to a running tablet, and back.
3. [`docs/development.md`](docs/development.md): the build and test loop, the two systems on the tablet, and traps that already cost time.
4. [`docs/hardware.md`](docs/hardware.md): pins, addresses, storage layout. Read it before touching a driver.
5. [`docs/customizing.md`](docs/customizing.md): every default that is a matter of taste, and where to change it. Add a line there when you add such a setting.
6. [`docs/upstream.md`](docs/upstream.md): what could be offered to other projects.

Then ask the tablet which system it runs: `adb shell getprop ro.build.version.release`. 8.1.0 is the port, 4.2.2 the stock system; nothing at all means the rescue system.

## Layout

| Path | What to know |
|---|---|
| `kernel/COMMIT` | The commit of [our kernel](https://github.com/prateek11rai/android_kernel_iball_7271hd70) that the build uses. Change the kernel there (clone in `local/kernel`), push it, then put the new commit here |
| `vendor/` | MediaTek's closed files, used by `rom/assemble.py`. From `DeVviL/android_vendor_highscreen_giraffe` at `df35c145`; don't edit them |
| `kernel/build/` | Compiles in the Linux VM. The tools that compare drivers with the stock kernel are in the kernel's repository, `local/kernel/tools/iball-7271hd70` |
| `rom/build.sh` | One command for all images, in `local/images/full`; with `--slim` in `local/images/slim`. `rom/inputs/prepare.sh` gets the inputs first, once. `rom/release.sh` packs images for other people, without the owner's adb key |
| `rom/assemble.py` | Turns a finished LineageOS 15.1 for another 32-bit phone into one for this tablet. `rom/ramdisk/`, `rom/rescue/` and `rom/system/` hold the files it adds, `rom/lib*/` the small libraries written for it |
| `install/` | `update.py` is the fast way to try a build. Standalone Python, standard library only, except `fastboot_mtk.py` (pyusb). `storage_app/` is the Android 4.2 app that `backup.py` and `recovery.py` talk to |
| `tests/` | **Every test and check, and nothing else.** `run.py` starts them all, `hooks/` holds the git hooks, `tablet/` what needs the tablet. A new test goes here and into `run.py` |
| `debug/` | Tools for looking into a problem, and `testboot/`, the tiny system used before Android started |
| `local/` | Ignored by git: downloads, build results, logs, backups. **It can hold a backup with the tablet's IMEI: never delete or publish it** |

## Checks

| When | Run | Must hold |
|---|---|---|
| Before every commit | `python3 tests/run.py quick`, 2 s. The hook does it, where `sh tests/hooks/install.sh` could turn it on; it never replaces hooks that are already there | PASS |
| Before every push | `python3 tests/run.py`, 10 s. Once before that, with the tablet connected: `python3 tests/privacy.py learn` | PASS. A false alarm gets a narrow exception in the script, never a skipped check |
| After a kernel change | `python3 tests/run.py kernel -v` | Every line says PASS. The panel's unused control link is left out on purpose, see `docs/hardware.md` |
| After any change to the system | `sh rom/build.sh --try` (with `--slim` for the small build): sends what changed and runs the checks that belong to it | No FAIL |
| New kernel, or before a release | `python3 tests/run.py tablet --report local/tested.json`, then `python3 tests/tested.py local/tested.json`: it renews the list of tests in the kernel's repository, and `rom/release.sh` stops when that list is for other code. `tests/tablet/speed.py` when speed may have changed | No FAIL; `sys.boot_completed` is 1 and `system_server` keeps its process number for two minutes |
| Before a release is uploaded | `python3 tests/run.py release VERSION -v` | PASS, and its last line says what still needs the tablet |
| After a change to a test | `python3 tests/run.py selftest` | Every fault is found |
| Pins | `python3 local/kernel/tools/iball-7271hd70/study/pins.py vmlinux`, with `llvm-objdump` on `PATH` | Every pin listed matches `docs/hardware.md`; the base phone's wiring differs |
| Image tools | `python3 rom/make_bootimg.py verify STOCK_IMAGE` | Rebuilds it byte for byte |

## Rules

- **Hands-free.** The owner can't be asked to hold buttons. Every step on the tablet has to start over USB, and a failed one has to end in the rescue system by itself.
- **Backup first.** Write nothing to `boot`, `nvram`, `protect_f`, `protect_s`, `pro_info`, `uboot` or the preloader before a checked copy of the whole storage exists. The storage app only writes inside the recovery slot; keep it so.
- **Ask before erasing** apps and files. A new system without `--wipe` keeps apps and files.
- **No calls, SMS or mobile data** on the owner's SIM. Their tablet runs with `--signal-only`; test with signal, network search and airplane mode, and hide long numbers when reading `logcat -b radio`: it shows the IMEI and SIM numbers.
- **Nobody in the picture.** Camera tests use the back camera and numbers. Delete what a test took, and only that.
- **Releases** start from `.github/release_notes.md` and always link to `firmware/README.md`. **Every version gets a release in both repositories**, with the same number and a link to the other one: here with the two packages, in the kernel's repository on the commit in `kernel/COMMIT`, with the built kernel, its configuration and `SHA256SUMS`. A tag alone isn't enough: visitors find nothing under Releases. Not marked as pre-release, unless it is known to be unsafe. Uploading a release needs the owner's yes.
- **Test only what changed.** `python3 tests/run.py release VERSION -v` checks both builds on the computer, lists every file that differs from the release before, and says whether one build on the tablet covers both. A new kernel needs the whole test bed once, with either build. Also let it sleep without the cable for a few minutes: with the cable in it never does.
- **New pictures** (`rom/screenshots.py full` and `slim`) only when something in them changed. Look at every picture for private things, and commit them before the tag.
- **Keep the way back.** The original Android 4.2 can be restored with `install/restore.py`. Never touch the backup.
- **Raw offsets.** Nothing in the kernel may write to a raw eMMC address before the partition table in its log matches `docs/hardware.md`. A wrong start value once moved every access by 8 MB.
- **Never commit** backups or anything from a tablet's own storage: IMEI, calibration, serial numbers, hardware addresses, `/data/nvram`, SIM and operator details, Wi-Fi names. Closed files are allowed only in `vendor/`; note there where they come from.
- **Nothing about the people and computers behind it** in files, pictures, commit messages or releases: no real names, private e-mail addresses, employers, home folders, computer names, keys or passwords. Commits use the GitHub noreply address. `tests/privacy.py` looks for all of this in every version of every file; `rom/build.sh` and `rom/release.sh` stop when it finds something. It can't read pictures: look at each one. If something private was committed, tell the owner before anything else and don't push; what was already pushed counts as known to others, even after it is removed.
- **Say what was tested and where**, in the words of `docs/status.md`. "Builds", "matches stock", "runs" and "works" are different claims, and a simulated test is not a real one. Update `docs/status.md` in the same commit as the change.
- Plain English in the docs, short comments in code, exact type annotations in Python.
- Kernel code is GPL 2.0 and keeps its origin in the file header. `vendor/` keeps its makers' terms. Everything else is Apache 2.0.
- Commit in logical steps. Push only when the owner has said so.
