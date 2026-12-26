// SPDX-License-Identifier: Apache-2.0
/*
 * cameras: asks each camera chip the kernel knows for its ID, in the back and the front position.
 * It takes no picture. Tablets of this model can carry different chips.
 * Run it while Android's camera service is stopped. Needs no libraries:
 *   clang --target=armv7a-linux-androideabi -ffreestanding -fno-builtin -mcpu=cortex-a7 -marm -Os -fno-pic -c cameras.c
 *   arm-none-eabi-ld -static -s -Ttext=0x100000 -e _start -o cameras cameras.o
 */
typedef unsigned int u32;

#define SENSOR_CLOCK_48M	0x40046B0E	/* ISP_SENSOR_FREQ_CTRL */
#define SENSOR_SELECT		0xC0086923	/* KDIMGSENSORIOC_X_SET_DRIVER */
#define SENSOR_CHECK		0x0000691E	/* KDIMGSENSORIOC_T_CHECK_IS_ALIVE */

static long call(long nr, long a, long b, long c, long d, long e, long f)
{
	register long r7 __asm__("r7") = nr, r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c;
	register long r3 __asm__("r3") = d, r4 __asm__("r4") = e, r5 __asm__("r5") = f;

	__asm__ volatile("svc 0" : "+r"(r0) : "r"(r7), "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5) : "memory");
	return r0;
}

static long io(long file, u32 command, void *data) { return call(54, file, (long)command, (long)data, 0, 0, 0); }
static long open(const char *path) { return call(5, (long)path, 2, 0, 0, 0, 0); }

static void say(const char *text)
{
	int length = 0;

	while (text[length])
		length++;
	call(4, 1, (long)text, length, 0, 0, 0);
}

/* The same steps as MediaTek's library: 48 MHz source, divided by two. */
static int start_clock(void)
{
	long isp = open("/dev/camera-isp");
	u32 source = 1;
	volatile u32 *r;

	if (isp < 0)
		return -1;
	r = (volatile u32 *)call(192, 0, 0x10000, 3, 1, isp, 0x15000);
	if ((u32)r > 0xfffff000u)
		return -1;
	io(isp, SENSOR_CLOCK_48M, &source);
	r[0x8000 / 4] |= 0x400;
	r[0x8304 / 4] = 1 << 16 | 1;
	r[0x8300 / 4] = (r[0x8300 / 4] & ~0xb0000047u) | 0xa0000001;
	r[0x4410 / 4] |= 1;
	return 0;
}

__attribute__((used)) static void run(void)
{
	static const char *const names[] = { "OV5648", "GC0329", "GC2035", "SP2529" };
	long sensors = open("/dev/kd_camera_hw");
	u32 position, i;

	if (sensors < 0 || start_clock()) {
		say("cannot open the camera devices\n");
		call(1, 1, 0, 0, 0, 0, 0);
	}
	for (position = 1; position <= 2; position++)
		for (i = 0; i < 4; i++) {
			u32 driver[2] = { position << 16 | i, 0 };
			long error = io(sensors, SENSOR_SELECT, driver);

			if (!error)
				error = io(sensors, SENSOR_CHECK, 0);
			say(position == 1 ? "back  " : "front ");
			say(names[i]);
			say(error ? "  -\n" : "  found\n");
		}
	call(1, 0, 0, 0, 0, 0, 0);
}

__attribute__((naked, noreturn)) void _start(void)
{
	__asm__("bl run\n");
}
