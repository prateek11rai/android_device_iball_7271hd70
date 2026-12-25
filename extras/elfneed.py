"""elfneed.py BLOBDIR ROMDIR: libraries and symbols the 32-bit blobs need that neither tree has."""
import os, struct, sys
def cstr(b: bytes, o: int) -> str: return b[o:b.index(b'\0', o)].decode('latin1')
def parse(p: str) -> tuple[list[str], set[str], set[str], set[str], list[str]] | None:
    b = open(p, 'rb').read()
    if b[:5] != b'\x7fELF\x01': return None
    ph, = struct.unpack_from('<I', b, 28); n, = struct.unpack_from('<H', b, 44)
    segs = [struct.unpack_from('<8I', b, ph + 32*i) for i in range(n)]
    def off(v: int) -> int:
        for s in segs:
            if s[0] == 1 and s[2] <= v < s[2] + s[4]: return v - s[2] + s[1]
        raise ValueError(hex(v))
    dyn = [s for s in segs if s[0] == 2]
    if not dyn: return [], set(), set(), set(), []
    d: dict[int, int] = {}; need: list[int] = []
    for i in range(dyn[0][4]//8):
        t, v = struct.unpack_from('<iI', b, dyn[0][1] + 8*i)
        if t == 0: break
        if t == 1: need.append(v)
        else: d[t] = v
    st = off(d[5]); sy = off(d[6]); flags = []
    if 22 in d or d.get(30, 0) & 4: flags.append('TEXTREL')
    if 4 in d: cnt = struct.unpack_from('<2I', b, off(d[4]))[1]
    else: cnt = (st - sy)//16
    und: set[str] = set(); weak: set[str] = set(); defs: set[str] = set()
    for i in range(1, cnt):
        nm, val, sz, info, oth, shn = struct.unpack_from('<3I2BH', b, sy + 16*i)
        s = cstr(b, st + nm)
        if shn: defs.add(s)
        elif info >> 4 == 2: weak.add(s)
        elif s: und.add(s)
    return [cstr(b, st + v) for v in need], und, weak, defs, flags
def walk(r: str) -> dict[str, str]:
    return {os.path.join(d, f): f for d, _, fs in os.walk(r) for f in fs if not os.path.islink(os.path.join(d, f))}
blobs, rom = sys.argv[1:3]; info = {}; lib: dict[str, str] = {}
for root in (rom, blobs):
    for p, f in walk(root).items():
        if f.endswith('.so') or root == blobs or '/bin/' in p:
            try: r = parse(p)
            except (ValueError, struct.error, IndexError): print('unparsed', p); continue
            if r is None: continue
            info[p] = r
            if f.endswith('.so') and '/app/' not in p: lib[f] = p
def closure(p: str, seen: set[str]) -> set[str]:
    for n in info[p][0]:
        if n in lib and lib[n] not in seen: seen.add(lib[n]); closure(lib[n], seen)
    return seen
for p in sorted(x for x in info if x.startswith(blobs)):
    need, und, _, _, fl = info[p]; have: set[str] = set(info[p][3])
    for q in closure(p, set()): have |= info[q][3]
    ml = [n for n in need if n not in lib]; ms = sorted(und - have)
    if ml or ms or fl: print(os.path.relpath(p, blobs), *fl, '| no lib:', ' '.join(ml) or '-', '| no symbol:', ' '.join(ms[:12]) or '-', f'(+{len(ms)-12})' if len(ms) > 12 else '')
print(len([x for x in info if x.startswith(blobs)]), 'chip files checked')
