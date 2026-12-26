import sys, hashlib, subprocess, tempfile, os
z, key = sys.argv[1:3]
d = open(z, 'rb').read(); f = d[-6:]
assert f[2:4] == b'\xff\xff'
start = f[0] | f[1] << 8; comment = f[4] | f[5] << 8
assert d[-comment-22:-comment-18] == b'PK\5\6' and d.count(b'PK\5\6', len(d)-comment-22) == 1
msg = d[:len(d)-comment-2]; sig = d[-start:-6].rstrip(b'\0') if False else d[-start:-6]
raw = sig[-256:]
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, 's'); open(p, 'wb').write(raw)
    out = subprocess.run(['openssl','pkeyutl','-verifyrecover','-pubin','-inkey',key,'-in',p,'-pkeyopt','rsa_padding_mode:pkcs1'],capture_output=True)
rec = out.stdout
print('sha256 file', hashlib.sha256(d).hexdigest())
for n in ('sha1','sha256'):
    if rec.endswith(hashlib.new(n, msg).digest()): print('SIGNATURE VALID', n); break
else: print('NOT VERIFIED', out.stderr[-300:], rec.hex()[:80])
