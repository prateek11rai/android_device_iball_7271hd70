"""Reboot into recovery, collect the USB serial report, reboot back. Usage: boot_test.py LABEL [SECONDS]"""
import glob, os, select, subprocess, sys, termios, time, tty
from pathlib import Path
label=sys.argv[1]; limit=float(sys.argv[2]) if len(sys.argv)>2 else 75
out=Path(__file__).resolve().parent.parent/f'local/mtk-work/boot-{label}.log'
before=set(glob.glob('/dev/cu.usbmodem*'))
t0=time.time(); subprocess.run(['adb','reboot','recovery'],timeout=15)
port=None; left=False; seen=''
while time.time()-t0<limit:
    p={x for x in glob.glob('/dev/cu.usbmodem*') if not x.endswith('100')}
    if p: port=p.pop(); break
    st=subprocess.run(['adb','get-state'],capture_output=True,text=True).stdout.strip()
    if st!='device': left=True
    elif left: print(f'back in Android after {time.time()-t0:.0f}s without the serial port'); sys.exit(2)
    time.sleep(0.5)
if not port: print('no serial port yet'); sys.exit(1)
print(f'{port} after {time.time()-t0:.0f}s')
fd=os.open(port,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK); tty.setraw(fd); termios.tcflush(fd,termios.TCIFLUSH)
data=b''; last=time.time()
while time.time()-last<4 and time.time()-t0<limit+25:
    if select.select([fd],[],[],0.5)[0]:
        try: d=os.read(fd,65536)
        except OSError: break
        if d: data+=d; last=time.time()
out.write_bytes(data); print(len(data),'bytes in',out)
