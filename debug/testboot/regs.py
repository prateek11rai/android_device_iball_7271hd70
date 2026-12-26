"""Dump display, clock and PMIC registers from the test system. Usage: regs.py OUT"""
import glob, os, re, select, sys, termios, time, tty
from pathlib import Path
R=[(0xF0000000,0x0,0x180),(0xF0005B00,0x0,0x40),(0xF0005CC0,0,0x10),(0xF0010000,0,0x90),(0xF0209000,0,0x300),
   (0xF4000000,0,0x140),(0xF4007000,0,0x140),(0xF4008000,0,0x60),(0xF400A000,0,0xD0),(0xF400D000,0,0xB0),(0xF400E000,0,0x60)]
port=[p for p in glob.glob('/dev/cu.usbmodem*') if not p.endswith('100')][0]
fd=os.open(port,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK); tty.setraw(fd)
def run(cmd: str, end: str, limit: float) -> str:
    os.write(fd,(cmd+'\n').encode()); d=b''; t=time.time()
    while time.time()-t<limit and end.encode() not in d.replace(cmd.encode(),b''):
        if select.select([fd],[],[],0.3)[0]:
            try: d+=os.read(fd,65536)
            except OSError: break
    return d.decode(errors='replace')
def quiet() -> None:
    last=time.time()
    while time.time()-last<1.5:
        if select.select([fd],[],[],0.3)[0]:
            if os.read(fd,65536): last=time.time()
quiet()
run('(n=0; while [ $n -lt 120 ]; do touch /tmp/alive; sleep 30; n=$((n+1)); done) & mount -t debugfs d /sys/kernel/debug 2>/dev/null; echo O""K1','OK1',5)
run("r() { a=$1; while [ $a -lt $2 ]; do echo regr:$(printf %x $a) > /sys/kernel/debug/dispsys; cat /sys/kernel/debug/dispsys | grep regr; a=$((a+4)); done; }; echo O\"\"K2",'OK2',5)
out=''
for b,s,e in R:
    out+=run(f'r {b+s} {b+e}; echo D""ONE{b:x}',f'DONE{b:x}',12)
regs=re.findall(r'regr: 0x([0-9A-F]{8}) = 0x([0-9A-F]{8})',out)
Path(sys.argv[1]).write_text(''.join(f'{a} {v}\n' for a,v in regs)); print(len(regs),'registers of',sum((e-s)//4 for _,s,e in R))
if not regs: print(out[:800])
