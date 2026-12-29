#!/usr/bin/env python3
"""Look for private things in what gets published. It never prints what it found, only where.

  privacy.py learn          once: note the values of this computer and of the connected tablet (adb root), in local/private.json
  privacy.py                this repository and our commits in local/kernel: every file, the whole history, authors and messages
  privacy.py --staged       only what the next commit would add, and who signs it: for the hook
  privacy.py PATH...        also release packages, images or texts, with everything packed inside them, or another clone of the kernel
  privacy.py selftest       hide made-up values in all these places and see that each one is found

Words of your own, such as an employer or an e-mail address, go into local/private.txt, one on each line.

It looks for the learned values in every form they are stored in, and in the repositories also for anything that looks like
an IMEI, a hardware address, an e-mail address, a home folder or a key, whoever it belongs to."""

import io
import json
import mmap
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import zlib
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parent.parent
KNOWN = ROOT / "local/private.json"
WORDS = ROOT / "local/private.txt"
KERNEL = ROOT / "local/kernel"
KERNEL_BASE = "0098cf45910887acf06610755c672937a84bde31"  # the last commit that isn't ours
PART, OVERLAP = 64 << 20, 1 << 12
UNPACK_LIMIT = 256 << 20


class Value(TypedDict):
    what: str
    kind: str  # text, digits, mac or raw (hex)
    value: str


Needle = tuple[str, bytes, bool]  # what it is, bytes to look for, upper and lower case are the same

# Files that never belong in a repository, whatever is in them
FORBIDDEN = re.compile(r"(^|/)(MP0B_001|ST6T[AB]001|BT_Addr|NVD_IMEI|private\.json|WifiConfigStore\.xml|wpa_supplicant\.conf|adb_?key(s|\.pub)?"
                       r"|id_(rsa|ed25519)|\.env)$|\.(img|jks|keystore|p12|logcat)$|(^|/)nvram/")
SHAPES: list[tuple[str, re.Pattern[bytes]]] = [
    ("something like an IMEI", re.compile(rb"(?<![0-9A-Za-z.])[0-9]{15}(?![0-9A-Za-z])")),
    ("a hardware address", re.compile(rb"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")),
    ("an e-mail address", re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("a home folder", re.compile(rb"/(?:Users|home)/[A-Za-z0-9._-]+/")),
    ("a private key", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("an access token", re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16})")),
]
PUBLIC_MAIL = re.compile(rb"(noreply|@example\.|@[0-9.]+(service|rc)\b|@[0-9.]+-service)", re.I)


def luhn(digits: str) -> bool:
    twice = (int(d) * (1 + i % 2) for i, d in enumerate(reversed(digits)))
    return sum(n // 10 + n % 10 for n in twice) % 10 == 0


def harmless(what: str, found: bytes) -> bool:
    if what == "something like an IMEI":
        return not luhn(found.decode()) or len(set(found)) < 4
    if what == "a hardware address":
        return len(set(found.lower().split(b":"))) < 4
    return what == "an e-mail address" and bool(PUBLIC_MAIL.search(found))


def needles(values: Iterable[Value]) -> list[Needle]:
    result: list[Needle] = []
    for value in values:
        what, kind, text = value["what"], value["kind"], value["value"]
        if kind == "raw":
            result.append((what, bytes.fromhex(text), False))
            continue
        spellings = [text]
        if kind == "mac":
            plain = re.sub("[^0-9a-f]", "", text.lower())
            raw = bytes.fromhex(plain)
            result += [(what, raw, False), (what, raw[::-1], False)]
            spellings = [plain, ":".join(re.findall("..", plain)), "-".join(re.findall("..", plain))]
        elif kind == "digits":
            pairs = re.findall("..", text)
            result += [(what, bytes.fromhex("".join(pairs)), False), (what, bytes.fromhex("".join(p[::-1] for p in pairs)), False)]
            if len(text) == 15:
                spellings = [text[:14]]  # an IMEI is often kept without its check digit
        for spelling in spellings:
            result += [(what, spelling.lower().encode(), True), (what, spelling.lower().encode("utf-16-le"), True)]
    return result


def look(data: bytes, wanted: list[Needle]) -> set[str]:
    lower = data.lower()
    return {what for what, needle, any_case in wanted if needle in (lower if any_case else data)}


def unpacked(data: bytes | mmap.mmap, start: int, end: int) -> Iterator[tuple[str, bytes]]:
    """Everything compressed that begins between start and end: files in zip and apk, and gzip."""
    for match in re.compile(rb"PK\x03\x04|\x1f\x8b\x08").finditer(data, start, end):
        at, name, wbits = match.start(), "gzip", 31
        if match[0] == b"PK\x03\x04":
            head = data[at:at + 30]
            if len(head) < 30 or int.from_bytes(head[8:10], "little") != 8:
                continue
            size = int.from_bytes(head[26:28], "little")
            name, wbits = data[at + 30:at + 30 + size].decode(errors="replace"), -15
            at += 30 + size + int.from_bytes(head[28:30], "little")
        unpacker, pieces, total = zlib.decompressobj(wbits), [], 0
        try:
            while not unpacker.eof and total < UNPACK_LIMIT and (piece := data[at:at + (1 << 20)]):
                pieces.append(unpacker.decompress(piece))
                total, at = total + len(pieces[-1]), at + (1 << 20)
        except zlib.error:
            pass
        if total:
            yield name, b"".join(pieces)


def look_inside(data: bytes | mmap.mmap, start: int, end: int, wanted: list[Needle], depth: int = 0) -> set[tuple[str, str]]:
    found = {(what, "") for what in look(data[start:end + OVERLAP], wanted)}
    for name, content in unpacked(data, start, end) if depth < 3 else ():
        found |= {(what, f" > {name}{rest}") for what, rest in look_inside(content, 0, len(content), wanted, depth + 1)}
    return found


def look_in_part(job: tuple[str, int, list[Needle]]) -> set[tuple[str, str]]:
    path, start, wanted = job
    with open(path, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return look_inside(data, start, min(start + PART, len(data)), wanted)


def files(paths: list[Path], wanted: list[Needle]) -> set[str]:
    found: set[str] = set()
    with tempfile.TemporaryDirectory(dir=ROOT / "local" if (ROOT / "local").is_dir() else None) as folder, ProcessPoolExecutor() as pool:
        jobs: list[tuple[str, tuple[str, int, list[Needle]]]] = []
        for number, path in enumerate(paths):
            inside = [(path.name, path)]
            if path.suffix == ".zip":
                target = Path(folder, str(number))
                with zipfile.ZipFile(path) as package:
                    package.extractall(target)
                inside = [(f"{path.name} > {p.relative_to(target)}", p) for p in sorted(target.rglob("*")) if p.is_file()]
            jobs += [(name, (str(p), start, wanted)) for name, p in inside for start in range(0, p.stat().st_size, PART)]
        for (name, _), result in zip(jobs, pool.map(look_in_part, [job for _, job in jobs])):
            found |= {f"{name}{where}: {what}" for what, where in result}
    return found


def git(repository: Path, *args: str, stdin: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(repository), *args], input=stdin, check=True, capture_output=True).stdout


def shapes(data: bytes) -> set[str]:
    if b"\0" in data[:8000]:
        return set()
    return {what for what, pattern in SHAPES for match in pattern.finditer(data) if not harmless(what, match[0])}


def objects(repository: Path, commits: list[str]) -> Iterator[tuple[str, bytes]]:
    """Every version of every file in these commits, and what isn't committed yet."""
    names: dict[str, str] = {}
    for line in git(repository, "rev-list", "--objects", *commits).decode(errors="replace").splitlines():
        name, _, path = line.partition(" ")
        names[name] = path
    output, at = git(repository, "cat-file", "--batch", stdin="\n".join(names).encode()), 0
    while at < len(output):
        end = output.index(b"\n", at)
        name, kind, size = output[at:end].decode().split()
        content, at = output[end + 1:end + 1 + int(size)], end + 2 + int(size)
        if kind == "blob":
            yield f"{names[name]} (version {name[:10]})", content
        elif kind in ("commit", "tag"):
            yield f"{kind} {name[:10]}", content
    if repository != ROOT and (repository / "Kconfig").exists():
        return  # the kernel: a Mac can't keep both of two names that differ only in case, so its files always look changed
    for path in git(repository, "ls-files", "-z", "--cached", "--others", "--exclude-standard").decode().split("\0"):
        if path and (repository / path).is_file():
            yield path, (repository / path).read_bytes()


def staged(folder: Path) -> Iterator[tuple[str, bytes]]:
    for path in git(folder, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR", "--no-ext-diff").decode().split("\0"):
        if path:
            yield path, git(folder, "show", f":{path}")
    yield "commit (its author)", git(folder, "var", "GIT_AUTHOR_IDENT")


def repository(folder: Path, items: Iterable[tuple[str, bytes]], wanted: list[Needle]) -> set[str]:
    found: set[str] = set()
    for name, content in items:
        path = name.partition(" (")[0]
        hits = {what + rest for what, rest in look_inside(content, 0, len(content), wanted)}
        if not path.startswith("vendor/"):  # vendor/ is as its makers published it
            credits = re.match("commit |tag ", name) or path.endswith(".patch") or (folder / "Kconfig").exists()  # authors keep their address
            hits |= shapes(content) - ({"an e-mail address"} if credits else set())
            if FORBIDDEN.search(path):
                hits.add("a file that doesn't belong here")
        found |= {f"{folder.name}: {name}: {hit}" for hit in hits}
    return found


def run(*command: str) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def of_computer() -> list[Value]:
    mail = run("git", "-C", str(Path.home()), "config", "user.email")
    texts = [("this computer's home folder", str(Path.home())), ("this computer's user name", run("id", "-un")),
             ("your full name", run("id", "-F")), ("this computer's name", run("scutil", "--get", "LocalHostName") or run("hostname")),
             ("this computer's name", run("scutil", "--get", "ComputerName"))]
    if mail and "noreply" not in mail:
        texts += [("your e-mail address", mail), ("your e-mail's domain", mail.partition("@")[2])]
    common = {"root", "user", "admin", "ubuntu", "localhost", "gmail.com", "outlook.com", "icloud.com", "hotmail.com", "yahoo.com"}
    return [{"what": what, "kind": "text", "value": text} for what, text in texts if len(text) > 4 and text.lower() not in common]


def of_tablet() -> list[Value]:
    result: list[Value] = []
    if "uid=0" not in run("adb", "shell", "id"):
        return result
    for what, command in (("the tablet's Wi-Fi address", "cat /sys/class/net/wlan0/address"),
                          ("the tablet's Bluetooth address", "settings get secure bluetooth_address")):
        address = run("adb", "shell", command)
        if re.fullmatch("([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", address) and len(set(address.split(":"))) > 2:
            result.append({"what": what, "kind": "mac", "value": address})
    for what, command in (("the tablet's serial number", "getprop ro.serialno"), ("the tablet's Android ID", "settings get secure android_id")):
        text = run("adb", "shell", command)
        if re.fullmatch("[0-9A-Za-z]{8,}", text) and text.upper() != "0123456789ABCDEF":
            result.append({"what": what, "kind": "text", "value": text})
    kinds = {1: "the tablet's IMEI", 3: "the tablet's IMEI", 6: "the SIM's subscriber number", 7: "the SIM's subscriber number"}
    for code in range(1, 17):  # the questions of Android 8.1's IPhoneSubInfo that need no more than these arguments
        for arguments in ("s16 com.android.shell", "i32 1 s16 com.android.shell"):
            parcel = run("adb", "shell", f"service call iphonesubinfo {code} {arguments}")
            digits = re.search("[0-9]{10,}", "".join(re.findall("'(.*)'", parcel)).replace(".", ""))
            if digits and digits[0] not in [value["value"] for value in result]:
                result.append({"what": kinds.get(code, "another number of the tablet's SIM"), "kind": "digits", "value": digits[0]})
    # Only the names: the passwords in the same file stay out of this program's output and list
    for name in set(re.findall(r'name="SSID">&quot;(.{5,}?)&quot;<', run("adb", "shell", "cat /data/misc/wifi/WifiConfigStore.xml"))):
        result.append({"what": "a Wi-Fi name", "kind": "text", "value": name})
    packed = subprocess.run(["adb", "exec-out", "cd /data/nvram && tar cf - ."], capture_output=True, timeout=60).stdout
    with tarfile.open(fileobj=io.BytesIO(packed)) as nvram:
        for member in nvram:
            file = nvram.extractfile(member) if re.search("IMEI/|CALIBRAT/|/WIFI$|/BT_Addr$", member.name) else None
            content = file.read() if file else b""
            if len(set(content)) > 5:
                result.append({"what": f"the tablet's file {Path(member.name).name}", "kind": "raw", "value": content.hex()})
    return result


def learn() -> int:
    computer, tablet = of_computer(), of_tablet()
    if not tablet and KNOWN.exists():
        tablet = [v for v in json.loads(KNOWN.read_text()) if "tablet" in v["what"] or "SIM" in v["what"] or v["what"] in ("a Wi-Fi name", "the phone number")]
        print("no tablet with adb root: its values stay as they were")
    KNOWN.parent.mkdir(exist_ok=True)
    KNOWN.touch(mode=0o600)
    KNOWN.write_text(json.dumps(computer + tablet))
    for value in computer + tablet:
        print("noted:", value["what"])
    if not any("IMEI" in value["what"] for value in tablet):
        print("the tablet's IMEI is not in the list: connect it with adb root and run this again")
    return 0


def selftest() -> int:
    made_up: list[Value] = [{"what": "IMEI", "kind": "digits", "value": "35000012345678" "8"}, {"what": "address", "kind": "mac", "value": "0A:1B:2C:" "3D:4E:5F"},
                            {"what": "name", "kind": "text", "value": "Somebody Else"}, {"what": "file", "kind": "raw", "value": "00ff10ee20dd30cc"}]
    wanted, missed, tried = needles(made_up), 0, 0

    def expect(where: str, ok: bool) -> None:
        nonlocal missed, tried
        tried, missed = tried + 1, missed + (not ok)
        print("found " if ok else "MISSED", where)

    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        forms = {"IMEI as text": b"x35000012345678" b"8x", "IMEI without check digit": b"35000012345678", "IMEI packed in bytes": bytes.fromhex("35000012345678"),
                 "IMEI packed, digits swapped": bytes.fromhex("53000021436587"), "address in capitals": b"0A:1B:2C:" b"3D:4E:5F", "address without colons": b"0a1b2c3d4e5f",
                 "address as bytes": bytes.fromhex("0a1b2c3d4e5f"), "address as bytes, backwards": bytes.fromhex("5f4e3d2c1b0a"),
                 "name in another case": b"SOMEBODY ELSE", "name in Android's 16-bit text": "Somebody Else".encode("utf-16-le"), "contents of a file": bytes.fromhex("00ff10ee20dd30cc")}
        for where, content in forms.items():
            (folder / "image").write_bytes(b"\0" * 1000 + content + b"\0" * 1000)
            expect(where, bool(files([folder / "image"], wanted)))
        (folder / "image").write_bytes(b"\0" * (PART - 5) + b"Somebody Else" + b"\0" * 50)
        expect("across the border of two parts", bool(files([folder / "image"], wanted)))
        with zipfile.ZipFile(folder / "app.apk", "w", zipfile.ZIP_DEFLATED) as app:
            app.writestr("inside.txt", "a" * 5000 + "Somebody Else")
        pressed = zlib.compressobj(wbits=31)
        (folder / "system.img").write_bytes(b"\0" * 4096 + (folder / "app.apk").read_bytes() + b"\0" * 4096)
        (folder / "boot.img").write_bytes(b"\0" * 99 + pressed.compress(b"b" * 5000 + b"Somebody Else") + pressed.flush() + b"\0" * 99)
        with zipfile.ZipFile(folder / "release.zip", "w", zipfile.ZIP_DEFLATED) as package:
            package.write(folder / "system.img", "system.img")
            package.write(folder / "boot.img", "boot.img")
        hits = files([folder / "release.zip"], wanted)
        expect("in an app, in an image, in a package", any("inside.txt" in hit for hit in hits))
        expect("in the start files of an image, in a package", any("boot.img > gzip" in hit for hit in hits))
        (folder / "clean").write_bytes(b"nothing here " * 1000)
        expect("nothing in a clean file", not files([folder / "clean"], wanted))

        repo = folder / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        for name, value in (("user.name", "x"), ("user.email", "x@users.noreply.github.com"), ("core.hooksPath", "/dev/null"), ("commit.gpgsign", "false")):
            git(repo, "config", name, value)
        for text, message in (("clean", "one"), ("Somebody Else", "two"), ("clean again", "three, for somebody else"), ("IMEI 35000012345678" "8, 0a:1b:2c:" "3d:4e:5f", "four"),
                              ("/Users/" "someone/x, someone" "@company.com", "five"), ("clean at last", "six")):
            (repo / "file").write_text(text)
            git(repo, "add", "file")
            git(repo, "commit", "-q", "-m", message)
        (repo / "MP0B_001").write_text("x")
        by_value, by_shape = repository(repo, objects(repo, ["--all"]), wanted), repository(repo, objects(repo, ["--all"]), [])
        expect("in an old version of a file", any("(version" in hit and hit.endswith("name") for hit in by_value))
        expect("in a commit message", any(": commit " in hit and hit.endswith("name") for hit in by_value))
        expect("a forbidden file that isn't committed yet", any("doesn't belong" in hit for hit in by_shape))
        for what in ("something like an IMEI", "a hardware address", "a home folder", "an e-mail address"):
            expect(f"{what} of somebody unknown", any(hit.endswith(what) for hit in by_shape))
        expect("nothing in a clean commit", not repository(repo, staged(repo), []))
        (repo / "file").write_text("Somebody Else")
        git(repo, "add", "file")
        expect("in what is about to be committed", any("file: name" in hit for hit in repository(repo, staged(repo), wanted)))
    print(f"{tried - missed} of {tried} as expected")
    return int(missed > 0)


def main(args: list[str]) -> int:
    if args == ["learn"]:
        return learn()
    if args == ["selftest"]:
        return selftest()
    only_staged = args == ["--staged"]
    if any(arg.startswith("-") for arg in args) and not only_staged:
        print(__doc__)
        return 2
    # GitHub's computers belong to nobody, and their names are common words
    values: list[Value] = json.loads(KNOWN.read_text()) if KNOWN.exists() else [] if os.environ.get("CI") else of_computer()
    if WORDS.exists():
        values += [{"what": f"line {n} of {WORDS.name}", "kind": "text", "value": w} for n, w in enumerate(WORDS.read_text().splitlines(), 1) if w.strip()]
    wanted = needles(values)
    if only_staged:
        found = repository(ROOT, staged(ROOT), wanted)
        print(*(f"PRIVATE? {line}" for line in sorted(found)), f"{len(found) or 'nothing'} private in what is about to be committed", sep="\n")
        return int(bool(found))
    found = repository(ROOT, objects(ROOT, ["--all"]), wanted)
    looked = ["this repository"]
    paths = [Path(arg).resolve() for arg in args]
    for clone in [KERNEL] * KERNEL.is_dir() + [path for path in paths if path.is_dir()]:
        found |= repository(clone, objects(clone, ["HEAD", f"^{KERNEL_BASE}"]), wanted)
        looked.append(f"our commits in {clone.relative_to(ROOT) if clone.is_relative_to(ROOT) else clone.name}")
    packages = [path for path in paths if not path.is_dir()]
    found |= files(packages, wanted) if packages else set()
    looked += [path.name for path in packages]
    for line in sorted(found):
        print("PRIVATE?", line)
    missing = "" if any("IMEI" in value["what"] for value in values) else ". The tablet's own values are NOT known here: run `python3 tests/privacy.py learn`"
    print(f"{len(found) or 'nothing'} private in {', '.join(looked)}; {len(values)} known values looked for{missing}")
    if packages and missing:
        return 1
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
