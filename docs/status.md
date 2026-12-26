# What works

One row per part of the tablet, following LineageOS's [list of what a device must support](https://github.com/LineageOS/charter/blob/main/device-support-requirements.md). Last changed on 26 December 2026, LineageOS installed on the tablet's own storage.

- **Works**: seen working on the tablet, by hand or by a test that measures the result.
- **Runs**: the driver starts and answers on the tablet, but the result was not checked.
- **Built**: in the build, not tried.
- **Open**: not done yet. The last column says what is missing.

The goal is that every row says "Works", also for parts that a reader doesn't need.

| Part | State | How it was checked, or what is missing |
|---|---|---|
| Start-up | Works | Home screen 65 seconds after `adb reboot`, 148 seconds the very first time |
| Installing, updating | Works | `install/install.py`: first installation, and an update that kept a file |
| Rescue system | Works | Reached from LineageOS over USB. The fallback after 10 minutes without a start was not forced with this version |
| Back to Android 4.2 | Works | `install/restore.py`, twice. Apps and settings have to start empty, and USB debugging has to be turned on by hand afterwards |
| Screen, backlight | Works | Colours checked by eye; registers and delays equal the stock driver's |
| Graphics | Works | Mali-400 draws Android's screens |
| Touch | Works | Recorded swipes of a real finger in all four directions, tablet upright; typing and menus work |
| Motion sensor, rotation | Works | Same values as the stock system lying flat; the direction was confirmed by hand |
| Power key | Works | By hand |
| Volume keys | Works in software | Pulling either key's pin low arrives as the right key, 3 of 3 times each. On the test tablet the buttons themselves are worn out: 0 of 10 presses arrive in stock Android 4.2 too, and sampling the pins every 0.1 ms sees no contact |
| Speaker, microphone | Works | `debug/tests/sound.c`: the microphone hears the tone while it plays, and 100 Hz comes back 40,000 times weaker than 1 kHz, as from a small speaker |
| Vibration | Works | The motion sensor's readings spread 60 times wider while the motor runs |
| Headphones | Runs | The detection driver runs; nobody has plugged any in |
| Battery level, charging | Works | Level, voltage and temperature are plausible |
| Internal storage | Works | About 21 MB/s, the limit of this chip: it has no faster mode than the 52 MHz, 8 lines it runs at |
| Swap in memory (zram) | Works | 512 MB |
| SD card | Built | The controller starts; no card was in the slot |
| USB: adb | Works | The connection to the computer drops now and then, cause unknown |
| USB: files (MTP) | Runs | The computer sees the interface; no file was copied |
| USB host (OTG) | Built | The driver sees the cable's ID pin. Needs an OTG cable and a USB stick |
| Wi-Fi | Works | Joined a WPA network on 2.4 GHz: 65 Mbit/s link, 20 to 28 Mbit/s downloads, no lost packets. Not seen on 5 GHz |
| Bluetooth | Runs | Turns off and on; pairing was not tried |
| GPS | Runs | `debug/tests/gps.c`: the receiver answers every second. A position needs a view of the sky |
| Sleep | Runs | The screen goes off and on with the power key's event. Power use in deep sleep was not measured |
| Video | Works in software | The chip's own decoder needs 14 functions from MediaTek's changed Android (`libgui_ext`, `libmmprofile`, `libmhalImageCodec`) |
| FM radio | Open | Driver and library are there; LineageOS 15.1 for this base has no FM app |
| Compass | Open | S62x. The base kernel has a driver, but it needs a closed helper program (`s62xd`) that exists only for Android 4.2 |
| Cameras | Open | OV5648, SP2529, and GC0329 or GC2035. The kernel already has source for all but the SP2529, which another MT6582 kernel publishes. Missing: this tablet's power pins, and connecting MediaTek's camera library to Android |
| 3G, calls | Open | Tried by hand, not in the build yet: the modem starts, reads the SIM, finds the networks and joins one on 3G. Missing: starting it with Android, and the library that connects it to Android's phone service. See [hardware.md](hardware.md#modem) |
| SELinux enforcing | Open | Runs permissive. The added services have no policy of their own |
| Encryption | Open | Not tried |

Android only claims features that are at least at "Runs", so apps don't offer a camera or a compass that isn't there (`rom/system/vendor/etc/permissions/tablet_core_hardware.xml`).
