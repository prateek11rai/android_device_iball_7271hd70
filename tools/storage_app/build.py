#!/usr/bin/env python3
"""Build and sign the storage app, without an Android SDK.

iBall signed Android 4.2 for this tablet with the test key that Google
publishes with Android's source, so an app signed with it may run as the
system user.

  build.py SERVER_SO KEY.pk8 CERT.x509.pem OUT.apk      needs openssl
"""
import base64
import hashlib
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PACKAGE = "org.example.iballstorage"
ANDROID = "http://schemas.android.com/apk/res/android"
ATTRS = {
    "label": 0x01010001, "name": 0x01010003, "sharedUserId": 0x0101000B, "hasCode": 0x0101000C,
    "exported": 0x01010010, "value": 0x01010024, "minSdkVersion": 0x0101020C,
    "versionCode": 0x0101021B, "versionName": 0x0101021C, "targetSdkVersion": 0x01010270,
}
Value = str | int | bool
Tag = tuple[str, dict[str, Value], list["Tag"]]

MANIFEST: Tag = ("manifest", {"versionCode": 1, "versionName": "1", "sharedUserId": "android.uid.system"}, [
    ("uses-sdk", {"minSdkVersion": 17, "targetSdkVersion": 17}, []),
    ("application", {"label": "Storage reader", "hasCode": False}, [
        ("activity", {"name": "android.app.NativeActivity", "exported": True}, [
            ("meta-data", {"name": "android.app.lib_name", "value": "server"}, []),
        ]),
    ]),
])


def chunk(kind: int, header: bytes, body: bytes) -> bytes:
    return struct.pack("<HHI", kind, 8 + len(header), 8 + len(header) + len(body)) + header + body


class BinaryXml:
    """Android's compiled form of AndroidManifest.xml."""

    def __init__(self) -> None:
        # Attribute names come first, in the order of the resource id table.
        self.strings = sorted(ATTRS, key=ATTRS.__getitem__)
        self.body = b""

    def ref(self, text: str) -> int:
        if text not in self.strings:
            self.strings.append(text)
        return self.strings.index(text)

    def node(self, kind: int, body: bytes) -> None:
        self.body += chunk(kind, struct.pack("<Ii", 1, -1), body)

    def attribute(self, name: str, value: Value, plain: bool = False) -> bytes:
        space = -1 if plain else self.ref(ANDROID)
        if isinstance(value, str):
            index = self.ref(value)
            return struct.pack("<iiiHBBI", space, self.ref(name), index, 8, 0, 0x03, index)
        kind, data = (0x12, 0xFFFFFFFF if value else 0) if isinstance(value, bool) else (0x10, value)
        return struct.pack("<iiiHBBI", space, self.ref(name), -1, 8, 0, kind, data)

    def tag(self, tag: Tag) -> None:
        name, attrs, children = tag
        ordered = sorted(attrs, key=ATTRS.__getitem__)
        packed = b"".join(self.attribute(a, attrs[a]) for a in ordered)
        count = len(ordered)
        if name == "manifest":
            packed += self.attribute("package", PACKAGE, plain=True)
            count += 1
        self.node(0x0102, struct.pack("<iiHHHHHH", -1, self.ref(name), 20, 20, count, 0, 0, 0) + packed)
        for child in children:
            self.tag(child)
        self.node(0x0103, struct.pack("<ii", -1, self.ref(name)))

    def build(self, root: Tag) -> bytes:
        space = struct.pack("<ii", self.ref("android"), self.ref(ANDROID))
        self.node(0x0100, space)
        self.tag(root)
        self.node(0x0101, space)
        offsets, data = [], b""
        for text in self.strings:
            offsets.append(len(data))
            data += struct.pack("<H", len(text)) + text.encode("utf-16-le") + b"\0\0"
        data += b"\0" * (-len(data) % 4)
        count = len(self.strings)
        pool = chunk(0x0001, struct.pack("<5I", count, 0, 0, 28 + 4 * count, 0),
                     struct.pack(f"<{count}I", *offsets) + data)
        ids = chunk(0x0180, b"", struct.pack(f"<{len(ATTRS)}I", *sorted(ATTRS.values())))
        return chunk(0x0003, b"", pool + ids + self.body)


def sha1(data: bytes) -> str:
    return base64.b64encode(hashlib.sha1(data).digest()).decode()


def sign(files: dict[str, bytes], key: Path, cert: Path) -> dict[str, bytes]:
    # Android 4.2 only knows the JAR signature, with SHA-1.
    main = b"Manifest-Version: 1.0\r\n\r\n"
    parts = {n: f"Name: {n}\r\nSHA1-Digest: {sha1(d)}\r\n\r\n".encode() for n, d in files.items()}
    manifest = main + b"".join(parts.values())
    signed = f"Signature-Version: 1.0\r\nSHA1-Digest-Manifest: {sha1(manifest)}\r\n\r\n".encode()
    signed += b"".join(f"Name: {n}\r\nSHA1-Digest: {sha1(p)}\r\n\r\n".encode() for n, p in parts.items())
    with tempfile.TemporaryDirectory() as tmp:
        pem, text = Path(tmp, "key.pem"), Path(tmp, "CERT.SF")
        subprocess.run(["openssl", "pkcs8", "-inform", "DER", "-nocrypt", "-in", key, "-out", pem], check=True)
        text.write_bytes(signed)
        block = subprocess.run(["openssl", "smime", "-sign", "-binary", "-noattr", "-md", "sha1", "-outform", "DER",
                                "-in", text, "-signer", cert, "-inkey", pem], check=True, capture_output=True).stdout
    return {"META-INF/MANIFEST.MF": manifest, "META-INF/CERT.SF": signed, "META-INF/CERT.RSA": block, **files}


def main() -> int:
    if len(sys.argv) != 5:
        print(__doc__, file=sys.stderr)
        return 2
    server, key, cert, out = map(Path, sys.argv[1:])
    files = {"AndroidManifest.xml": BinaryXml().build(MANIFEST),
             "lib/armeabi-v7a/libserver.so": server.read_bytes()}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as apk:
        for name, data in sign(files, key, cert).items():
            apk.writestr(zipfile.ZipInfo(name, (2008, 1, 1, 0, 0, 0)), data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
