import re, sys, zlib
from pathlib import Path


def kernel(img: Path) -> bytes:
    d = img.read_bytes()
    i = d.find(b"\x1f\x8b\x08")
    while i != -1:
        try:
            k = zlib.decompressobj(31).decompress(d[i:])
            if b"Linux version" in k:
                return k
        except zlib.error:
            pass
        i = d.find(b"\x1f\x8b\x08", i + 1)
    raise SystemExit("no kernel")


k = kernel(Path(sys.argv[1]))
Path(sys.argv[2]).write_bytes(k)
s = sorted({m.decode() for m in re.findall(rb"[\x20-\x7e]{4,140}", k)})
i = k.find(b"IKCFG_ST")
print("embedded config:", i != -1)
if i != -1:
    cfg = zlib.decompressobj(31).decompress(k[i + 8:]).decode()
    Path(sys.argv[2] + ".config").write_text(cfg)
    print("\n".join(l for l in cfg.splitlines() if re.search(r"SECCOMP|QTAGUID|BINDER|LCM|TOUCH|TPD|SELINUX=|OVERLAY|CGROUP_BPF|MEMFD|ASHMEM", l) and "=" in l)[:2500])
for name, pat in (("LCM", r"lcm_drv|_dsi|_lvds|_ek79|_hd70|1024.?600|wsvga"), ("TOUCH", r"(?i)gt9\d\d|ft5\w06|gsl\d{4}|msg2\d{3}|cap_touch|goodix|focaltech|silead|mtk-tpd|tpd_|ctp"),
                  ("SENSOR", r"(?i)bma2|s62x|mmc3|akm|mma8"), ("CAM", r"(?i)\b(gc0?\d{3,4}|hi\d{3}|ov\d{4}|sp\d{4}|s5k\w+|bf\d{4})\w*mipi\w*|\b(gc|ov|hi|sp)\d{3,4}\w*raw|yuv\b"), ("PATH", r"mediatek/custom|iball82|vendor/mediatek")):
    print(f"## {name}:", " | ".join([x for x in s if re.search(pat, x)][:28])[:1800])
