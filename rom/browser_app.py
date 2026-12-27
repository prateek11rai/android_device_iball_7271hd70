"""Two corrections in LineageOS's browser (Jelly): logins return to the app they came from, and addresses stay private.

A login page ends with a redirect to an address like mihon://..., which only
that app understands. Jelly looks for another app when a link is tapped, but
never for a redirect, and showed an error page. It also sent the address of
every opened page to the search engine, as if it had been typed as a search.
The new instructions take exactly the room of the old ones. The package keeps
its first signature, the only one Android looks at for apps in the system image.
"""
import hashlib
import struct
import zlib
from pathlib import Path

from apk import repack

# WebClient.shouldOverrideUrlLoading(), from the first question about the link to the return.
# Before:  if (!incognito && (gesture || url != last) && !redirect && startActivityForUrl(url)) return true;
# After:   if (!incognito && !(redirect && url.startsWith("http")) && (gesture || url != last) && startActivityForUrl(url)) return true;
LINKS = ("""
    7210 942b 0700 0a03 3903 2300 6e10 3831 0200 0c03 7120 c428 3100 0a03 df00 0301 6e10 4331 0200 0a03
    3903 1500 3800 1300 7210 962b 0700 0a03 df03 0301 3803 0b00 7030 2a31 6501 0a03 3803 0500 0f04 1210 28e8
""", """
    7210 962b 0700 0a03 1a00 f020 6e20 452e 0100 0a00 b503 6e10 4331 0200 0a00 b603 3903 1900
    7210 942b 0700 0a03 3903 0c00 6e10 3831 0200 0c03 7120 c428 3100 0a03 3903 0900
    7030 2a31 6501 0a03 3903 1200 0000
""")

# SuggestionsAdapter.ItemFilter.performFiltering()
# Before:  query = text.toLowerCase(Locale.getDefault()).trim();
# After:   query = text.trim(); if (query.contains(":")) return results;
SUGGESTIONS = ("7100 e72e 0000 0c05 6e20 492e 5400 0c04 6e10 4a2e 0400 0c02",
               "6e10 4a2e 0400 0c02 1a05 5c01 6e20 372e 5200 0a05 3905 1000")


def patch_code(dex: bytearray) -> None:
    for old, new in ((bytes.fromhex(a), bytes.fromhex(b)) for a, b in (LINKS, SUGGESTIONS)):
        if len(old) != len(new) or dex.count(old) != 1:
            raise SystemExit("browser app: this is another version, the code to change isn't there once")
        dex[:] = dex.replace(old, new)
    dex[12:32] = hashlib.sha1(dex[32:], usedforsecurity=False).digest()
    struct.pack_into("<I", dex, 8, zlib.adler32(dex[12:]))


def correct(path: Path) -> bytes:
    return repack(path, {"classes.dex": patch_code})
