# The official iBall firmware

What iBall published for this tablet, kept so that it doesn't disappear. You don't need it to install LineageOS. The build reads the stock kernel in it, to compare our drivers with the original ones.

| | |
|---|---|
| What it is | iBall's Android 4.4 for the Slide 3G 7271-HD70, version KK V07 of 4 September 2014 |
| The download we use | `iBall_Slide_3G_7271_HD70_KK_V07_MT6582_V2.11_20140904.zip`, 733 MB, SHA-256 `0293624dc332f190954d73bfb134a832a8b42fa3f6270b9873983a61695cb326` |
| Where from | [MediaFire](https://www.mediafire.com/file/tpur4jiahp7h5ji/iBall_Slide_3G_7271_HD70_KK_V07_MT6582_V2.11_20140904.zip/file), packed by the site androidmtk.com. No copy from iBall itself was found, so it can't be compared with the original |
| Archive here | [Official iBall firmware (archive)](https://github.com/prateek11rai/android_device_iball_7271hd70/releases/tag/official-firmware-kk-v07), 657 MB, SHA-256 `0c24496639cda5ec3b9a14754dea80accabfca89e6d70deea8c0dab9319e1c54`. Only iBall's 15 firmware files, unchanged. The Windows programs and drivers that the site added come from somewhere else and are left out |

Every release of this port will link to this page.

## Is it the way back?

**Your own backup is the way back.** `install/backup.py` copies the whole tablet, and `install/restore.py` puts its Android 4.2 back over USB. That has been done here.

This firmware is the last resort for a tablet without a backup:

- It has no IMEI and no radio calibration. If those areas are damaged, this doesn't repair them.
- It uses other partition sizes than Android 4.2, and our installer only starts from 4.2.
- It is written with MediaTek's SP Flash Tool on Windows. **That was not tried here.** Never choose "Format" in it: that erases the IMEI and calibration.

The Android 4.2 that this tablet came with was, as far as we know, never published. It exists only in backups.

iBall and MediaTek own this firmware. It is under no open licence.
