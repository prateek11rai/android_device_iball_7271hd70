"""Blink the backlight on the tablet for 10 minutes, 22 s per step, logging the gauge to /tmp/bl."""
import glob, os, select, time, tty
port=[p for p in glob.glob('/dev/cu.usbmodem*') if not p.endswith('100')][0]
fd=os.open(port,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK); tty.setraw(fd)
def rd(t: float) -> bytes:
    d=b''; s=time.time()
    while time.time()-s<t:
        if select.select([fd],[],[],0.3)[0]:
            try: d+=os.read(fd,65536)
            except OSError: break
    return d
rd(2)
os.write(b'' and 0 or fd,b"(n=0; while [ $n -lt 14 ]; do for l in 255 0; do echo $l > /sys/class/leds/lcd-backlight/brightness; sleep 22; echo $l $(cat /sys/devices/platform/battery/FG_Battery_CurrentConsumption /sys/class/power_supply/battery/InstatVolt /sys/class/power_supply/battery/ChargerVoltage /sys/class/power_supply/battery/BatteryAverageCurrent) >> /tmp/bl; done; n=$((n+1)); done; echo 255 > /sys/class/leds/lcd-backlight/brightness) > /dev/null 2>&1 &\n")
print(rd(2).decode(errors='replace')[-200:])
