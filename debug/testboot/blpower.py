"""Does the backlight draw power? Switches it and reads the battery gauge. Usage: blpower.py OUT"""
import subprocess, sys
from pathlib import Path
P='/sys/class/power_supply/battery'
cmd=(f"cd {P}; for l in 255 0 255 0 255; do echo $l > /sys/class/leds/lcd-backlight/brightness; sleep 5; "
     "echo \"B $l $(cat BatteryAverageCurrent InstatVolt batt_vol voltage_now ChargerVoltage 2>/dev/null | tr '\\n' ' ') "
     "$(cat /sys/devices/platform/battery_meter/FG_Current /sys/devices/platform/battery/FG_Battery_CurrentConsumption 2>/dev/null | tr '\\n' ' ')\"; done; cd /; echo FIN")
import os,glob,select,time,tty
port=[p for p in glob.glob('/dev/cu.usbmodem*') if not p.endswith('100')][0]
fd=os.open(port,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK); tty.setraw(fd)
def rd(t: float, end: bytes=b'\0\0') -> bytes:
    d=b''; s=time.time()
    while time.time()-s<t and end not in d:
        if select.select([fd],[],[],0.3)[0]:
            try: d+=os.read(fd,65536)
            except OSError: break
    return d
rd(2); os.write(fd,f'ls {P} /sys/devices/platform/battery_meter /sys/devices/platform/battery\n'.encode()); a=rd(2)
os.write(fd,(cmd+'\n').encode()); b=rd(35,b'\nFIN')
t=(a+b).decode(errors='replace').replace('\r',''); Path(sys.argv[1]).write_text(t); print(t)
