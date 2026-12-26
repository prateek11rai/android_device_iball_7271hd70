# Debug

Tools from getting Android to start, and tests for the hardware. You don't need them to build or install. They are rougher than the rest and expect the working files in `local/`.

## Hardware tests (`tests/`)

| Script | What it does |
|---|---|
| `sound.c`, `gps.c`, `cameras.c` | Test speaker, microphone and GPS, and ask which camera chips are there, without anyone at the tablet |
| `vm-program.sh` | Links such a program, in the Linux VM |
| `turn_test.sh` | Runs on the tablet: simulates turning it and checks picture, taps and scrolling |
| `tap.py` | Taps things on the screen by their text and lists what is shown |
| `strokes.py` | Lists finger strokes and key presses from a recording |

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
