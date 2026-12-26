// SPDX-License-Identifier: Apache-2.0
/*
 * Sensor library for one motion sensor behind MediaTek's "m_acc" interface.
 * Android 8.1 wants version 1.3 of the interface; MediaTek's own files of this
 * age offer 1.1, and Android's main process stops when it loads one.
 *
 * The kernel only reports changes, so this reads the current value at the
 * requested rate: a tablet lying still keeps sending its position.
 */
typedef __SIZE_TYPE__ size_t;
typedef __INT32_TYPE__ int32_t;
typedef __UINT32_TYPE__ uint32_t;
typedef __INT64_TYPE__ int64_t;
#define NULL ((void *)0)

int open(const char *path, int flags, ...);
long read(int fd, void *data, size_t size);
long write(int fd, const void *data, size_t size);
int close(int fd);
int pipe(int fds[2]);
int ioctl(int fd, int request, ...);
int snprintf(char *text, size_t size, const char *format, ...);
int strcmp(const char *a, const char *b);
struct pollfd { int fd; short events, revents; };
int poll(struct pollfd *fds, unsigned long count, int timeout);
struct timespec { long tv_sec, tv_nsec; };
int clock_gettime(int clock, struct timespec *now);
int __android_log_print(int priority, const char *tag, const char *format, ...);

#define LOG(...) __android_log_print(4, "sensors", __VA_ARGS__)
#define FAILED (-22)			/* -EINVAL */
#define CLOCK_BOOTTIME 7
#define EVIOCGNAME64 ((int)0x80404506)
#define EVIOCGABS(axis) ((int)(0x80184540 + (axis)))
#define CONTROL "/sys/class/misc/m_acc_misc/"
#define TAG(a, b, c, d) ((a) << 24 | (b) << 16 | (c) << 8 | (d))

/* layouts from Android's hardware/hardware.h and hardware/sensors.h, 32 bits */
struct sensor;
struct module {
	uint32_t tag, version;
	const char *id, *name, *author;
	const struct methods *methods;
	void *dso;
	uint32_t reserved[25];
	int (*get_list)(struct module *module, const struct sensor **list);
	int (*set_mode)(unsigned int mode);
};
struct sensor {
	const char *name, *vendor;
	int version, handle, type;
	float max_range, resolution, power;
	int32_t min_delay;
	uint32_t fifo_reserved, fifo_max;
	const char *type_name, *permission;
	int32_t max_delay;
	uint32_t flags;
	void *reserved[2];
};
struct event {
	int32_t version, sensor, type, reserved0;
	int64_t time;
	union { float data[16]; struct { int32_t what, sensor; } meta; };
	uint32_t flags, reserved1[3];
};
struct device {
	uint32_t tag, version;
	struct module *module;
	uint32_t reserved[12];
	int (*close)(struct device *dev);
	int (*activate)(struct device *dev, int handle, int enabled);
	int (*set_delay)(struct device *dev, int handle, int64_t ns);
	int (*poll)(struct device *dev, struct event *events, int count);
	int (*batch)(struct device *dev, int handle, int flags, int64_t period, int64_t latency);
	int (*flush)(struct device *dev, int handle);
	void *optional[8];		/* data injection and direct channels: none */
};
struct methods { int (*open)(struct module *module, const char *id, struct device **dev); };
_Static_assert(sizeof(struct event) == 104, "event");
_Static_assert(__builtin_offsetof(struct module, get_list) == 128, "module");
_Static_assert(__builtin_offsetof(struct device, activate) == 64, "device");
_Static_assert(sizeof(struct sensor) == 68, "sensor");

enum { HANDLE = 0, ACCELEROMETER = 1, SHORTEST_US = 10000, LONGEST_US = 1000000 };

static const struct sensor sensors[] = {{
	.name = "BMA2xx accelerometer", .vendor = "Bosch", .version = 1, .handle = HANDLE, .type = ACCELEROMETER,
	.max_range = 19.6133f, .resolution = 0.1532f, .power = 0.13f, .min_delay = SHORTEST_US,
	.type_name = "android.sensor.accelerometer", .permission = "", .max_delay = LONGEST_US,
}};

static int input = -1, wake[2] = {-1, -1};
static volatile int active, period_ms = 200;

static int control(const char *path, const char *value, size_t length)
{
	int fd = open(path, 1 /* O_WRONLY */);
	long done = fd < 0 ? -1 : write(fd, value, length);

	if (fd >= 0)
		close(fd);
	if (done < 0)
		LOG("cannot write %s to %s", value, path);
	return done < 0 ? FAILED : 0;
}

static int activate(struct device *dev, int handle, int enabled)
{
	(void)dev;
	if (handle != HANDLE || control(CONTROL "accactive", enabled ? "1" : "0", 1))
		return FAILED;
	active = enabled;
	return write(wake[1], "a", 1) == 1 ? 0 : FAILED;
}

static int set_delay(struct device *dev, int handle, int64_t ns)
{
	char text[16];
	int value = ns < SHORTEST_US * 1000LL ? SHORTEST_US * 1000 : ns > LONGEST_US * 1000LL ? LONGEST_US * 1000 : (int)ns;

	(void)dev;
	if (handle != HANDLE || control(CONTROL "accdelay", text, (size_t)snprintf(text, sizeof(text), "%d", value)))
		return FAILED;
	period_ms = value / 1000000;
	return write(wake[1], "d", 1) == 1 ? 0 : FAILED;
}

static int batch(struct device *dev, int handle, int flags, int64_t period, int64_t latency)
{
	(void)flags;
	(void)latency;
	return set_delay(dev, handle, period);
}

static int flush(struct device *dev, int handle)
{
	(void)dev;
	return handle == HANDLE && active && write(wake[1], "f", 1) == 1 ? 0 : FAILED;
}

static int64_t now(void)
{
	struct timespec t = {0, 0};

	clock_gettime(CLOCK_BOOTTIME, &t);
	return t.tv_sec * 1000000000LL + t.tv_nsec;
}

/* one event per call; waits until there is one */
static int next(struct device *dev, struct event *event, int count)
{
	static int64_t due;

	(void)dev;
	if (count < 1)
		return FAILED;
	__builtin_memset(event, 0, sizeof(*event));
	event->version = sizeof(*event);
	for (;;) {
		struct pollfd fd = {wake[0], 1 /* POLLIN */, 0};
		int64_t left = due - now();
		int wait = !active ? -1 : left <= 0 ? 0 : left > LONGEST_US * 1000LL ? period_ms : (int)left / 1000000 + 1;
		int ready = poll(&fd, 1, wait), axis;
		char what;

		if (ready > 0) {
			if (read(wake[0], &what, 1) == 1 && what == 'f') {
				event->meta.what = 1;	/* flush complete */
				event->meta.sensor = HANDLE;
				return 1;
			}
			due = now() + period_ms * 1000000LL;
			continue;
		}
		if (ready < 0 || !active)
			continue;
		due = now() + period_ms * 1000000LL;
		for (axis = 0; axis < 3; axis++) {
			int32_t value[6] = {0};

			if (ioctl(input, EVIOCGABS(axis), value) < 0)
				break;
			event->data[axis] = (float)value[0] / 1000.0f;	/* the kernel gives mm/s2 */
		}
		if (axis < 3 || (event->data[0] == 0 && event->data[1] == 0 && event->data[2] == 0))
			continue;	/* nothing measured yet */
		event->sensor = HANDLE;
		event->type = ACCELEROMETER;
		event->time = now();
		((signed char *)event->data)[12] = 3;	/* accuracy: high */
		return 1;
	}
}

static int close_device(struct device *dev)
{
	return activate(dev, HANDLE, 0);
}

static int open_device(struct module *module, const char *id, struct device **out)
{
	static struct device device;
	char path[32], name[64];
	int i;

	(void)id;
	for (i = 0; i < 32 && input < 0; i++) {
		snprintf(path, sizeof(path), "/dev/input/event%d", i);
		input = open(path, 02000000 /* O_RDONLY | O_CLOEXEC */);
		__builtin_memset(name, 0, sizeof(name));
		if (input >= 0 && (ioctl(input, EVIOCGNAME64, name) < 0 || strcmp(name, "m_acc_input"))) {
			close(input);
			input = -1;
		}
	}
	if (wake[0] < 0 && pipe(wake))
		return FAILED;
	LOG("motion sensor: %s", input < 0 ? "not found" : path);
	device = (struct device){
		.tag = TAG('H', 'W', 'D', 'T'), .version = 0x01030001, .module = module, .close = close_device,
		.activate = activate, .set_delay = set_delay, .poll = next, .batch = batch, .flush = flush,
	};
	*out = &device;
	return 0;
}

static int get_list(struct module *module, const struct sensor **list)
{
	(void)module;
	*list = sensors;
	return input < 0 ? 0 : 1;	/* Android opens the device first */
}

static int set_mode(unsigned int mode)
{
	return mode ? FAILED : 0;
}

static const struct methods methods = {open_device};

__attribute__((visibility("default"))) struct module HMI = {
	.tag = TAG('H', 'W', 'M', 'T'), .version = 1, .id = "sensors", .name = "iball_7271hd70 sensors",
	.author = "android_device_iball_7271hd70", .methods = &methods, .get_list = get_list, .set_mode = set_mode,
};
