# ROM

This turns a finished LineageOS 15.1 for the OnePlus One into one for this tablet. Android is not compiled here, so a build takes seconds, not hours. [How it is made](../docs/how-it-is-made.md) lists every change and its reason.

```
LineageOS for the OnePlus One ─┐
closed files for this chip ────┼─ assemble.py ─┬─ system.img
system/ and lib*/ ─────────────┘               ├─ start-up files ─┐
ramdisk/, rescue/, LineageOS's recovery ───────┴─ rescue files ───┼─ make_bootimg.py ─┬─ boot.img
kernel (../kernel) ───────────────────────────────────────────────┘                   └─ rescue.img
```

| Path | What it is |
|---|---|
| `inputs/prepare.sh` | Gets and checks everything the build needs, once. The other files there are its helpers, plus `ota_sig.py` (checks LineageOS's signature), `parget.sh` (downloads in parts) and `elfneed.py` (lists what a closed file needs and the ROM lacks) |
| `build.sh` | Builds all three images: the full system, or the small one with `--slim` |
| `sepolicy/` | SELinux: labels for this chip's devices and files, domains for the added services, and `policy.py`, which adds them to the base's compiled policy |
| `apk.py`, `camera_app.py`, `browser_app.py`, `home_screen.py` | Change files inside LineageOS's apps: the camera app for this screen, two corrections in the browser, and in the small build the home screen and two entries that lead nowhere |
| `slim/` | The small build: `remove.txt` lists what it leaves out, `build.prop` and `system/` hold its settings |
| `release.sh` | Packs images for a release, without your adb key |
| `check_images.py` | Checks the finished images of both builds without a tablet, and lists what changed since a release |
| `privacy.py` | Looks for private things: your tablet's numbers, your name, your computer, in the whole history and inside release packages. The build and the release stop when it finds one |
| `build/` | Its steps: compile the small libraries, put the system together in the Linux VM |
| `assemble.py` | Removes the phone's drivers, adds this chip's files and our settings |
| `make_bootimg.py` | Packs a kernel and start-up files the way this tablet's bootloader wants them |
| `ramdisk/` | Files Android starts from: storage, devices, services. `first.sh` runs before Android and goes to the rescue system when it doesn't come up |
| `rescue/` | The rescue system's start-up |
| `system/` | Settings and permission files that go into `system.img` |
| `libion/`, `libsensors/`, `libsuspend/`, `libcurl/`, `libcamadapter/`, `libcodecs/` | Small libraries that connect the closed files to Android 8.1: graphics memory, motion sensor and compass, sleep, a stand-in for a library the GPS files ask for, the cameras, and video |
| `libril/` | The 3G library: Google's reference library, fetched by `inputs/prepare.sh`, with this modem's differences |
| `restart/` | A tiny program that restarts the tablet into Android or the rescue system |

## The FM radio app

`system/priv-app/FMRadio/FMRadio.apk` is LineageOS's own app ([source](https://github.com/LineageOS/android_packages_apps_FMRadio), Apache 2.0). LineageOS 15.1 for the OnePlus One doesn't have it, because that phone has no radio. This copy comes unchanged from the official LineageOS 15.1 for the Moto Z2 Play (`albus`, nightly of 25 November 2018). That file's LineageOS signature was checked, and the app is signed with the same key as the system here, which it needs. SHA-256: `a853b44e97db196584afaea88b4bba751dd24475a4b110d2a0098c9ecc261a3a`
