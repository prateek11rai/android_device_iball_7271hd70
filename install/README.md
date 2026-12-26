# Install

These run on your computer with the tablet connected over USB. [docs/installing.md](../docs/installing.md) has the steps in order.

| Tool | Tablet runs | What it does |
|---|---|---|
| `backup.py` | Android 4.2 | Copies the whole storage to your computer |
| `recovery.py` | Android 4.2 | Writes the rescue system into the recovery slot |
| `install.py` | Rescue system or LineageOS | Installs or updates LineageOS |
| `logo.py` | LineageOS or rescue system | Replaces iBall's start-up and charging pictures with LineageOS's, from `pictures/`. `install.py` does it too |
| `modem.py` | LineageOS | Gives the 3G modem its files from the backup; switches 3G on and off |
| `update.py` | LineageOS | Sends only what changed since the last build, for working on the port |
| `restore.py` | Rescue system | Puts Android 4.2 back from the backup |
| `storage_app/` | Android 4.2 | The app that the first two need, because Android 4.2 gives no root access |
| `usbreset.c` | Any | Makes a Mac find the tablet again after a restart |
| `fastboot_mtk.py` | Bootloader | Talks to this tablet's bootloader, which the usual `fastboot` can't. Not needed for installing |

Every tool reads back what it wrote. None of them writes to the first bootloader or to the areas with the IMEI and calibration, except `restore.py`, which puts back your own copy.

`pictures/` holds two files of LineageOS 15.1, Apache 2.0: the last picture of its start-up animation and the battery of its charging screen.
