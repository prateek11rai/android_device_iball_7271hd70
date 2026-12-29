# What works

One row per part of the tablet, following LineageOS's [list of what a device must support](https://github.com/LineageOS/charter/blob/main/device-support-requirements.md). Last changed on 29 December 2026, LineageOS installed on the tablet's own storage.

- **Works**: seen working on the tablet, by hand or by a test that measures the result.
- **Runs**: the driver starts and answers on the tablet, but the result was not checked.
- **Built**: in the build, not tried.
- **Open**: not done yet. The last column says what is missing.

The goal is that every row says "Works", for the full build.

Both builds have run the whole test bed with the kernel named in `kernel/COMMIT`, on 28 December 2026.

| Part | State | How it was checked, or what is missing |
|---|---|---|
| Start-up | Works | Home screen 65 seconds after `adb reboot`, 148 seconds the very first time |
| Start-up pictures | Works | `install/logo.py` puts LineageOS's logo and battery where iBall's were. Read from the screen's memory right after the start-up program: upright and centred. The "unplug the charger" warning is still the original one; it wasn't seen on the screen |
| Charging while switched off | Works | LineageOS's battery, read from the screen's memory 40 seconds after `reboot -p` with the cable in. A simulated press of the power key starts Android. Nobody has pressed the real one there yet |
| Installing, updating | Works | `install/install.py`: first installation, and an update that kept a file. Going on after a first installation that was cut short works on a simulated tablet (`tests/unit/`), and was never needed on the real one |
| Rescue system | Works | Reached from LineageOS over USB. The fallback after 10 minutes without a start was not forced with this version |
| Back to Android 4.2 | Works | `install/restore.py`, twice. Apps and settings have to start empty, and USB debugging has to be turned on by hand afterwards |
| Screen, backlight | Works | Colours checked by eye; registers and delays equal the stock driver's. There is no light sensor, so brightness is set by hand. At the highest setting the driver lights the panel all the time (1023 of 1023), and power use rises with the level |
| Graphics | Works | Mali-400 draws Android's screens at 60 pictures a second. While scrolling in the settings, about 2 in 100 come late (`tests/tablet/speed.py`). **Up to v0.1.5 the whole tablet froze when the system bar crashed**, and only a restart helped: MediaTek's display library kept the last picture's memory. `check.py system` ends the bar on purpose, and the picture goes on |
| Quick settings | Works | In the small build its edit screen opens, a switch was dragged in, and Data Saver, Ambient display, Caffeine, Heads up, Reading mode and Sync react to taps. In the full build the edit screen opens, too. Reading mode turns the whole screen grey (colour 14 to 0 in a recording). **Up to v0.1.5 the pencil that opens the edit screen crashed the system bar**, in both builds |
| Night Light (warm colours) | Works | Android's own, through the graphics chip: in a recording of the screen, blue falls from 177 to 82 of 255. LineageOS's LiveDisplay needs the other phone's display driver and is left out |
| Touch | Works | Recorded swipes of a real finger in all four directions, tablet upright; typing and menus work |
| Motion sensor, rotation | Works | Same values as the stock system lying flat; the direction was confirmed by hand. The lock screen turns too, and with automatic turning off it keeps the chosen direction (`check.py lock`): LineageOS has that off for phones, `lockscreen.rot_override` in `build.prop` turns it on. **Up to v0.1.6** it opened wide with automatic turning off. The start-up pictures and the first moments of a start are always wide, because the screen is built in that way and nothing reads the sensor yet |
| Power key | Works | By hand |
| Volume keys | Works in software | Pulling either key's pin low arrives as the right key, 3 of 3 times each. On the test tablet the buttons themselves are worn out: 0 of 10 presses arrive in stock Android 4.2 too, and sampling the pins every 0.1 ms sees no contact |
| Speaker, microphone | Works | `tests/tablet/check.py sound`: the microphone hears the tone while it plays, and 100 Hz comes back 40,000 times weaker than 1 kHz, as from a small speaker |
| Vibration | Works | The motion sensor's readings spread 60 times wider while the motor runs |
| Headphones | Runs | The detection driver runs; nobody has plugged any in |
| Battery level, charging | Runs | Voltage, currents and tables equal iBall's (`compare_drivers.py`). On the tablet it took 470 mA over USB, and the level began to correct itself. Not tried yet: a full charge and a wall charger. **Up to v0.1.6 the level can be far too high after a long sleep:** nothing counted what a sleep uses, and the tablet once showed 37 % when it was empty. The kernel now measures the rested battery after half an hour of sleep and lowers the level at once; this has run on the tablet, but no long sleep has proven it yet. While charging it stays at 99 % until the charge has ended; up to v0.1.6 it said 100 % at about 92 %. **Versions up to v0.1.3 charge the battery too high:** to 4.35 V instead of 4.20 V, and with 1100 mA from a USB port instead of 500, because the base phone's battery settings were still in the kernel |
| Internal storage | Works | About 21 MB/s, the limit of this chip: it has no faster mode than the 52 MHz, 8 lines it runs at |
| Files shared between apps | Works | `check.py shared` creates, overwrites, extends, renames and removes one, and Mihon writes its backup. **Up to v0.1.4 a file there could be created but not overwritten** ("Invalid argument"), so apps could fail to save |
| Swap in memory (zram) | Works | 512 MB |
| SD card | Built | The controller starts; no card was in the slot |
| USB: adb | Works | The connection to the computer drops now and then, cause unknown |
| USB: files (MTP) | Runs | The computer sees the interface; no file was copied |
| USB host (OTG) | Built | The driver sees the cable's ID pin. Needs an OTG cable and a USB stick |
| Wi-Fi | Works | Joined a WPA network on 2.4 GHz: 65 Mbit/s link, 20 to 28 Mbit/s downloads, no lost packets. Not seen on 5 GHz |
| Bluetooth | Runs | Turns off and on in 2 to 9 seconds, as "iBall Slide"; pairing was not tried |
| GPS | Runs | `tests/tablet/check.py gps`: the receiver answers every second, and Android starts and stops it for an app. A position needs a view of the sky |
| Sleep | Works | It slept 2 minutes 40 seconds without the cable and woke at once with the power key; `check.py deep` does a short sleep over USB, and six in a row left files intact. It uses more than it should: about 62 % of the battery in 19 hours, estimated from the voltage, although the processor was asleep for more than 99 % of that time. Screen supply, HDMI part, Wi-Fi and phone chip aren't the reason: switching each off changed nothing. The touch chip and the kernel's sleep program are ruled out by comparing with iBall's. So switch the tablet off overnight. **Without a cable, versions up to v0.1.3 restart a few seconds after the screen goes off:** the kernel cut the storage's power and couldn't wake it |
| Video playback | Works | The chip decodes H.264, MPEG-4 and H.263. Eight clips from 352x288 to 1920x1080 in the gallery: right picture in the overlay's and the GPU's path, no picture dropped up to 1280x720, 8 % dropped at 1920x1080 with 30 a second. `tests/tablet/programs/video.c`: 1280x720 at 78 pictures a second (software: 32), brightness equal to the software decoder's. Other formats, such as VP8, run in software |
| Video recording, screen recording | Works | The chip encodes H.264: 1280x720 at 40 pictures a second. The files decode without an error. It only takes widths that are multiples of 16 and refuses others; `screenrecord` then uses 720x1280 |
| FM radio | Runs | `tests/tablet/check.py fm`: the chip tunes to all 206 channels, and Android records the noise of an empty one. LineageOS's FM app opens and asks for headphones, which are the antenna. No station was heard yet: nobody has plugged any in |
| Compass | Runs | S62x, two axes. Android gets its readings and works out a direction; hard-iron offsets are learned while the tablet turns (`rom/libsensors/compass.h`, checked with simulated turns only). Whether north is north needs one real turn next to another compass |
| Cameras: preview, photos | Works | GC2035 at the back (1600x1200), GC0329 at the front (640x480). Seen in lamplight: upright, sharp, true colours, saved the way up they were taken. Tried with the tablet upright; wide and lying flat only with a simulated motion sensor |
| Camera app | Works | It was made for phones: here its shutter button lay under the navigation bar and the picture had stripes at the sides. [`rom/camera_app.py`](../rom/camera_app.py) fits it to this screen while building. The picture now has the full width, photos and video |
| Cameras: video | Works | With sound, from both cameras, encoded by the chip, at most 1280x720 at the back and 640x480 at the front. The back camera gives 8 pictures a second in lamplight, because it exposes that long; daylight was not tried |
| Camera light, flash | Works | Forced and automatic flash light up the photo; the back camera sees the light. Automatic: fires while the chip is at its gain limits, stays off below them (checked by lowering its brightness target, the room was too dark for a bright scene) |
| Cameras: other chips | Built | Some tablets of this model have an OV5648 or SP2529. Pins and supplies equal the stock kernel's; the OV5648 has another chip's picture tuning |
| 3G: modem, SIM, signal | Works | Starts with Android. The SIM is read, the signal level follows, Settings finds three networks in 18 seconds, airplane mode turns the radio off and on; with this SIM the signal is back after a minute. Open: once, after airplane mode was switched twice within seconds, the modem never answered the command to turn on, and the phone service waited for it until a restart. Joining was not seen: the operator refuses the test SIM as unknown (cause 2), so it is no longer active, and Android shows "emergency calls only" |
| 3G: calls, SMS | Built | The library passes them on; nobody has tried. The voice path to speaker and microphone is not set up |
| 3G: mobile data | Built, simulated only | The commands and their order are those of the phone library in the tablet's own Android 4.2. `tests/tablet/check.py data` plays the modem to the real library on the tablet: connecting, address and name servers, the kernel's network interface, ending, a refusal by the network and a cut all come out right. **No real network has been tried**: that needs an active SIM. IPv4 only |
| SELinux enforcing | Works | Both builds start with it blocking, and the test bed passes. Own labels for this chip's devices and own domains for the added services: [`rom/sepolicy/`](../rom/sepolicy). GPS was started and stopped through Android, the modem reaches the network. What is still refused is not needed: a TCP port that the GPS program wants to open, the video chip's device for the modem's starter, and the kernel's log for ordinary programs. The rescue system runs without it |
| Encryption | Open | Not tried |
| Browser | Works | LineageOS's engine 138 of July 2025, the last one for Android 8, instead of 69. A test page over USB used today's features without a fault. Wikipedia, GitHub and Mozilla load over Wi-Fi and look right |
| Browser: logins for other apps, private addresses | Works | LineageOS's browser showed an error page when a login wanted to return to the app that had asked for it, and it sent the address of every opened page to the search engine for suggestions. [`rom/browser_app.py`](../rom/browser_app.py) corrects both. Tried on the tablet with the small build and a test server, before and after: a login's last redirect now opens the app (Mihon), ordinary redirects stay in the browser, no request goes to the search engine when a page opens, and typed words still get suggestions. The search engine can still get a page's title |

Settings has no switches for what this tablet doesn't have: Home and Menu keys, button and notification lights, double-tap to wake, a light or proximity sensor. All 104 pages of the full build's settings and all its apps were opened once; only the hidden page for NFC crashes, which nothing leads to.

LineageOS's own apps are all in, except: Updater (it would offer the other phone's system), the setup assistant, NFC, and Email, whose tablet screen crashes in this build because a picture is missing.

Android only claims features that are at least at "Runs", see (`rom/system/vendor/etc/permissions/tablet_core_hardware.xml`).

Photo sizes are limited to what each chip really has (`rom/libcamadapter`). MediaTek's files offer up to 8 MP and enlarge the picture.
