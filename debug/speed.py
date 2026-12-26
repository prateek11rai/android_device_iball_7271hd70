#!/usr/bin/env python3
"""Speed test: how fast the tablet feels, in numbers, to compare two builds or settings.

  speed.py              the running system, about a minute
  speed.py --restart    restart first: also measures the start and the memory of a fresh system
  speed.py --json FILE  also write the numbers

Apps start "cold", as after a restart, and then in turns, which shows whether Android still has room for them.
"""
import argparse
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

APPS = {"Settings": "com.android.settings/.Settings", "Files": "com.android.documentsui/.files.FilesActivity",
        "Browser": "org.lineageos.jelly/.MainActivity"}
USB_RESET = Path(__file__).resolve().parent.parent / "local/usbreset"


def shell(command: str, seconds: int = 60) -> str:
    done = subprocess.run(["adb", "shell", command], capture_output=True, stdin=subprocess.DEVNULL, timeout=seconds)
    return done.stdout.decode(errors="replace").replace("\r", "")


def number(pattern: str, text: str) -> float:
    found = re.search(pattern, text, re.M)
    if not found:
        raise SystemExit(f"nothing to read in: {text[-200:]}")
    return float(found.group(1).replace(",", ""))


def answers() -> None:
    """Wait until Android runs. A Mac can miss the tablet coming back, after a restart and after `adb root`."""
    for attempt in range(40):
        try:
            if shell("getprop sys.boot_completed", 5).strip() == "1":
                return
        except subprocess.TimeoutExpired:
            pass
        if attempt % 6 == 5 and USB_RESET.exists():
            subprocess.run(["adb", "kill-server"], timeout=10)
            subprocess.run([USB_RESET], capture_output=True, timeout=10)
        time.sleep(2)
    raise SystemExit("the tablet didn't come back")


def restart() -> None:
    subprocess.run(["adb", "reboot"], check=True, timeout=30)
    time.sleep(45)
    answers()
    subprocess.run(["adb", "root"], capture_output=True, timeout=30)
    time.sleep(3)
    answers()


def start(app: str, cold: bool = False) -> int | None:
    """Cold, or from the home screen. `am start -W` waits forever when it has nothing to draw."""
    before = f"am force-stop {app.split('/')[0]}" if cold else "input keyevent HOME"
    found = re.search(r"TotalTime: (\d+)", shell(f"{before}; sleep 1; timeout 4 am start -W -n {app}"))
    return int(found.group(1)) if found else None


def middle(times: list[int | None]) -> float:
    known = [value for value in times if value is not None]
    if not known:
        raise SystemExit("an app didn't open")
    return statistics.median(known)


def jank() -> tuple[float, float]:
    """Scroll the settings: share of pictures that came too late, and the time that 9 of 10 pictures stay below."""
    start(APPS["Settings"])
    shell("sleep 1; dumpsys gfxinfo com.android.settings reset > /dev/null; for i in 1 2 3; do "
          "input swipe 500 480 500 120 180; sleep 0.5; input swipe 500 120 500 480 180; sleep 0.5; done")
    text = shell("dumpsys gfxinfo com.android.settings")
    return number(r"Janky frames: \d+ \(([\d.]+)%", text), number(r"90th percentile: (\d+)ms", text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--restart", action="store_true")
    parser.add_argument("--json", type=Path)
    options = parser.parse_args()
    result: dict[str, float] = {}
    if options.restart:
        restart()
        result["start-up, seconds"] = round(number(
            r"boot_progress_enable_screen: (\d+)", shell("logcat -d -b events")) / 1000)
        time.sleep(60)  # until the work after a start is done
    shell("input keyevent WAKEUP; wm dismiss-keyguard; input keyevent HOME")
    memory = shell("dumpsys meminfo")
    result["memory in use, MB"] = round(number(r"Used RAM: +([\d,]+)K", memory) / 1024)
    result["memory free, MB"] = round(number(r"Free RAM: +([\d,]+)K", memory) / 1024)
    result["processes"] = int(shell("ps -A | wc -l"))
    result["apps running"] = int(shell("ps -A -o USER | grep -cE '^(u0_|system|radio|bluetooth)'"))
    for name, app in APPS.items():
        result[f"{name} opens, ms"] = middle([start(app, cold=True) for _ in range(3)])
    turns = [start(app) for _ in range(3) for app in APPS.values()]
    result["switching apps, ms"] = middle(turns[len(APPS):])
    result["late pictures while scrolling, %"], result["9 of 10 pictures within, ms"] = jank()
    shell("input keyevent HOME")
    for name, value in result.items():
        print(f"{name:34} {value:g}")
    if options.json:
        options.json.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
