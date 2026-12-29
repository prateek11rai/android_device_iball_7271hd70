# Installing LineageOS

You need:

- **the images and the storage app**, from a [release](https://github.com/prateek11rai/android_device_iball_7271hd70/releases) or [your own build](building.md). The commands below use `local/images/full`, where a build leaves them; with a release, use the folder you unpacked it into;
- **this repository**, for the scripts in `install/`. With a release, take the same version: `git clone --branch VERSION …`;
- **`adb` and Python 3.10 or newer**. On a Mac: `brew install android-platform-tools python` (its own Python is 3.9, too old). Python packages aren't needed;
- the tablet with its original **Android 4.2.2**.

Only a Mac was tried. The scripts use nothing special to it, so Linux should work too; please tell us.

The official 4.4 has another storage layout and doesn't work as a starting point.

Turn on USB debugging: Settings, About tablet, tap Build number 7 times, then Developer options. Keep the tablet charged and leave the cable alone while something is written.

## 1. Back up the whole tablet

```sh
adb install storage.apk
python3 install/backup.py ~/iball-backup
```

This copies all 7.7 GB of storage and changes nothing on it. A stopped run continues where it was. Keep a second copy somewhere else.

**Never publish the backup.** It holds your tablet's IMEI, its calibration and your files. Without it there is no way back, because the official firmware doesn't contain the IMEI and calibration.

Copy important photos and files separately too.

## 2. Install the rescue system

```sh
python3 install/recovery.py local/images/full/rescue.img --backup ~/iball-backup
adb reboot recovery
```

It goes into the recovery slot; Android 4.2 stays as it is. `adb devices` then says `recovery`. The rescue system goes back to Android by itself after 15 minutes without use.

## 3. Install LineageOS

```sh
python3 install/install.py local/images/full --backup ~/iball-backup --check
python3 install/install.py local/images/full --backup ~/iball-backup --replace-android
```

The backup also gives the 3G modem its firmware settings, IMEI and calibration; they exist nowhere else. Wi-Fi, Bluetooth and GPS get their own addresses and calibration from it too; without them Wi-Fi has a new address after every start. With `--signal-only` 3G shows networks and signal, but refuses calls, SMS and mobile data.

The first command only checks. The second one erases Android 4.2, apps and files. Every part is read back after writing. The first start takes about two and a half minutes, later ones about one.

## Updating

```sh
python3 install/install.py local/images/full                 # apps and files stay
python3 install/install.py local/images/full --rescue-only   # only the rescue system
```

This needs USB debugging. It is on when the images were built with your adb key. With a release it is off: turn it on in Settings first, or add `--usb-debugging` when you install, which turns it on for this computer only.

The iBall logo and batteries go too: the installer writes LineageOS's into the area where the tablet keeps them. `restore.py` brings iBall's back. For a logo of your own, replace `install/pictures/logo.png` (8 bits a colour, not interlaced, at most 1024x600) and run `python3 install/logo.py`.

The small and the full system replace each other the same way, without `--wipe`.

## Using it every day

- **A short break:** press the power key, and it sleeps.
- **Overnight or longer:** switch it off. Hold the power key and tap Power off. Asleep it would empty a full battery in about 30 hours, and nothing we found in the kernel explains it. Starting takes about 45 seconds.
- **After a long sleep the battery level may drop at once.** That is the correction: the tablet can't count while it sleeps, so it measures when it wakes.

## Back to Android 4.2

```sh
python3 install/restore.py ~/iball-backup/mmcblk0.img
```

Android 4.2 returns as it was, with your shared files but without apps and settings, like after a factory reset. The rescue system stays in the recovery slot; `--recovery-too` puts the original recovery back as well. USB debugging is off afterwards and has to be turned on by hand.

## When something goes wrong

| What you see | What to do |
|---|---|
| Android doesn't finish starting | Wait 10 minutes. The tablet then restarts into the rescue system by itself, and you can install again |
| The computer doesn't see the tablet | `adb kill-server`, then `local/usbreset`. macOS sometimes misses that it came back. `install.py` does this by itself |
| `install.py` lost the connection | It connects again and repeats the step. If it gave up, start the same command again. From v0.1.7 on this also continues a first installation that was cut short |
| A black screen, and adb works | `adb shell dmesg` and `adb logcat` show why; please send a report |
