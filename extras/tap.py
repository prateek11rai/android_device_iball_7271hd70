#!/usr/bin/env python3
"""tap.py [TEXT...]: tap the items with these texts one after the other, then list what the tablet shows"""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def shell(command: str) -> str:
    return subprocess.run(["adb", "shell", command], capture_output=True, text=True, timeout=40).stdout


def items() -> list[tuple[str, int, int]]:
    text = shell("uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1; cat /data/local/tmp/ui.xml; rm -f /data/local/tmp/ui.xml")
    found: list[tuple[str, int, int]] = []
    for node in ET.fromstring(text[text.index("<?xml"):].encode()).iter("node"):
        name = node.get("text") or node.get("content-desc") or ""
        x0, y0, x1, y1 = map(int, re.findall(r"\d+", node.get("bounds", "0 0 0 0")))
        if name:
            found.append((name, (x0 + x1) // 2, (y0 + y1) // 2))
    return found


def main() -> int:
    for wanted in sys.argv[1:]:
        hit = next((i for i in items() if i[0].lower() == wanted.lower()), None)
        if not hit:
            print("not on the screen:", wanted)
            break
        shell(f"input tap {hit[1]} {hit[2]}")
        time.sleep(2)
    for name, x, y in items():
        print(f"{x:4} {y:4}  {name[:90]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
