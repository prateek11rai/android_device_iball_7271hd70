# Make it yours

For people and coding agents who build their own version. Everything here can be changed without touching a driver, and most of it also in Settings on the finished tablet.

Change it, then `sh rom/build.sh --try`, with `--slim` for the small build.

**A tablet that is set up keeps its own choices.** What the table lists under `defaults.sh` and `slim.sh` is set once, on the first start, so `--try` sends the new file and nothing changes. To see it work, run both again. This **resets the settings in the table**, so ask first if the tablet belongs to somebody:

```sh
adb root
adb shell 'rm -f /data/misc/iball/slim /data/misc/iball/defaults; sh /system/etc/iball/defaults.sh'
adb shell settings get system screen_off_timeout     # read back what you changed; for the others see the script
```

## What is set, and where

| Setting | Full | Small | Where |
|---|---|---|---|
| Anonymous statistics to LineageOS | Off | Off | `stats_collection` in `defaults.sh`: 1 is on. LineageOS has it on and asks in its setup assistant, which isn't included here, so nobody would be asked |
| Security notices from LineageOS's Trust | On | Off | `trust_warnings` in `slim.sh`: 0 none, 3 all |
| Turning the picture | All four ways; the lock screen always turns with the rest | Same | `accelerometer_rotation_angles` in `defaults.sh`, `lockscreen.rot_override` in `rom/system/build.prop` |
| Switches for hardware that isn't here: Home and Menu buttons, button and notification lights, double-tap to wake, automatic brightness | Hidden | Hidden | `SETTINGS` in `rom/assemble.py` |
| Time zone until Wi-Fi or you say otherwise | India | India | `persist.sys.timezone` in `rom/system/build.prop` |
| Colours | LineageOS's | Dark | `berry_global_style` in `slim.sh`: 3 is dark |
| Warm colours in the evening | Android's Night Light, off until you turn it on | Same, with a switch under the clock | `config_setColorTransformAccelerated` in `rom/assemble.py` |
| Wallpaper | LineageOS's | A road at night | `make_slim` in `rom/assemble.py` |
| Bottom row of the home screen | LineageOS's | Seven apps | `APPS` in `rom/home_screen.py` |
| First page of the home screen | LineageOS's | The calculator. Keep one app there: with an empty page the launcher ignores long presses after the tablet is turned | `FIRST_PAGE` in `rom/home_screen.py` |
| Ringing, clicks | LineageOS's | Vibrates, no clicks | "quiet" in `slim.sh` |
| Airplane mode at the first start | Off | On, with Wi-Fi | `airplane_mode_*` in `slim.sh` |
| Screen goes dark after | LineageOS's | 5 minutes | `screen_off_timeout` in `slim.sh`, in thousandths of a second |
| Battery saver starts at | LineageOS's | 15 % | `low_power_trigger_level` in `slim.sh` |
| Animations | Normal | Half as long | "faster" in `slim.sh` |
| Location | Can be used | Off and locked | "no location" in `slim.sh`; its parts are in `remove.txt` |
| Hotspot, more than one user | Yes | No | `rom/slim/build.prop` |
| Apps and features left out | See [status](status.md) | [The list](../rom/slim/remove.txt) | `REMOVE` in `rom/assemble.py`; `rom/slim/remove.txt` |

`defaults.sh` is [`rom/system/etc/iball/defaults.sh`](../rom/system/etc/iball/defaults.sh), for both builds. `slim.sh` is [`rom/slim/system/etc/iball/slim.sh`](../rom/slim/system/etc/iball/slim.sh), only for the small one.

## Good to know

- **To leave out more,** add a line to `rom/slim/remove.txt`. The build stops when a name isn't there. Removing an app is safe when nothing else needs it; after removing a feature or a service, check that Android still starts.
- **To add a file,** put it under `rom/system/` (both) or `rom/slim/system/` (small), in the place it should have in `/system`. A service also needs [SELinux rules](development.md#selinux).
- **The device files, the kernel and `vendor/` are not a matter of taste.** [hardware.md](hardware.md) says why they are as they are.
