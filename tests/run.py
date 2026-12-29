#!/usr/bin/env python3
"""Every test of this repository, from one place.

  run.py                    all that needs no tablet and no build: sources, installer, privacy, and the finished images if there are any (15 s)
  run.py quick              before a commit: the sources, and what is about to be committed (2 s)
  run.py kernel             builds the kernel and compares its drivers with iBall's (half a minute, needs the Linux VM)
  run.py tablet [WORD...]   the hardware of the connected tablet, whatever build of this port it runs (2 minutes, or only checks with these words)
  run.py release VERSION    the packages in local/release/VERSION, before they are uploaded
  run.py selftest           puts faults in on purpose and sees that the tests find them; after a change to a test

Prints one line for each part that passes, and everything for one that doesn't. -v prints everything.
"""
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
IMAGES = [ROOT / "local/images" / build / "system.img" for build in ("full", "slim")]
PYTHON = [sys.executable, "-B"]

Part = tuple[str, list[str]]


def script(name: str, *args: str) -> list[str]:
    return [*PYTHON, str(HERE / name), *args]


def released(but: str = "") -> str:
    """The newest release whose packages are here."""
    found = [folder.name for folder in (ROOT / "local/release").glob("v*") if folder.name != but and any(folder.glob("*-slim-*.zip"))]
    return max(found, key=lambda name: [int(n) for n in re.findall(r"\d+", name)], default="")


def since(but: str = "") -> list[str]:
    last = released(but)
    return ["--since", last] if last else []


def images() -> list[Part]:
    if not all(image.exists() for image in IMAGES):
        print("SKIP  images: build both first, sh rom/build.sh and sh rom/build.sh --slim")
        return []
    built = min(image.stat().st_mtime for image in IMAGES)
    names = subprocess.run(["git", "ls-files", "-z", "rom/system", "rom/slim", "rom/ramdisk", "rom/rescue", "rom/sepolicy", "vendor"],
                           cwd=ROOT, check=True, capture_output=True, text=True).stdout.split("\0")
    newer = [name for name in names if name and (ROOT / name).is_file() and (ROOT / name).stat().st_mtime > built]
    if newer:
        print(f"NOTE  images: built before the last change to {newer[0]}, so they don't have it yet")
    return [("images", script("images.py", *since()))]


def parts(what: str, args: list[str]) -> list[Part]:
    if what == "all":
        return [("sources", script("sources.py")), ("installer", script("unit/run.py")), ("privacy", script("privacy.py")), *images()]
    if what == "quick":
        return [("sources", script("sources.py")), ("privacy", script("privacy.py", "--staged"))]
    if what == "kernel":
        return [("kernel", ["sh", str(ROOT / "kernel/build/check.sh")])]
    if what == "release":
        folder = ROOT / "local/release" / args[0]
        packages = sorted(str(path) for path in (*folder.iterdir(), *folder.glob("kernel/*")) if path.is_file() and not path.name.startswith("."))
        return [("sources", script("sources.py")), ("installer", script("unit/run.py")), ("privacy", script("privacy.py", *packages)), ("kernel's list of tests", script("tested.py", "--check")),
                ("images", script("images.py", "--release", *since(args[0])))]
    tests = {"sources": "sources.py", "installer": "unit/run.py", "privacy": "privacy.py", "images": "images.py"}
    return [(name, script(file, "selftest")) for name, file in tests.items()]


def run(part: Part) -> tuple[str, bool, str, float]:
    began = time.monotonic()
    done = subprocess.run(part[1], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return part[0], done.returncode == 0, done.stdout.strip(), time.monotonic() - began


def main(args: list[str]) -> int:
    everything = "-v" in args
    args = [arg for arg in args if arg != "-v"]
    what = args.pop(0) if args else "all"
    if what == "tablet":  # shows its own progress
        return subprocess.run(script("tablet/check.py", *args)).returncode
    if what not in ("all", "quick", "kernel", "release", "selftest") or len(args) != (what == "release"):
        print(__doc__)
        return 2
    good = True
    with ThreadPoolExecutor() as pool:
        for name, passed, text, seconds in pool.map(run, parts(what, args)):
            good &= passed
            last = text.splitlines()[-1] if text else ""
            print(f"{'PASS' if passed else 'FAIL'}  {name} ({seconds:.0f} s)" + (f"\n{text}\n" if everything or not passed else f": {last}"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
