"""Read the test system's report and run shell commands. Usage: serial_cmd.py LOG [COMMAND...]"""
import glob, os, select, sys, termios, time, tty
from pathlib import Path
port=[p for p in glob.glob('/dev/cu.usbmodem*') if not p.endswith('100')][0]
fd=os.open(port,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK); tty.setraw(fd)
def read(quiet: float, limit: float) -> bytes:
    data=b''; last=start=time.time()
    while time.time()-last<quiet and time.time()-start<limit:
        if select.select([fd],[],[],0.3)[0]:
            try: d=os.read(fd,65536)
            except OSError: break
            if d: data+=d; last=time.time()
    return data
text=read(2.5,20)
for c in sys.argv[2:]:
    os.write(fd,(c+'\n').encode()); text+=read(1.5,15)
Path(sys.argv[1]).write_bytes(text); print(len(text),'bytes')
