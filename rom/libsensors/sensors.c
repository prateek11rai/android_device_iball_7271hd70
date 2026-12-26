// SPDX-License-Identifier: Apache-2.0
/*
 * Sensor library for one motion sensor behind MediaTek's "m_acc" interface and the S62x compass.
 * Android 8.1 wants version 1.3 of the interface; MediaTek's own files of this
 * age offer 1.1, and Android's main process stops when it loads one.
 *
 * The kernel only reports changes, so this reads the current value at the
 * requested rate: a tablet lying still keeps sending its position.
 *
 * The compass measures two directions only; compass.h works out the third and removes the
 * tablet's own magnetism. That replaces the closed helper of Android 4.2 (s62xd).
 */
#include "compass.h"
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
int __system_property_get(const char *name, char *value);
struct pollfd { int fd; short events, revents; };
int usleep(unsigned int us);
int rename(const char *from, const char *to);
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

enum { MOTION, COMPASS, SENSORS };
enum { ACCELEROMETER = 1, MAGNETIC_FIELD = 2, SHORTEST_US = 10000, LONGEST_US = 1000000 };

static const struct sensor sensors[SENSORS] = {{
	.name = "BMA2xx accelerometer", .vendor = "Bosch", .version = 1, .handle = MOTION, .type = ACCELEROMETER,
	.max_range = 19.6133f, .resolution = 0.1532f, .power = 0.13f, .min_delay = SHORTEST_US,
	.type_name = "android.sensor.accelerometer", .permission = "", .max_delay = LONGEST_US,
}, {
	.name = "S62x compass, two axes", .vendor = "Senodia", .version = 1, .handle = COMPASS, .type = MAGNETIC_FIELD,
	.max_range = 360.0f, .resolution = 0.2f, .power = 1.0f, .min_delay = 2 * SHORTEST_US,
	.type_name = "android.sensor.magnetic_field", .permission = "", .max_delay = LONGEST_US,
}};

static int input = -1, wake[2] = {-1, -1};
static volatile int active[SENSORS], period_ms[SENSORS] = {200, 200};
static volatile int accel_users;	/* the compass needs gravity too */

/* the S62x driver: commands from the kernel's linux/sensors_io.h, registers from its s62x.c */
#define S62X_WRITE ((int)0x4004830b)
#define S62X_MODE ((int)0x4002830e)
#define S62X_GET ((int)0x8006830f)
#define S62X_PROJECT ((int)0x80408315)
#define KEPT "/data/misc/iball/compass"
#define UT_PER_COUNT (5.0f / 28.0f)	/* as in the kernel driver */
#define LEAST_H 60.0f			/* the earth's horizontal field, 11 to 100 uT, in counts */
#define MOST_H 560.0f

static struct compass compass;
static int chip = -1;
static float zero[2];			/* what the chip shows without any field */
static int64_t zero_time;

static int64_t now(void)
{
	struct timespec t = {0, 0};

	clock_gettime(CLOCK_BOOTTIME, &t);
	return t.tv_sec * 1000000000LL + t.tv_nsec;
}

static void s62x_write(char reg, char value)
{
	char command[32] = {2, reg, value};

	ioctl(chip, S62X_WRITE, command);
}

static int s62x_read(int count, float *x, float *y)
{
	int i, sum[2] = {0};

	for (i = 0; i < count; i++) {
		short value[3];

		if (ioctl(chip, S62X_GET, value) < 0)
			return FAILED;
		sum[0] += value[0];
		sum[1] += value[1];
	}
	*x = (float)sum[0] / (float)count;
	*y = (float)sum[1] / (float)count;
	return 0;
}

/*
 * A pulse turns the chip's magnetic film round. The field then counts the other way, the chip's own
 * error doesn't: the middle of both readings is zero.
 */
static int s62x_start(void)
{
	float x[2], y[2];
	short mode;
	int i, k;

	s62x_write(0x35, 0x5f);
	for (i = 0; i < 2; i++) {
		mode = 0;
		ioctl(chip, S62X_MODE, &mode);
		for (k = 0; k < 6 + i; k++) {
			s62x_write(0x1a, k & 1 ? 2 : 1);	/* ends with 2, then with 1 */
			usleep(300);
		}
		mode = 1;
		ioctl(chip, S62X_MODE, &mode);
		usleep(20000);
		if (s62x_read(16, &x[i], &y[i]))
			return FAILED;
	}
	zero[0] = (x[0] + x[1]) / 2;
	zero[1] = (y[0] + y[1]) / 2;
	zero_time = now();
	return 0;
}

static void s62x_stop(void)
{
	short mode = 0;

	ioctl(chip, S62X_MODE, &mode);
	s62x_write(0x35, 0x03);
}

/* the tablet's own magnetism is kept, so that the compass is right from the start next time */
static void keep(int store)
{
	struct { uint32_t tag; float p[UNKNOWNS]; } data = {TAG('S', '6', '2', '1'), {0}};
	int fd = open(store ? KEPT ".new" : KEPT, store ? 01101 /* O_WRONLY | O_CREAT | O_TRUNC */ : 0, 0600), i;

	if (fd < 0)
		return;
	if (store) {
		__builtin_memcpy(data.p, compass.p, sizeof(data.p));
		i = write(fd, &data, sizeof(data)) == sizeof(data);
		close(fd);
		if (i)
			rename(KEPT ".new", KEPT);
		return;
	}
	if (read(fd, &data, sizeof(data)) == sizeof(data) && data.tag == TAG('S', '6', '2', '1')
	    && data.p[H] >= LEAST_H && data.p[H] <= MOST_H) {
		__builtin_memcpy(compass.p, data.p, sizeof(data.p));
		compass.good = 1;
	}
	close(fd);
}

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

static int accelerometer(int on)
{
	if (on ? accel_users++ : --accel_users)
		return 0;
	return control(CONTROL "accactive", on ? "1" : "0", 1);
}

static int activate(struct device *dev, int handle, int enabled)
{
	(void)dev;
	if (handle < 0 || handle >= SENSORS)
		return FAILED;
	enabled = !!enabled;
	if (enabled == active[handle])
		return 0;
	if (accelerometer(enabled))
		return FAILED;
	active[handle] = enabled;
	return write(wake[1], "a", 1) == 1 ? 0 : FAILED;	/* the reading thread starts and stops the compass */
}

static int set_delay(struct device *dev, int handle, int64_t ns)
{
	char text[16];
	int value = ns < SHORTEST_US * 1000LL ? SHORTEST_US * 1000 : ns > LONGEST_US * 1000LL ? LONGEST_US * 1000 : (int)ns;

	(void)dev;
	if (handle < 0 || handle >= SENSORS)
		return FAILED;
	if ((handle == MOTION || !active[MOTION]) && control(CONTROL "accdelay", text, (size_t)snprintf(text, sizeof(text), "%d", value)))
		return FAILED;
	period_ms[handle] = value / 1000000 < 20 && handle == COMPASS ? 20 : value / 1000000;
	return write(wake[1], "d", 1) == 1 ? 0 : FAILED;
}

static int batch(struct device *dev, int handle, int flags, int64_t period, int64_t latency)
{
	(void)flags;
	(void)latency;
	return set_delay(dev, handle, period);
}

static volatile int flushed[SENSORS];

static int flush(struct device *dev, int handle)
{
	(void)dev;
	if (handle < 0 || handle >= SENSORS || !active[handle])
		return FAILED;
	__atomic_add_fetch(&flushed[handle], 1, __ATOMIC_SEQ_CST);
	return write(wake[1], "f", 1) == 1 ? 0 : FAILED;
}

static int gravity(float *a)
{
	int axis;

	for (axis = 0; axis < 3; axis++) {
		int32_t value[6] = {0};

		if (ioctl(input, EVIOCGABS(axis), value) < 0)
			return 0;
		a[axis] = (float)value[0] / 1000.0f;	/* the kernel gives mm/s2 */
	}
	return a[0] != 0 || a[1] != 0 || a[2] != 0;	/* nothing measured yet */
}

static int field(float *data)
{
	static float last[3];
	static int64_t kept;
	float up[3], x, y, length, moved = 0, before = compass.p[X0] + compass.p[Y0];
	int i, trust, good = compass.good;

	if (now() - zero_time > 60000000000LL && s62x_start())	/* it drifts with the temperature */
		return 0;
	if (!gravity(up) || s62x_read(8, &x, &y))
		return 0;
	length = __builtin_sqrtf(up[0] * up[0] + up[1] * up[1] + up[2] * up[2]);
	for (i = 0; i < 3; i++) {
		moved += absolute(up[i] - last[i]);
		last[i] = up[i];
		up[i] /= length;
	}
	/* no more than a slow turn by hand */
	trust = compass_add(&compass, x - zero[0], y - zero[1], up, length > 9.3f && length < 10.3f && moved < 0.8f, LEAST_H, MOST_H, data);
	if (compass.good == 2 && before != compass.p[X0] + compass.p[Y0] && (good < 2 || now() - kept > 30000000000LL)) {
		kept = now();
		keep(1);
		LOG("compass: shift %d %d, field %d along the ground, %d down (counts), %d readings", (int)compass.p[X0], (int)compass.p[Y0],
		    (int)compass.p[H], (int)compass.p[V], compass.points);
	}
	for (i = 0; i < 3; i++)
		data[i] *= UT_PER_COUNT;
	return trust + 1;
}

/* one event per call; waits until there is one */
static int next(struct device *dev, struct event *event, int count)
{
	static int64_t due[SENSORS];
	static int measuring;

	(void)dev;
	if (count < 1)
		return FAILED;
	__builtin_memset(event, 0, sizeof(*event));
	event->version = sizeof(*event);
	for (;;) {
		struct pollfd fd = {wake[0], 1 /* POLLIN */, 0};
		int64_t left, first = LONGEST_US * 1000LL;
		int handle, which = -1, trust;
		char what;

		for (handle = 0; handle < SENSORS; handle++) {
			if (flushed[handle] > 0) {
				__atomic_sub_fetch(&flushed[handle], 1, __ATOMIC_SEQ_CST);
				event->meta.what = 1;	/* flush complete */
				event->meta.sensor = handle;
				return 1;
			}
			left = due[handle] - now();
			if (active[handle] && (which < 0 || left < first)) {
				first = left > LONGEST_US * 1000LL ? 0 : left;
				which = handle;
			}
		}
		if (measuring != active[COMPASS]) {
			measuring = !measuring;
			if (!measuring)
				s62x_stop();
			else if (s62x_start())
				LOG("the compass doesn't answer");
		}
		handle = poll(&fd, 1, which < 0 ? -1 : first <= 0 ? 0 : (int)(first / 1000000) + 1);
		if (handle > 0) {
			if (read(wake[0], &what, 1) == 1 && what == 'a')
				due[MOTION] = due[COMPASS] = 0;
			continue;
		}
		if (handle < 0 || which < 0 || first > 1000000)
			continue;
		due[which] = now() + period_ms[which] * 1000000LL;
		trust = which == COMPASS ? field(event->data) : gravity(event->data) ? 4 : 0;
		if (!trust)
			continue;
		event->sensor = which;
		event->type = sensors[which].type;
		event->time = now();
		((signed char *)event->data)[12] = (signed char)(trust - 1);
		return 1;
	}
}

static int close_device(struct device *dev)
{
	return activate(dev, COMPASS, 0) | activate(dev, MOTION, 0);
}

static int open_device(struct module *module, const char *id, struct device **out)
{
	static struct device device;
	char path[32], name[92];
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
	__builtin_memset(name, 0, sizeof(name));
	__system_property_get("ro.iball.build", name);
	if (chip < 0 && strcmp(name, "slim")) {	/* the small build has no compass */
		chip = open("/dev/msensor", 02000000);
		__builtin_memset(name, 0, sizeof(name));
		if (chip >= 0 && (ioctl(chip, S62X_PROJECT, name) < 0 || !name[0] || !name[5])) {
			close(chip);		/* no compass on this tablet */
			chip = -1;
		}
		if (chip >= 0) {
			s62x_stop();
			keep(0);
		}
	}
	LOG("motion sensor: %s, compass: %s", input < 0 ? "not found" : path, chip < 0 ? "not found" : "found");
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
	return input < 0 ? 0 : chip < 0 ? 1 : SENSORS;	/* Android opens the device first */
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
