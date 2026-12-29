// SPDX-License-Identifier: Apache-2.0
/*
 * gps [SECONDS [LIBRARY]]: opens the chip's GPS library the way Android does and prints
 * what the receiver says. Lines starting with $G are the receiver's own, so
 * the chip runs; satellites and a position need a view of the sky.
 */
typedef unsigned int u32;
typedef long long s64;

struct module { u32 tag; u32 versions; const char *id, *name, *author; struct methods *methods; };
struct device;
struct methods { int (*open)(const struct module *module, const char *id, struct device **out); };
struct interface {
	u32 size;
	int (*init)(void *callbacks);
	int (*start)(void);
	int (*stop)(void);
	void (*cleanup)(void);
	int (*inject_time)(s64 time, s64 reference, int uncertainty);
	int (*inject_location)(double latitude, double longitude, float accuracy);
	void (*delete_aiding)(u32 flags);
	int (*mode)(u32 mode, u32 recurrence, u32 interval, u32 accuracy, u32 time);
	const void *(*extension)(const char *name);
};
struct device { u32 header[16]; const struct interface *(*interface)(struct device *device); };

void *dlopen(const char *name, int flags);
void *dlsym(void *library, const char *name);
char *dlerror(void);
int printf(const char *format, ...);
int fflush(void *file);
int atoi(const char *text);
u32 sleep(u32 seconds);
void _exit(int code);
int pthread_create(long *thread, const void *attributes, void *(*run)(void *), void *data);
void __libc_init(void *args, void (*unused)(void), int (*main)(int, char **, char **), void *const *structors);

static int lines;

static void location(void *at) { printf("position received\n"); }
static void status(const u32 *s) { printf("status %u\n", s[1]); }
static void satellites(void *s) { }
static void nmea(s64 time, const char *line, int length)
{
	if (lines++ < 40)
		printf("%.*s", length, line);
	fflush(0);
}
static void capabilities(u32 c) { printf("capabilities %#x\n", c); }
static void nothing(void) { }
static long thread(const char *name, void (*start)(void *), void *data)
{
	long id = 0;

	pthread_create(&id, 0, (void *(*)(void *))(void *)start, data);
	return id;
}
static void system_info(const void *info) { }

static void *callbacks[12] = {
	(void *)sizeof(callbacks), location, status, satellites, nmea, capabilities,
	nothing, nothing, thread, nothing, system_info, satellites,
};

static int run(int argc, char **argv, char **env)
{
	void *library = dlopen(argc > 2 ? argv[2] : "/vendor/lib/hw/gps.default.so", 2);
	const struct module *module = library ? dlsym(library, "HMI") : 0;
	const struct interface *gps;
	struct device *device;

	if (!module) {
		printf("%s\n", dlerror());
		_exit(1);
	}
	fflush(0);
	printf("open: %d\n", module->methods->open(module, "gps", &device));
	gps = device->interface(device);
	printf("init: %d\n", gps->init(callbacks));
	gps->mode(0, 0, 1000, 0, 0);
	printf("start: %d\n", gps->start());
	sleep(argc > 1 ? atoi(argv[1]) : 20);
	printf("%d lines, stop: %d\n", lines, gps->stop());
	fflush(0);
	_exit(0); /* the library's cleanup() can wait forever */
	return 0;
}

__attribute__((used, section(".interp"))) static const char loader[] = "/system/bin/linker";
static void *const structors[] = { 0, 0, 0 };
__attribute__((used)) static void begin(void *args) { __libc_init(args, 0, run, structors); }
__attribute__((naked, used, visibility("default"))) void _start(void) { __asm__("mov r0, sp\n\tb begin"); }
