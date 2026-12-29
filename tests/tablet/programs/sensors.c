// SPDX-License-Identifier: Apache-2.0
/*
 * sensors [SECONDS [LIBRARY]]: opens the sensor library the way Android does and prints what comes from
 * each sensor, two lines a second at most. Works while Android runs: the motion sensor stays on for it.
 */
typedef unsigned int u32;
typedef long long s64;

struct sensor { const char *name, *vendor; int version, handle, type; float range, resolution, power; int rest[9]; };
struct event { int version, sensor, type, zero; s64 time; float data[16]; u32 flags, more[3]; };
struct module;
struct device {
	u32 head[15];
	int (*close)(struct device *dev);
	int (*activate)(struct device *dev, int handle, int enabled);
	int (*set_delay)(struct device *dev, int handle, s64 ns);
	int (*poll)(struct device *dev, struct event *events, int count);
	int (*batch)(struct device *dev, int handle, int flags, s64 period, s64 latency);
	int (*flush)(struct device *dev, int handle);
};
struct module {
	u32 head[5];
	int (**open)(struct module *module, const char *id, struct device **dev);
	u32 more[26];
	int (*list)(struct module *module, const struct sensor **list);
};

void *dlopen(const char *name, int flags);
void *dlsym(void *library, const char *name);
char *dlerror(void);
int printf(const char *format, ...);
int fflush(void *file);
int atoi(const char *text);
void exit(int code);
void __libc_init(void *args, void (*unused)(void), int (*main)(int, char **, char **), void *const *structors);

static int run(int argc, char **argv, char **env)
{
	void *library = dlopen(argc > 2 ? argv[2] : "/vendor/lib/hw/sensors.mt6582.so", 2);
	struct module *module = library ? dlsym(library, "HMI") : 0;
	const struct sensor *list;
	struct device *dev;
	struct event event;
	s64 first = 0, shown[4] = {0};
	int i, count, seen[4] = {0}, seconds = argc > 1 ? atoi(argv[1]) : 5;

	if (!module || (*module->open)(module, "poll", &dev)) {
		printf("cannot open: %s\n", dlerror());
		exit(1);
	}
	count = module->list(module, &list);
	for (i = 0; i < count; i++) {
		printf("%d: %s, type %d\n", list[i].handle, list[i].name, list[i].type);
		dev->batch(dev, i, 0, 50000000, 0);
		printf("on: %d, flush: %d\n", dev->activate(dev, i, 1), dev->flush(dev, i));
	}
	while (count) {
		if (dev->poll(dev, &event, 1) != 1)
			continue;
		if (!event.type) {
			printf("flushed\n");
			continue;
		}
		if (!first)
			first = event.time;
		seen[event.sensor & 3]++;
		if (event.time - shown[event.sensor & 3] > 500000000 ) {
			shown[event.sensor & 3] = event.time;
			printf("%d: %7.2f %7.2f %7.2f  trust %d\n", event.sensor, (double)event.data[0], (double)event.data[1], (double)event.data[2], ((signed char *)event.data)[12]);
		}
		if (event.time - first > seconds * 1000000000LL)
			break;
	}
	for (i = 0; i < count; i++) {
		printf("%d: %d values, off: %d\n", i, seen[i], list[i].type == 1 ? 0 : dev->activate(dev, i, 0));
	}
	fflush(0);
	exit(0);
	return 0;
}

__attribute__((used, section(".interp"))) static const char loader[] = "/system/bin/linker";
static void *const structors[] = { 0, 0, 0 };
__attribute__((used)) static void begin(void *args) { __libc_init(args, 0, run, structors); }
__attribute__((naked, used, visibility("default"))) void _start(void) { __asm__("mov r0, sp\n\tb begin"); }
