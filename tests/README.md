# Tests

Everything starts from one command:

```sh
python3 tests/run.py
```

| Command | What it tests | Needs | Time |
|---|---|---|---|
| `run.py` | The sources, the installer on a simulated tablet, privacy, and the finished images of both builds, if there are any | Python 3.10 | 15 s |
| `run.py quick` | The sources, and what is about to be committed | Python 3.10 | 2 s |
| `run.py kernel` | Builds the kernel, then 18 parts of its drivers next to iBall's: screen, touch, cameras, charging, battery, processor | The Linux VM of [building.md](../docs/building.md) | ½ min |
| `run.py tablet` | All hardware of the connected tablet. `run.py tablet video 3g` only what has these words in its name | A tablet with this port and `adb root`. **No build** | 2½ min |
| `run.py release VERSION` | The packages in `local/release/VERSION`, before they are uploaded | Both packages | 1 min |
| `run.py selftest` | The tests themselves: puts faults in and sees that each is found | Images of both builds | 1 min |

`-v` prints every line. The tablet part tests whatever runs on the tablet, so a downloaded release is enough for it.

## Before a commit and before a push

`sh tests/hooks/install.sh`, once per clone, makes git run `quick` before each commit and `run.py` before each push. If your git already takes its hooks from another place, such as an employer's, the script changes nothing and says so. Then run the two commands by hand.

GitHub runs `run.py` for every pull request too, see [`check.yml`](../.github/workflows/check.yml). It has no images and no tablet, so it says nothing about those.

## What is where

| File | What it does |
|---|---|
| `run.py` | Starts the others |
| `sources.py` | Python, shell scripts, XML and JSON can be read; every link and every path named in a text or script exists; the kernel in `kernel/COMMIT` has been pushed |
| `privacy.py` | Looks for private things: your tablet's numbers, your name, your computer, in the whole history and inside release packages. Run `privacy.py learn` once with the tablet connected, so it knows them. The build and the release stop when it finds one |
| `images.py` | Every file, library, service, link, app and script in the finished images, and that the small build is the full one except for what `rom/slim/` says. With `--since VERSION` it lists what changed since that release, and says whether one build on the tablet covers both |
| `unit/` | The installer, see below |
| `tested.py` | Writes the last whole run on the tablet into the kernel repository's [list of tests](https://github.com/prateek11rai/android_kernel_iball_7271hd70/blob/android-8.1/.github/TESTED.md) |
| `hooks/` | The two git hooks |
| `tablet/check.py` | The test bed, see below. Its programs are in `programs/`, compiled in `bin/`, its videos in `clips/` |
| `tablet/speed.py` | Start, memory, and how fast apps open |
| `tablet/turn_test.sh` | Runs on the tablet: simulates turning it and checks picture, taps and scrolling |

The tests without a tablet can't replace it: nothing imitates its chips, and MediaTek's closed drivers only run on them. But they say when a test there would show nothing new.

## The installer: `unit/`

`install/` writes to the tablet's storage, where a wrong number means a tablet that doesn't start. So these tests run it on a simulated one: `simulated.py` answers in place of `adb`, and what the scripts send to the tablet's shell really runs, on a file that plays the storage. They check the partition tables, where everything ends up, the backup and the way back, and an installation cut short in the middle.

| Command | What it does |
|---|---|
| `python3 tests/unit/run.py` | All of them, several at a time |
| `uv run --python 3.10 tests/unit/run.py` | The same with the oldest Python the README promises. Before a release |
| `python3 tests/unit/run.py selftest` | Breaks the installer in 21 places, one after the other, and sees that a test notices each |

They are written with Python's own `unittest`, so there is nothing to install. A new test is one more method in `test_storage.py` (what is written where) or `test_files.py` (the files the installer makes).

## The test bed: `tablet/check.py`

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

## Speed: `tablet/speed.py`

`python3 tests/tablet/speed.py --restart` measures the start, memory, how fast apps open and how smoothly the settings scroll. Compare two builds with it, not two tablets.

## The programs in `tablet/programs/`

| Program | What it does |
|---|---|
| `video.c` | Decodes a clip or encodes made-up pictures as fast as the chip can; prints speed and brightness |
| `sound.c` | Plays a tone and records it at the same time |
| `fm.c` | Tunes to every channel, or records one |
| `ril_data.c` | Plays the modem for the phone library, to test mobile data without a SIM |
| `gps.c`, `sensors.c` | Open the chip's libraries the way Android does and print what comes |
| `i2c_scan.c` | Lists what answers on the chip's I2C buses. Needs a kernel with `CONFIG_I2C_CHARDEV=y` |
| `compass_sim.c` | Runs on the computer: the compass's learning with made-up turns |

`tablet/build.sh` compiles them into `bin/` (clang here, linker in the VM). The clips are test patterns made with ffmpeg.
