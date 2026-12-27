# iBall's original firmware

What iBall made for this tablet, kept so that it doesn't disappear. You don't need it to install LineageOS. The build doesn't need it either: what it compares our drivers with was read from the kernel of Android 4.4 once, and is [kept in the kernel's repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70/tree/android-8.1/tools/iball-7271hd70).

Both versions are in one place, next to the LineageOS file that the build starts from: **[the archive](https://github.com/prateek11rai/android_device_iball_7271hd70/releases/tag/official-firmware-kk-v07)**

| | Android 4.2.2 | Android 4.4 |
|---|---|---|
| What it is | What the tablet came with: V5.0 of 19 March 2014 | iBall's later version: KK V07 of 4 September 2014 |
| File | `iBall_Slide_3G_7271-HD70_V5.0_Android-4.2.2_firmware.zip`, 564 MB | `iBall_Slide_3G_7271-HD70_KK_V07_firmware.zip`, 657 MB |
| SHA-256 | `929e5ac97b6c9e41f369150b1cd378d87efb00068af636d7053c1a14d142e75b` | `0c24496639cda5ec3b9a14754dea80accabfca89e6d70deea8c0dab9319e1c54` |
| Inside | Both bootloaders (`preloader.bin`, `lk.bin`), start-up pictures, `boot.img`, `recovery.img`, `system.img` | iBall's 15 firmware files, unchanged, with both bootloaders (`preloader_iball82_6122.bin`, `lk.bin`) and the file list for MediaTek's tool |
| Where from | Read from one tablet. As far as we know it was never published | [MediaFire](https://www.mediafire.com/file/tpur4jiahp7h5ji/iBall_Slide_3G_7271_HD70_KK_V07_MT6582_V2.11_20140904.zip/file), packed by the site androidmtk.com. No copy from iBall itself was found, so it can't be compared with the original |

**4.2.2:** only the parts that are the same on every tablet. The areas with the IMEI, radio calibration, apps and files are not in it, and it was searched for IMEIs, the tablet's own network addresses and Wi-Fi passwords. Unused space in `system.img` is empty. `SHA256SUMS` lists every file.

**4.4:** the site's download is `iBall_Slide_3G_7271_HD70_KK_V07_MT6582_V2.11_20140904.zip`, 733 MB, SHA-256 `0293624dc332f190954d73bfb134a832a8b42fa3f6270b9873983a61695cb326`. The Windows programs and drivers that it added come from somewhere else and are left out.

## The bootloader

This port doesn't bring one of its own: it starts with the bootloader of Android 4.2.2, and only the pictures it shows are replaced. **Don't write a bootloader without a reason.** A wrong one is the one thing the rescue system can't repair.

## Is it the way back?

**Your own backup is the way back.** `install/backup.py` copies the whole tablet, and `install/restore.py` puts its Android 4.2 back over USB. That has been done here.

These files are the last resort for a tablet without a backup:

- They have no IMEI and no radio calibration. If those areas are damaged, this doesn't repair them.
- **Installing from either was not tried here.** `restore.py` only takes a backup.
- 4.4 uses other partition sizes than 4.2, and our installer only starts from 4.2. It is written with MediaTek's SP Flash Tool on Windows. Never choose "Format" in it: that erases the IMEI and calibration.

iBall, MediaTek and the makers of the apps in it own this firmware. It is under no open licence.
