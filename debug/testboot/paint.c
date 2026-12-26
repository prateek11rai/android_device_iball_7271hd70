// SPDX-License-Identifier: Apache-2.0
/*
 * Shows on the screen what the touch panel and the keys report: a white square
 * under every finger, a block along the top for each key. Also prints every
 * event as text, for the log. No C library, like install/storage_app.
 *
 *   paint TOUCH_EVENT_DEVICE KEY_EVENT_DEVICE
 */

typedef unsigned int u32;
typedef unsigned short u16;

enum { SYS_exit = 1, SYS_read = 3, SYS_write = 4, SYS_open = 5, SYS_poll = 168, SYS_mmap2 = 192 };
enum { WIDTH = 1024, HEIGHT = 600, PAGE_LINES = 608, PAGES = 3, FINGER = 12, BLOCK = 60 };
enum { EV_KEY = 1, EV_ABS = 3, ABS_X = 0, ABS_Y = 1, ABS_MT_X = 0x35, ABS_MT_Y = 0x36 };

struct event { u32 seconds, micros; u16 type, code; int value; };
struct pollfd { int fd; short events, revents; };

static u32 *screen;

static long call(long number, long a, long b, long c, long d, long e, long f)
{
	register long r0 asm("r0") = a;
	register long r1 asm("r1") = b;
	register long r2 asm("r2") = c;
	register long r3 asm("r3") = d;
	register long r4 asm("r4") = e;
	register long r5 asm("r5") = f;
	register long r7 asm("r7") = number;

	asm volatile("svc 0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5), "r"(r7) : "memory");
	return r0;
}

static void box(int left, int top, int width, int height, u32 colour)
{
	for (int page = 0; page < PAGES; page++)
		for (int y = top < 0 ? 0 : top; y < top + height && y < HEIGHT; y++)
			for (int x = left < 0 ? 0 : left; x < left + width && x < WIDTH; x++)
				screen[(page * PAGE_LINES + y) * WIDTH + x] = colour;
}

static char *number(char *at, u32 value)
{
	char digits[10];
	int count = 0;

	do {
		digits[count++] = '0' + value % 10;
		value /= 10;
	} while (value);
	while (count)
		*at++ = digits[--count];
	*at++ = ' ';
	return at;
}

static void print(const struct event *event)
{
	char line[64], *at = line;

	at = number(at, event->seconds);
	at = number(at, event->type);
	at = number(at, event->code);
	at = number(at, (u32)event->value);
	at[-1] = '\n';
	call(SYS_write, 1, (long)line, at - line, 0, 0, 0);
}

/* Volume up, volume down and power get the first three places, other keys the fourth. */
static void show_key(const struct event *event)
{
	int place = event->code == 115 ? 0 : event->code == 114 ? 1 : event->code == 116 ? 2 : 3;

	box(200 + place * 170, 20, 120, BLOCK, event->value ? 0xFF00FF00 : 0xFF0080FF);
}

static void handle(const struct event *event)
{
	static int x = -1, y = -1;

	if (event->type == 0 && event->code == 0) {
		if (x >= 0 && y >= 0)
			box(x - FINGER / 2, y - FINGER / 2, FINGER, FINGER, 0xFFFFFFFF);
		x = y = -1;
		return;
	}
	print(event);
	if (event->type == EV_ABS && (event->code == ABS_X || event->code == ABS_MT_X))
		x = event->value;
	else if (event->type == EV_ABS && (event->code == ABS_Y || event->code == ABS_MT_Y))
		y = event->value;
	else if (event->type == EV_KEY && event->code < 0x100)
		show_key(event);
}

static void run(char **args)
{
	struct pollfd inputs[2];
	struct event events[16];
	int fb = call(SYS_open, (long)"/dev/fb0", 2, 0, 0, 0, 0);

	screen = (u32 *)call(SYS_mmap2, 0, PAGES * PAGE_LINES * WIDTH * 4, 3, 1, fb, 0);
	if (fb < 0 || (u32)screen > 0xFFFFF000)
		call(SYS_exit, 1, 0, 0, 0, 0, 0);
	for (int i = 0; i < 2; i++) {
		inputs[i].fd = call(SYS_open, (long)args[1 + i], 0, 0, 0, 0, 0);
		inputs[i].events = 1;
	}
	/* Grey frames mark the places for the keys. */
	for (int place = 0; place < 3; place++) {
		box(196 + place * 170, 16, 128, BLOCK + 8, 0xFF808080);
		box(200 + place * 170, 20, 120, BLOCK, 0xFF000000);
	}
	while (call(SYS_poll, (long)inputs, 2, -1, 0, 0, 0) > 0)
		for (int i = 0; i < 2; i++) {
			long size;

			if (!(inputs[i].revents & 1))
				continue;
			size = call(SYS_read, inputs[i].fd, (long)events, sizeof(events), 0, 0, 0);
			for (int n = 0; n < size / (long)sizeof(events[0]); n++)
				handle(&events[n]);
		}
	call(SYS_exit, 1, 0, 0, 0, 0, 0);
}

__attribute__((used)) static void enter(long *stack)
{
	run((char **)(stack + 1));
}

/* The kernel puts the argument count and the arguments on the stack. */
__attribute__((naked, noreturn)) void _start(void)
{
	asm volatile("mov r0, sp\n bl enter\n");
}
