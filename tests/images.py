#!/usr/bin/env python3
"""Check the finished images of both builds, without a tablet.

  images.py [--release] [--since VERSION]
  images.py selftest        put faults into them, in memory, and see that each one is found

Looks into local/images/full and slim: every file, library, start-up service, link, app and script, and whether the small
build is the full one except for what rom/slim/ says. With --since it compares both with local/release/VERSION, lists every
file that changed, and says what still needs a tablet. It can't replace one: drivers only run on the real chip.
"""
import argparse
import gzip
import hashlib
import io
import re
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "rom"), str(ROOT / "install")]
from assemble import LIST, MISSING, undefined  # noqa: E402
from ext4 import Area  # noqa: E402
from make_bootimg import read_kernel, read_ramdisk  # noqa: E402

BUILDS = ("full", "slim")
# Changed on purpose in the small build, by make_slim() and the --slim switches in assemble.py
SLIM_CHANGES = {"build.prop", "media/wallpaper.jpg", "framework/framework-res.apk", "priv-app/Trebuchet/Trebuchet.apk",
                "priv-app/Settings/Settings.apk", "priv-app/SystemUI/SystemUI.apk"}
# Left in LineageOS by the other phone, and used by nothing here
LEFTOVERS = {"vendor/lib/libwpa_qmi_eap_proxy.so", "etc/nfcee_access.xml"}
KEY_FILES = {"adb_keys", "default.prop"}  # differ between your own build and one for other people


def start_files(image: Path) -> dict[str, bytes]:
    """What is in the ramdisk of a boot image: name and content, or the goal of a link."""
    data, at, found = gzip.decompress(read_ramdisk(image)), 0, {}
    while data[at:at + 6] == b"070701":
        field = [int(data[at + 6 + 8 * i:at + 14 + 8 * i], 16) for i in range(13)]
        begin = at + 110
        name = data[begin:begin + field[11] - 1].decode()
        body = begin + field[11] + (-(110 + field[11]) % 4)
        if name == "TRAILER!!!":
            break
        found[name] = data[body:body + field[6]]
        at = body + field[6] + (-field[6] % 4)
    return found


def dropped() -> list[str]:
    """What the small build leaves out."""
    lines = (ROOT / "rom/slim/remove.txt").read_text().splitlines()
    return [name for name in (line.partition("#")[0].strip() for line in lines) if name]


class Build:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.system = Area(folder / "system.img", 0).files(".")
        self.list = parse((folder / "files.txt").read_text())
        self.links = {name: line.split()[4][2:] for name, line in self.list.items() if line.split()[4].startswith("->")}
        self.start = start_files(folder / "boot.img")

    def has(self, path: str) -> bool:
        """Is this path, as Android sees it, there?"""
        for _ in range(8):
            name = re.sub(r"^/vendor/", "/system/vendor/", path)
            if not name.startswith("/system/"):
                return name.lstrip("/") in self.start
            name = name.removeprefix("/system/")
            if name in self.system or any(item.startswith(name + "/") for item in self.system):
                return True
            if name not in self.links:
                return False
            goal = self.links[name]
            path = goal if goal.startswith("/") else f"/system/{Path(name).parent / goal}"
        return False


def parse(text: str) -> dict[str, str]:
    return {line.split(maxsplit=5)[5]: line for line in text.splitlines()}


def files(build: Build) -> str:
    wrong = [name for name, line in build.list.items() if name not in build.links
             and hashlib.md5(build.system.get(name, b"?"), usedforsecurity=False).hexdigest() != line.split()[4]]
    extra = set(build.system) - set(build.list) - {LIST}
    assert not wrong and not extra, f"other content than files.txt says: {', '.join(sorted({*wrong, *extra})[:5])}"
    return f"{len(build.list)} files and links as listed"


def libraries(build: Build) -> str:
    there = {Path(name).name for name in {*build.system, *build.links} if name.endswith(".so")}
    missing, count = [], 0
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "elf"
        for name, data in build.system.items():
            if name not in LEFTOVERS and data[:4] == b"\x7fELF":
                copy.write_bytes(data)
                count += 1
                missing += [f"{name} needs {need}" for need in undefined(copy) if need not in there and need not in MISSING]
    assert not missing, f"{len(missing)}: " + "; ".join(missing[:5])
    return f"{count} programs and libraries find what they need"


def services(build: Build) -> str:
    # The first would write the other phone's recovery over the rescue system, so assemble.py takes it out.
    known = {"/system/bin/install-recovery.sh"}
    if build.folder.name.startswith("slim"):
        known |= {f"/system/{name}" for name in dropped()}
    lost, count = [], 0
    for name, data in {**build.start, **build.system}.items():
        for service, program in re.findall(r"^service\s+(\S+)\s+(\S+)", data.decode(), re.M) if name.endswith(".rc") else ():
            count += 1
            if program not in known and not build.has(program):
                lost.append(f"{service} in {name}: no {program}")
    assert not lost, "; ".join(lost[:5])
    return f"{count} services have their program"


def links(build: Build) -> str:
    lost = [f"{name} -> {goal}" for name, goal in build.links.items()
            if not build.has(goal if goal.startswith("/") else f"/system/{Path(name).parent / goal}")]
    assert not lost, "; ".join(lost[:5])
    return f"{len(build.links)} links lead somewhere"


def settings(build: Build) -> str:
    pages = [name for name in build.system if name.endswith(".xml") and name not in LEFTOVERS]
    for name in pages:
        try:
            ElementTree.fromstring(build.system[name])
        except ElementTree.ParseError as error:
            raise AssertionError(f"{name}: {error}") from None
    scripts = [name for name, data in build.system.items() if name.startswith("etc/iball/") and name.endswith(".sh")]
    for name in scripts:
        run = subprocess.run(["sh", "-n"], input=build.system[name], capture_output=True)
        assert run.returncode == 0, f"{name}: {run.stderr.decode().strip()}"
    return f"{len(pages)} XML files and {len(scripts)} scripts can be read"


def apps(build: Build) -> str:
    names = [name for name in build.system if name.endswith(".apk")]
    for name in names:
        with zipfile.ZipFile(io.BytesIO(build.system[name])) as app:
            assert "AndroidManifest.xml" in app.namelist(), f"{name} has no manifest"
            damaged = app.testzip()
            assert damaged is None, f"{name}: {damaged} is damaged"
    return f"{len(names)} apps are complete"


def kernel(build: Build) -> str:
    code = read_kernel(build.folder / "boot.img")
    assert code == read_kernel(build.folder / "rescue.img"), "the rescue system has another kernel"
    return f"the same in both start-up slots, {hashlib.sha256(code).hexdigest()[:12]}"


def small_is_full(full: Build, slim: Build) -> str:
    """So that what was tested on the tablet with one build says something about the other."""
    added = {str(path.relative_to(ROOT / "rom/slim/system")) for path in (ROOT / "rom/slim/system").rglob("*") if path.is_file()}
    gone = [name for name in set(full.list) - set(slim.list) if not any(name == item or name.startswith(item + "/") for item in dropped())]
    new = set(slim.list) - set(full.list) - added - SLIM_CHANGES
    other = {name for name in set(full.list) & set(slim.list) if full.list[name] != slim.list[name]} - SLIM_CHANGES - added
    assert not gone and not new and not other, "not explained by rom/slim/: " + ", ".join(sorted({*gone, *new, *other})[:5])
    base, own = full.system["build.prop"].decode(), slim.system["build.prop"].decode()
    assert own.startswith(base), "build.prop of the small build isn't the full one plus rom/slim/build.prop"
    assert read_kernel(full.folder / "boot.img") == read_kernel(slim.folder / "boot.img"), "two different kernels"
    assert {k: v for k, v in full.start.items() if k not in KEY_FILES} == {k: v for k, v in slim.start.items() if k not in KEY_FILES}, "other start-up files"
    same = sum(full.list[name] == slim.list.get(name) for name in full.list)
    return f"same kernel and start-up files, {same} files equal, {len(full.list) - len(set(full.list) & set(slim.list))} left out"


def parts(name: str, data: bytes) -> dict[str, int]:
    """An app by its files, a text by its lines, anything else as a whole."""
    if name.endswith(".apk") and data:
        with zipfile.ZipFile(io.BytesIO(data)) as app:
            return {item.filename: item.CRC for item in app.infolist()}
    if name.endswith(".prop"):
        return {line: 1 for line in data.decode().splitlines() if line and not line.startswith("#")}
    return {"content": hash(data)}


def changes(build: Build, archive: Path) -> set[str]:
    """What differs from a release: files in the system, start-up files, the kernel."""
    with zipfile.ZipFile(archive) as release, tempfile.TemporaryDirectory() as folder:
        old = parse(release.read("files.txt").decode())
        boot = Path(release.extract("boot.img", folder))
        before, code = start_files(boot), read_kernel(boot)
        names = {name for name in {*old, *build.list} if old.get(name) != build.list.get(name)}
        found = {f"/system/{name}" for name in names - SLIM_CHANGES}
        if names & SLIM_CHANGES:  # these differ between the builds anyway: look at what changed inside
            system = Area(Path(release.extract("system.img", folder)), 0)
            for name in names & SLIM_CHANGES:
                now, then = parts(name, build.system.get(name, b"")), parts(name, system.read(name) if name in old else b"")
                found |= {f"/system/{name}: {part}" for part in {*now, *then} if now.get(part) != then.get(part)}
    found |= {f"start-up: {name}" for name in {*before, *build.start} - KEY_FILES if before.get(name) != build.start.get(name)}
    return found | ({"kernel"} if code != read_kernel(build.folder / "boot.img") else set())


def advice(found: dict[str, set[str]]) -> str:
    alone = {what: found[what] - found[other] for what, other in (BUILDS, BUILDS[::-1])}
    if not any(found.values()):
        return "nothing changed: no test on a tablet needed"
    if not any(alone.values()):
        return "both builds changed in the same places: a test of one of them on the tablet covers both"
    return "; ".join(f"only the {what} build changed in {', '.join(sorted(names)[:8])}: test it on the tablet" for what, names in alone.items() if names)


CHECKS: tuple[tuple[str, Callable[[Build], str]], ...] = (
    ("files", files), ("libraries", libraries), ("services", services), ("links", links),
    ("settings", settings), ("apps", apps), ("kernel", kernel))


def selftest(full: Build, slim: Build) -> int:
    def lose(name: str) -> Callable[[Build], object]:
        return lambda b: (b.system.pop(name), b.list.pop(name))

    def write(name: str, data: bytes) -> Callable[[Build], object]:
        return lambda b: b.system.update({name: data})

    app = full.system["app/Jelly/Jelly.apk"]
    twins = "small and full"
    faults: tuple[tuple[str, str, Callable[[Build], object]], ...] = (
        ("a changed file", "files", write("etc/hosts", b"x")),
        ("a missing library", "libraries", lose("lib/libion.so")),
        ("a missing program", "services", lose("bin/surfaceflinger")),
        ("a missing program of ours", "services", lose("xbin/mnld")),
        ("a link to nothing", "links", lambda b: b.links.update({"bin/x": "/system/bin/nothing"})),
        ("a broken XML file", "settings", write("vendor/etc/media_codecs.xml", b"<a>")),
        ("a broken script", "settings", write("etc/iball/defaults.sh", b"if x; then")),
        ("a damaged app", "apps", write("app/Jelly/Jelly.apk", app[:90000] + b"\0" * 400 + app[90400:])),
        ("a file that only the small build lost", twins, lose("lib/libion.so")),
        ("another library in the small build", twins, lambda b: b.list.update({"lib/libion.so": "644 0 0 x y lib/libion.so"})),
        ("another start-up file in the small build", twins, lambda b: b.start.update({"init": b"x"})))
    found = 0
    for what, name, spoil in faults:
        build = slim if name == twins else full
        kept = dict(build.system), dict(build.list), dict(build.links), dict(build.start)
        spoil(build)
        try:
            small_is_full(full, slim) if name == twins else dict(CHECKS)[name](build)
            print("MISSED", what)
        except AssertionError:
            found += 1
            print("found ", what)
        build.system, build.list, build.links, build.start = kept
    print(f"{found} of {len(faults)} as expected")
    return int(found < len(faults))


def report(name: str, check: Callable[[], str]) -> bool:
    try:
        print(f"PASS  {name:18} {check()}")
        return True
    except AssertionError as error:
        print(f"FAIL  {name:18} {error}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", choices=["selftest"])
    parser.add_argument("--release", action="store_true", help="the images for other people")
    parser.add_argument("--since", metavar="VERSION", help="compare with this release in local/release")
    args = parser.parse_args()
    builds = {what: Build(ROOT / "local/images" / (what + ("-release" if args.release else ""))) for what in BUILDS}
    if args.what:
        return selftest(builds["full"], builds["slim"])
    good = [report(f"{what}: {name}", lambda: check(build)) for what, build in builds.items() for name, check in CHECKS]
    good.append(report("small and full", lambda: small_is_full(builds["full"], builds["slim"])))
    if args.since:
        archives = {what: ROOT / f"local/release/{args.since}/iball-7271hd70-{what}-{args.since}.zip" for what in BUILDS}
        found = {what: changes(build, archives[what]) for what, build in builds.items()}
        for what, names in found.items():
            print(f"\n{what}, changed since {args.since}: {len(names)}", *sorted(names)[:40], sep="\n   ")
        print("\n" + advice(found))
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())
