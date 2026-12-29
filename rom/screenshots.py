#!/usr/bin/env python3
"""Pictures of the running system for the front page and a release: BUILD-NAME.png in docs/img/screens/.

  screenshots.py full|slim

The status bar shows made-up values (Android's demo mode), and what is changed for a picture is put back.
Look at every picture before you commit it: no names of networks, accounts or files, no notices.
"""
import subprocess
import sys
import time
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs/img/screens"
DEMO = "am broadcast -a com.android.systemui.demo -e command"
PAGE = "https://en.wikipedia.org/wiki/Tablet_computer#History"
UPRIGHT, WIDE = 3, 0
# Name, how it is held, and how to get there from the home screen
SCREENS = (
    ("home", UPRIGHT, ""),
    ("apps", UPRIGHT, "input swipe 300 850 300 150 300"),
    ("settings", UPRIGHT, "am start -n com.android.settings/.Settings"),
    ("browser", UPRIGHT, f"am start -n org.lineageos.jelly/.MainActivity -d {PAGE}; sleep 9"),
    ("home-wide", WIDE, ""),
)


def shell(command: str) -> str:
    return subprocess.run(["adb", "shell", command], capture_output=True, check=True, text=True, timeout=60).stdout.strip()


def main() -> int:
    if sys.argv[1:] not in (["full"], ["slim"]):
        raise SystemExit(__doc__)
    OUT.mkdir(parents=True, exist_ok=True)
    auto, turned = (shell(f"settings get system {name}") for name in ("accelerometer_rotation", "user_rotation"))
    shell("input keyevent WAKEUP; wm dismiss-keyguard; settings put global sysui_demo_allowed 1; settings put system accelerometer_rotation 0")
    try:
        for part in ("enter", "clock -e hhmm 1000", "battery -e level 100 -e plugged false", "notifications -e visible false",
                     "network -e wifi show -e level 4 -e fully true", "network -e airplane show"):
            shell(f"{DEMO} {part}")
        for name, turn, way in SCREENS:
            shell(f"input keyevent HOME; settings put system user_rotation {turn}; sleep 2; {way}")
            time.sleep(3)
            picture = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, check=True, timeout=60).stdout
            (OUT / f"{sys.argv[1]}-{name}.png").write_bytes(picture)
            print(f"{sys.argv[1]}-{name}.png  {len(picture) >> 10} KB")
    finally:
        shell(f"{DEMO} exit; settings put global sysui_demo_allowed 0; input keyevent HOME")
        shell(f"settings put system user_rotation {turned if turned.isdigit() else 0}; settings put system accelerometer_rotation {auto}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
