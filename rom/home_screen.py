"""The home screen of the small build: one row with its apps, and the calculator above it.

LineageOS's own has a clock, a music player and folders for Google's apps, and
leaves holes where an app isn't installed. The launcher reads it from a file in
Android's packed XML, which is written anew here.

The first page must not be empty: after the tablet is turned, the launcher then
waits for that page forever and ignores every long press, so nothing can be moved.
"""
import struct
import zipfile
from pathlib import Path

from apk import repack

OLD_ROW = "res/xml/dw_tablet_hotseat.xml"
LAYOUT = "res/xml/default_workspace_5x6.xml"  # the one for 7 inch: seven places in the row at the bottom
APPS = (
    ("org.lineageos.jelly", "org.lineageos.jelly.MainActivity"),
    ("com.android.documentsui", "com.android.documentsui.LauncherActivity"),
    ("org.lineageos.eleven", "org.lineageos.eleven.ui.activities.HomeActivity"),
    ("com.android.gallery3d", "com.android.gallery3d.app.GalleryActivity"),
    ("org.lineageos.snap", "com.android.camera.CameraLauncher"),
    ("com.android.deskclock", "com.android.deskclock.DeskClock"),
    ("com.android.settings", "com.android.settings.Settings"),
)
FIRST_PAGE = ("com.android.calculator2", "com.android.calculator2.Calculator")
ROW, PAGE = "-101", "-100"  # what the launcher calls the row at the bottom, and its pages
SPACE = "http://schemas.android.com/apk/res-auto/com.android.launcher3"
NONE = 0xFFFFFFFF
TEXT = 3


def attribute_numbers(data: bytes) -> dict[str, int]:
    """The launcher's numbers for its attributes: the first names in a file's text belong to them, in this order."""
    parts, at = {}, 8
    while at < len(data):
        kind, _, size = struct.unpack_from("<HHI", data, at)
        parts.setdefault(kind, data[at:at + size])
        at += size
    pool, numbers = parts[0x001], parts[0x180]
    count, _, flags, start = struct.unpack_from("<4I", pool, 8)
    if not flags & 0x100:
        raise SystemExit("home screen: its text is not UTF-8")
    names = []
    for i in range(len(numbers) // 4 - 2):
        at = start + struct.unpack_from("<I", pool, 28 + 4 * i)[0]  # two lengths first, one byte each for short names
        names.append(pool[at + 2:at + 2 + pool[at + 1]].decode())
    return dict(zip(names, struct.unpack_from(f"<{len(names)}I", numbers, 8), strict=True))


def write_strings(names: list[str]) -> bytes:
    offsets, text = [], b""
    for name in names:
        offsets.append(len(text))
        text += struct.pack("<H", len(name)) + name.encode("utf-16le") + bytes(2)
    text += bytes(-len(text) % 4)
    start = 28 + 4 * len(names)
    return struct.pack("<HHI5I", 1, 28, start + len(text), len(names), 0, 0, start, 0) + struct.pack(f"<{len(names)}I", *offsets) + text


def layout(numbers: dict[str, int]) -> bytes:
    used = sorted(("className", "packageName", "container", "screen", "x", "y"), key=numbers.__getitem__)  # Android wants them in order
    names = [*used, "launcher", SPACE, "favorites", "favorite"]
    places = [(app, ROW, str(place), str(place), "0") for place, app in enumerate(APPS)]
    places.append((FIRST_PAGE, PAGE, "0", "0", "-1"))  # -1: the lowest line
    names += sorted({value for app, *where in places for value in (*app, *where)})
    word = {name: i for i, name in enumerate(names)}

    def node(kind: int, content: bytes) -> bytes:
        return struct.pack("<HHIII", kind, 16, 16 + len(content), 1, NONE) + content

    def start(name: str, values: dict[str, str]) -> bytes:
        fields = b"".join(struct.pack("<IIIHBBI", word[SPACE], word[key], word[values[key]], 8, 0, TEXT, word[values[key]]) for key in used if values)
        return node(0x102, struct.pack("<II6H", NONE, word[name], 20, 20, len(values), 0, 0, 0) + fields)

    def end(name: str) -> bytes:
        return node(0x103, struct.pack("<II", NONE, word[name]))

    inside = b""
    for (package, activity), container, screen, x, y in places:
        inside += start("favorite", {"className": activity, "packageName": package, "container": container, "screen": screen, "x": x, "y": y})
        inside += end("favorite")
    space = struct.pack("<II", word["launcher"], word[SPACE])
    body = write_strings(names) + struct.pack(f"<HHI{len(used)}I", 0x180, 8, 8 + 4 * len(used), *(numbers[name] for name in used))
    body += node(0x100, space) + start("favorites", {}) + inside + end("favorites") + node(0x101, space)
    return struct.pack("<HHI", 3, 8, 8 + len(body)) + body


def tidy(path: Path) -> bytes:
    with zipfile.ZipFile(path) as app:
        numbers = attribute_numbers(app.read(LAYOUT)) | attribute_numbers(app.read(OLD_ROW))
    return repack(path, {LAYOUT: lambda data: data.__setitem__(slice(None), layout(numbers))})
