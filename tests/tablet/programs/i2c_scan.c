// SPDX-License-Identifier: Apache-2.0
/*
 * i2c_scan [BUS ADDRESS REGISTER COUNT]: lists which addresses answer on the chip's I2C buses, or reads registers.
 * Reads only. Needs a kernel with CONFIG_I2C_CHARDEV=y, which the normal one leaves out.
 */
typedef unsigned char u8;
typedef unsigned short u16;

/* timing (kHz) and extra are MediaTek's; without them the kernel reads garbage */
struct message { u16 address, flags, length; u8 *data; unsigned int timing, extra; };
struct transfer { struct message *messages; unsigned int count; };

int open(const char *path, int flags, ...);
int close(int fd);
int ioctl(int fd, int request, ...);
int printf(const char *format, ...);
int fflush(void *file);
int snprintf(char *text, unsigned int size, const char *format, ...);
long strtol(const char *text, char **end, int base);
void exit(int code);
void __libc_init(void *args, void (*unused)(void), int (*main)(int, char **, char **), void *const *structors);

static int get(int fd, u16 address, u8 reg, u8 *value)
{
	struct message m[2] = {{address, 0, 1, &reg, 100, 0}, {address, 1 /* read */, 1, value, 100, 0}};
	struct transfer t = {m, 2};

	return ioctl(fd, 0x0707 /* I2C_RDWR */, &t) == 2;
}

static int run(int argc, char **argv, char **env)
{
	char path[16];
	int bus, fd, i;
	u8 value;

	(void)env;
	if (argc == 5) {
		snprintf(path, sizeof(path), "/dev/i2c-%d", (int)strtol(argv[1], 0, 0));
		fd = open(path, 2);
		for (i = 0; i < strtol(argv[4], 0, 0); i++) {
			int reg = (int)strtol(argv[3], 0, 0) + i, ok = get(fd, (u16)strtol(argv[2], 0, 0), (u8)reg, &value);

			printf(ok ? "%02x: %02x\n" : "%02x: no answer\n", reg, value);
		}
		fflush(0);
		exit(0);
	}
	for (bus = 0; bus < 3; bus++) {
		snprintf(path, sizeof(path), "/dev/i2c-%d", bus);
		fd = open(path, 2);
		printf("bus %d:%s", bus, fd < 0 ? " cannot open" : "");
		for (i = 8; i < 0x78 && fd >= 0; i++)
			if (get(fd, (u16)i, 0, &value))
				printf(" 0x%02x (register 0 = %02x)", i, value);
		printf("\n");
		fflush(0);
		close(fd);
	}
	exit(0);
	return 0;
}

__attribute__((used, section(".interp"))) static const char loader[] = "/system/bin/linker";
static void *const structors[] = { 0, 0, 0 };
__attribute__((used)) static void begin(void *args) { __libc_init(args, 0, run, structors); }
__attribute__((naked, used, visibility("default"))) void _start(void) { __asm__("mov r0, sp\n\tb begin"); }
