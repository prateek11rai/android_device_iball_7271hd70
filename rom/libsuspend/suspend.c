// SPDX-License-Identifier: Apache-2.0
/*
 * libsuspend for a kernel with Android's old "early suspend": writing "mem"
 * switches the screen off and lets the chip sleep, "on" brings it back.
 * Android 8.1's own version never writes "on".
 */
typedef __SIZE_TYPE__ size_t;

int open(const char *path, int flags, ...);
long read(int fd, void *data, size_t size);
long write(int fd, const void *data, size_t size);
int close(int fd);
int __android_log_print(int priority, const char *tag, const char *format, ...);

static int request(const char *state, size_t length)
{
	int fd = open("/sys/power/state", 1 /* O_WRONLY */);
	long done = fd < 0 ? -1 : write(fd, state, length);

	if (fd >= 0)
		close(fd);
	__android_log_print(done < 0 ? 6 : 4, "libsuspend", "%s: %s", state, done < 0 ? "failed" : "ok");
	return done < 0 ? -1 : 0;
}

int autosuspend_enable(void)
{
	return request("mem", 3);
}

int autosuspend_disable(void)
{
	char answer[16];
	int result = request("on", 2);
	int fd = open("/sys/power/wait_for_fb_wake", 0 /* O_RDONLY */);

	/* returns once the display takes pictures again */
	if (fd >= 0) {
		read(fd, answer, sizeof(answer));
		close(fd);
	}
	return result;
}

void set_wakeup_callback(void (*callback)(_Bool success))
{
	(void)callback;	/* nothing to report: the kernel sleeps by itself */
}
