import sys, subprocess
tl, br, out = sys.argv[1:4]
L = open(tl).read().split('\n'); B = 4096
def rng(s: str) -> list[tuple[int, int]]:
    n = list(map(int, s.split(',')))[1:]; return list(zip(n[::2], n[1::2]))
p = subprocess.Popen(['brotli','-dc',br], stdout=subprocess.PIPE); mx = 0
with open(out,'wb') as o:
    for l in L[4:]:
        if not l: continue
        c, r = l.split(' ')[:2]
        for a, b in rng(r):
            mx = max(mx, b)
            if c == 'new':
                o.seek(a*B); left = (b-a)*B
                while left:
                    d = p.stdout.read(min(left, 1<<20)); assert d; o.write(d); left -= len(d)
    o.truncate(mx*B)
assert p.stdout.read(1) == b''
print('blocks', mx, mx*B)
