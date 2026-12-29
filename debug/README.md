# Debug tools

For looking into a problem. You don't need anything here to build, install or test; the tests are in [`tests/`](../tests).

| Script | What it does |
|---|---|
| `denials.py` | Lists what SELinux refused since the start, each as a rule with an example. See [development.md](../docs/development.md#selinux) |
| `tap.py` | Taps things on the screen by their text and lists what is shown |
| `strokes.py` | Lists finger strokes and key presses from a recording |
| `logo.py` | Draws the start-up pictures stored in a backup |
| `mtk_serial.py`, `fastboot_probe.sh` | Look at the bootloader |

## First-start test system (`testboot/`)

Before Android could start, there was no way to see whether a new kernel worked. `testboot` is the smallest system that shows it: it draws colour bars, shows touches and key presses on the screen, sends a report over USB and offers a shell there. Three minutes after the computer goes quiet it restarts into Android. It ran from the recovery slot while Android 4.2 was still installed.

It is kept for the next person who changes the screen driver, or ports a similar tablet.

| File | What it does |
|---|---|
| `init`, `paint.c`, `build_paint.sh` | The system itself, and the program that draws |
| `try.sh`, `boot_test.py`, `lastlog.sh` | Pack it, start it, collect the log. They need Android 4.2 on the tablet |
| `sh.py`, `serial_cmd.py` | Run a command on it over USB serial |
| `regs.py`, `blink.py`, `blpower.py` | Read display registers, test the backlight |
