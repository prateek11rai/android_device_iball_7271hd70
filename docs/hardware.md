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
| Position | `x = (601 - raw_y) * 1024 / 600`, `y = raw_x * 600 / 1024` |

The chip has no storage of its own, so the driver sends it 4,917 register writes of firmware at every start.

## Other parts

| Part | Where |
|---|---|
| Volume up, volume down | Keypad matrix 0 and 1 |
| Power key | Power chip (MT6323) |
| Motion sensor | Bosch BMA2xx, I2C bus 2, address 0x18, direction 6 |
| Compass | S62x, I2C bus 2, address 0x0e |
| Cameras | OV5648, SP2529, GC0329 or GC2035; FM50AF lens |
| Headphone detection | GPIO 15 |
| GPS amplifier | GPIO 8 |
| Camera flash | GPIO 65 |
| USB host: cable detection, power | GPIO 17, GPIO 116 |

The base phone uses GPIO 9 for camera power and GPIO 118 for its speaker amplifier. Both do something else here, which is why the first kernel patch lets camera code be left out.

## Storage

MBR layout, no GPT. The first bootloader is in the eMMC's own `boot0` area.

| Area | Offset | Android 4.2 | Android 4.4 |
|---|---|---|---|
| `pro_info` | 0x100000 | same | same |
| `nvram` (IMEI, calibration) | 0x400000 | same | same |
| `protect_f` | 0x900000 | same | same |
| `boot`, `recovery` | 0x1d80000 on 4.2 | 6 MB each | 16 MB each |

Boot images are ordinary Android boot images, except that the kernel and the ramdisk each start with a 512-byte MediaTek header.

## Bootloader

`adb reboot bootloader` opens fastboot (USB `0bb4:0c01`), version 0.5. It knows `getvar`, `download`, `flash`, `continue`, `reboot`, `reboot-bootloader`, `oem p2u` and `oem reboot-recovery`. There is no `boot` command, so an image can't be started without writing it.

The usual `fastboot` tool gets one answer and then hangs, because the bootloader drops the first command after the port is opened again. `tools/fastboot_mtk.py` works around that.
