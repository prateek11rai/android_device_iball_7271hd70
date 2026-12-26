"""Run one shell line on the test system until it prints FIN. Usage: sh.py SECONDS 'LINE'"""
import glob, os, re, select, sys, time, tty
port=[p for p in glob.glob('/dev/cu.usbmodem*') if not p.endswith('100')][0]
fd=os.open(port,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK); tty.setraw(fd)
def rd(t: float, end: bytes, quiet: float) -> bytes:
    d=b''; s=last=time.time()
    while time.time()-s<t and end not in d and time.time()-last<quiet:
        if select.select([fd],[],[],0.2)[0]:
            try: d+=os.read(fd,65536); last=time.time()
            except OSError: break
    return d
rd(10,b'\0\0\0',1.0)
os.write(fd,(sys.argv[2]+'; echo F""IN\n').encode())
out=rd(float(sys.argv[1]),b'\nFIN',99).decode(errors='replace').replace('\r','')
print(re.sub(r'\x1b\[[0-9;]*m','',out))
