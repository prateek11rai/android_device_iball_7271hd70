# Test bed and debug tools

You don't need anything here to build or install.

## Test bed

One command checks the hardware of a tablet that runs this port, over USB, in about two minutes:

```sh
python3 debug/check.py
```

It needs Python 3.10 or newer and `adb`, nothing else: the test programs in `bin/` are ready to run. Checks that share a piece of hardware run one after the other, the others at the same time. Each one measures something and has a time limit, so a hanging driver shows up as a failure instead of stopping the run.

| Belongs to | Checks |
|---|---|
| **The chip** (MT6582, MT8312): should also pass on other devices with it | H.264, MPEG-4 and H.263 decoder, compared with the software decoder picture by picture; H.264 encoder; screen recording; speaker and microphone; FM, Wi-Fi, Bluetooth, GPS and 3G; processor, graphics, storage, memory, clock, battery; no crash and no kernel error during the run |
| **This tablet** | Camera chips, video from the back camera, motion sensor and vibration, compass, input drivers, memory card, headphone socket, screen and backlight |

| Command | What it does |
|---|---|
| `check.py video radio` | Only checks with these words in their name |
| `check.py --group chip` | Only the chip's |
| `check.py --one-at-a-time` | Nothing in parallel. Slower, for exact speeds |
| `check.py --report result.md` | Also writes the table, for an issue or a pull request. `.json` for programs |
| `check.py --list` | Every check and what it does |

✅ `PASS` was measured, ❌ `FAIL` was not as expected, ⚪ `SKIP` says what is missing, for example a memory card. It sends no SMS, makes no calls and uses no mobile data. It records four seconds with the **back camera** and deletes the file. Reports hold no network names, numbers or addresses.

A pass here is not everything. The last lines of the output name what needs a person: a finger on the screen, a station on the radio, a satellite in the sky.

**Another device with this chip:** start with `--group chip`. The programs use MediaTek's usual names (`OMX.MTK.VIDEO…`, `/dev/fm`, `gps.default.so`), and need Android 8.1 with `adb root`. A new check is one small function in `check.py`: it returns what it measured, or raises `AssertionError`.

## Speed test

`python3 debug/speed.py --restart` measures the start, memory, how fast apps open and how smoothly the settings scroll. Compare two builds with it, not two tablets.

## The programs behind it (`tests/`)

| Program | What it does |
|---|---|
| `video.c` | Decodes a clip or encodes made-up pictures as fast as the chip can; prints speed and brightness |
| `sound.c` | Plays a tone and records it at the same time |
| `fm.c` | Tunes to every channel, or records one |
| `ril_data.c` | Plays the modem for the phone library, to test mobile data without a SIM |
| `gps.c`, `sensors.c` | Open the chip's libraries the way Android does and print what comes |
| `i2c_scan.c` | Lists what answers on the chip's I2C buses. Needs a kernel with `CONFIG_I2C_CHARDEV=y` |
| `compass_sim.c` | Runs on the computer: the compass's learning with made-up turns |
| `turn_test.sh` | Runs on the tablet: simulates turning it and checks picture, taps and scrolling |
| `tap.py` | Taps things on the screen by their text and lists what is shown |
| `strokes.py` | Lists finger strokes and key presses from a recording |

`build.sh` compiles them into `bin/` (clang here, linker in the VM of [building.md](../docs/building.md)). The clips in `clips/` are test patterns made with ffmpeg.

## Pictures for a release (`screenshots.py`)

`python3 debug/screenshots.py full` or `slim` takes the pictures of the running build into `docs/img/screens/`, with made-up values in the status bar. It takes a minute, needs Wi-Fi for the browser, and puts the settings back.

## Refusals (`denials.py`)

`python3 debug/denials.py` lists what SELinux refused since the start, each as a rule with an example. See [docs/development.md](../docs/development.md#selinux).

## First-start test system (`testboot/`)

Before Android could start, there was no way to see whether a new kernel worked. `testboot` is the smallest system that shows it: it draws colour bars, shows touches and key presses on the screen, sends a report over USB and offers a shell there. Three minutes after the computer goes quiet it restarts into Android. It ran from the recovery slot while Android 4.2 was still installed.

It is kept for the next person who changes the screen driver, or ports a similar tablet.

| File | What it does |
|---|---|
| `init`, `paint.c`, `build_paint.sh` | The system itself, and the program that draws |
| `try.sh`, `boot_test.py`, `lastlog.sh` | Pack it, start it, collect the log. They need Android 4.2 on the tablet |
| `sh.py`, `serial_cmd.py` | Run a command on it over USB serial |
| `regs.py`, `blink.py`, `blpower.py` | Read display registers, test the backlight |

## Stock software

| Script | What it does |
|---|---|
| `logo.py` | Draws the start-up pictures stored in a backup |
| `mtk_serial.py`, `fastboot_probe.sh` | Look at the bootloader |
