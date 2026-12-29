# Hardware

Read from the running tablet and from the kernel in the official Android 4.4 firmware (3.4.67). Board name: `iball82_6122`.

## Screen

The chip's parallel output (DPI) goes to an MT8193 bridge, which drives the LVDS panel `kd070d23-40na-a16`.

| | |
|---|---|
| Size | 1024 x 600, RGB888 |
| Horizontal | sync 10, back porch 155, front porch 155 |
| Vertical | sync 3, back porch 13, front porch 12 |
| Bridge | MT8193, I2C bus 0, address 0x1d, 400 kHz |
| Power pins | GPIO 48, 57, 118 |
| Panel reset | GPIO 119 |
| Bridge bus clock | GPIO 147 (mode 1 awake, held low asleep) |

## Touch

| | |
|---|---|
| Chip | Silead GSLx680, I2C bus 0, address 0x40 |
| Interrupt | GPIO 9, rising edge |
| Reset, power | GPIO 10, GPIO 112 |
| Position | The chip counts in panel pixels, 1024 x 600 |

The chip has no storage of its own, so the driver sends it 4,917 register writes of firmware at every start. The stock Android 4.2 and 4.4 kernels send the same ones.

The 4.2 driver passes positions on unchanged, and so does the new one. The 4.4 driver turns them a quarter (`x = (601 - raw_y) * 1024 / 600`, `y = raw_x * 600 / 1024`); Android 8.1 already turns them with the picture.

## Other parts

| Part | Where |
|---|---|
| Volume up, volume down | GPIO 75 and GPIO 167, pulled up, each key shorts its pin to ground (keypad codes 0 and 1). The power chip's reset line is Home in the stock 4.2 kernel and volume down in the 4.4 one; no button is known to use it |
| Power key | Power chip (MT6323) |
| Motion sensor | Bosch BMA222E (ID 0xF8), I2C bus 2, address 0x18, direction 6 in the stock kernel, no switched supply. Stock Android counts the upright tablet as its normal position (`ro.sf.hwrotation=270`); the port counts the wide one, so it needs direction 5. The stock driver accepts chip IDs 0x03, 0xF8 and 0xF9 |
| Compass | S62x, I2C bus 2, address 0x0e, ID registers 0x00 = 0x21 and 0x01 = 0x10. Two axes only. Direction 6 in the stock kernel, 5 here, like the motion sensor |
| Other sensors in the same model | iBall's 4.4 kernel can also drive two more motion sensors (MC3xxx, BMA222) and another compass (ST480), so some tablets may have them. The port drives only the ones above, the ones in the tablet it was made on |
| Cameras | See [below](#cameras) |
| Battery | One lithium cell for **4.20 V**, about 2900 mAh by the stock kernels' tables. Those kernels charge it with 500 mA from a USB port and 900 mA from a wall charger. The base phone's has 1500 mAh and takes 4.35 V, so never use its `cust_charging.h` |
| Processor | 598 to 1300 MHz at 1.15 to 1.25 V. No MT6333 power chip, so nothing below 1.15 V |
| Headphone detection | GPIO 15 |
| GPS | In the MT6627 radio chip, reached through `/dev/stpgps`; amplifier on GPIO 8 |
| Camera light | One LED on GPIO 65, on or off |
| USB host: cable detection, power | GPIO 17, GPIO 116 |

The stock panel driver says that it has a serial control link (DBI), and never uses it. The new one says none, because this kernel would set the link up before the display registers are mapped, and stop.

The base phone uses GPIO 9 for camera power and GPIO 118 for its speaker amplifier. Both do something else here, which is why the first kernel change lets camera code be left out.

## Cameras

The stock kernel knows four chips and asks for them in this order. The test tablet has the GC2035 at the back and the GC0329 at the front.

| Chip | ID | Address | Connection |
|---|---|---|---|
| OV5648 | 0x5648 | | MIPI, raw pictures, FM50AF lens at 0x18 |
| GC0329 | 0xC0 | 0x62 | Parallel |
| GC2035 | 0x2035 | 0x78 | MIPI |
| SP2529 | 0x25 | | MIPI |

| | Back | Front |
|---|---|---|
| Reset | GPIO 80 | GPIO 82 |
| Power-down | GPIO 83 | GPIO 81 |

All are on I2C bus 1. Supplies of the power chip: `VCAM_IO`, `VCAMA`, `VCAMD`, and `VCAM_AF` for the lens. `python3 tests/tablet/check.py cameras` says which chips are there.

The pictures come out along the wide tablet. iBall's files say 90 and 270 degrees, because their Android counts the upright tablet as normal; LineageOS counts the wide one, so `rom/assemble.py` sets both to 0.

## Storage

MBR layout, no GPT. The first bootloader is in the eMMC's own `boot0` area; `boot1` is empty.

| Area | Offset on 4.2 | Size on 4.2 | Android 4.4 |
|---|---|---|---|
| `pro_info` | 0x100000 | 3 MB | same |
| `nvram` (IMEI, calibration) | 0x400000 | 5 MB | same |
| `protect_f`, `protect_s` | 0x900000, 0x1300000 | 10 MB each | same |
| `uboot` | 0x1d20000 | 384 KB | |
| `boot`, `recovery` | 0x1d80000, 0x2380000 | 6 MB each | 16 MB each |
| `misc` | 0x2f80000 | 512 KB | |
| Android's own partitions | from 0x3d80000 | | |

MediaTek's tables count from another origin: there the user area starts at 0x1400000, on 4.2 and 4.4 alike. The kernel has to know that value (`MBR_START_ADDRESS_BYTE`), and the base phone's is different.

Boot images are ordinary Android boot images, except that the kernel and the ramdisk each start with a 512-byte MediaTek header.

## Bootloader

`adb reboot bootloader` opens fastboot (USB `0bb4:0c01`), version 0.5. It knows `getvar`, `download`, `flash`, `continue`, `reboot`, `reboot-bootloader`, `oem p2u` and `oem reboot-recovery`. There is no `boot` command, and `flash recovery` is refused ("partition 'recovery' not support flash"). The table inside the bootloader does allow `boot`; that was never tried.

`adb reboot recovery` starts the recovery slot once. The next restart goes back to Android.

The bootloader starts a 10 second watchdog before it hands over to a kernel, and passes machine number 6582.

The usual `fastboot` tool gets one answer and then hangs, because the bootloader drops the first command after the port is opened again. `uv run install/fastboot_mtk.py` works around that.

## Modem

It is inside the main chip and runs its own system. The kernel loads it from `/etc/firmware/modem_1_wg_n.img` and has 22 MB of memory reserved for it. Four things have to fit, or it stops itself with an `ASSERT` in the kernel log:

| What | Why |
|---|---|
| The firmware of the Android version the tablet came with | Settings made by 4.2 don't fit the firmware of 4.4: `nvram_io.c` line 1760 |
| The tablet's own settings in `/data/nvram/md` | IMEI and radio calibration. They exist only on the tablet and in its backup |
| `/protect_f` and `/protect_s` | SIM lock data. Without them it stops when the radio is turned on: `nvram_io.c` line 1192. A copy is enough; the original areas need not be opened |
| `ccci_fsd` running | Reads and writes those files for the modem |

`ccci_mdinit` does the start handshake. Two minutes later it maps chip registers through `/dev/Vcodec`, and the tablet resets at that moment. Stopped right after the handshake, the modem kept running and the tablet stayed up: 13 minutes, 24 of 24 signal readings answered. Only one `ccci_fsd` may run, a second one crashes the modem. `/sys/kernel/ccci/boot` says 2 when the modem is ready, and `/dev/ttyC0` then takes AT commands.

All of this happens by itself:

| Part | What it does |
|---|---|
| `install/modem.py` | `--signal-only` and `--all` choose what the phone library lets through. With a backup it copies firmware, settings and SIM lock data from the tablet's own backup to `/data/modem` and `/data/nvram/md`. `install.py --backup` does the same during an installation |
| `rom/system/etc/iball/modem.sh` | Starts the modem before Android, stops `ccci_mdinit`, then starts Android's phone service. After two crashes during the start it leaves 3G off; `modem.py --on` turns it on again |
| `rom/libril` | Connects Android's own `rild` to the modem: Google's reference library, with this modem's differences and a gate for `--signal-only` |

The kernel looks for the firmware in `/custom/etc/firmware` first, which leads to `/data/modem/firmware`. Without the files Android starts like on a tablet without 3G.

Some answers of this modem: `+CREG: 3, area, cell, kind, cause` is a refusal, and cause 2 means that the operator doesn't know the SIM. It says so once and then reports state 0. `+EIND: 16` names the network it listens to. `AT+COPS=?` takes 18 seconds. MediaTek's own phone library (`vendor/lib/mtk-ril.so`) can't be used, because it speaks to Android 7; its text shows which commands the modem knows.

## Writing without root

iBall signed Android 4.2 with the public test keys from Google's Android source. An app signed with those keys may run as Android's `system` user, and that user may read and write `/dev/block/mmcblk0`. `install/storage_app` uses this. It answers only adb and root, and writes only inside the recovery slot.

It also means that any app could do the same, so don't install apps you don't trust on the stock Android 4.2.

## Log of a failed start

The 4.2 kernel keeps its log in on-chip memory at 0x0010dc00, which survives a restart, and shows the previous one as `/proc/last_kmsg`. Kernel change 9 writes the new kernel's log there in the same format.

| Offset | Content |
|---|---|
| 0x00 | Signature 0x43474244 |
| 0x04, 0x08 | Start, bytes used |
| 0x14 | Entries in a second, binary log; must be 0 |
| 0xe4 | Text, 0x1b18 bytes, used as a ring |

## Checking the screen without looking at it

`/sys/kernel/debug/dispsys` reads and writes display registers: write `regr:ADDRESS` or `regw:ADDRESS=VALUE` (hex, virtual addresses), then read the file. On a black screen, go from the panel backwards:

| Question | How |
|---|---|
| Is the backlight lit? | Switch it between 255 and 0 and read `/sys/devices/platform/battery/FG_Battery_CurrentConsumption`, at least 10 seconds after each change. It moves by thousands. The scale differs between the two kernels, so compare only within one |
| Do the bridge and the panel work? | `regw:f400d04c=41` makes the display controller draw its own colour bars. This one needs eyes |
| Is the picture black before it gets there? | Clear the histogram (`f400a07c`, 1 then 0), wait a second, read `f400a100` (darkest) to `f400a17c` (brightest). The full screen is 0x96000 pixels |

The layer mixer (`f4007000`) takes new values only between `regw:f400e024=1` and `regw:f400e024=0`. Without that, a register reads back as changed while the screen still uses the old value.
