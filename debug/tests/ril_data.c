// SPDX-License-Identifier: Apache-2.0
/*
 * ril_data all|signal [LIBRARY]: tests mobile data without a SIM, a network or the real modem.
 *
 * It loads the phone library into itself and plays the modem at the other end of its serial line, with the answers
 * of the real one's kind. Prints every command that would start or end a connection, and what Android would get.
 * The network interface is the kernel's own, so its set-up is real; nothing can leave through it.
 */
typedef unsigned int u32;
struct reply { int status, retry, cid, active; const char *type, *name, *address, *dns, *gateway, *pcscf; int mtu; };
struct library { int version; void (*request)(int what, void *data, u32 size, void *token); void *more[4]; };
struct env {
	void (*complete)(void *token, int error, void *data, u32 size);
	void (*news)(int what, const void *data, u32 size);
	void (*later)(void (*call)(void *), void *with, const long *when);
	void (*ack)(void *token);
};
struct later { void (*call)(void *); void *with; long when; };

int open(const char *path, int flags, ...);
long read(int fd, void *data, u32 size);
long write(int fd, const void *data, u32 size);
int close(int fd);
int grantpt(int fd);
int unlockpt(int fd);
char *ptsname(int fd);
int tcgetattr(int fd, void *settings);
int tcsetattr(int fd, int when, const void *settings);
void cfmakeraw(void *settings);
int socket(int family, int type, int protocol);
int ioctl(int fd, int what, ...);
int printf(const char *format, ...);
int snprintf(char *to, u32 size, const char *format, ...);
int fflush(void *file);
u32 strlen(const char *text);
int strcmp(const char *a, const char *b);
int strncmp(const char *a, const char *b, u32 size);
char *strcpy(char *to, const char *from);
void *memset(void *to, int byte, u32 size);
void *malloc(u32 size);
int usleep(u32 time);
int pthread_create(long *thread, const void *how, void *(*run)(void *), void *with);
void *dlopen(const char *path, int flags);
void *dlsym(void *library, const char *name);
const char *dlerror(void);
void _exit(int code);
void __libc_init(void *args, void (*unused)(void), int (*main)(int, char **, char **), void *const *structors);

enum { POWER = 23, SETUP = 27, END = 41, LIST = 57, LIST_CHANGED = 1010 };

static const char *mode = "signal";
static int modem;
static volatile int refuse, active, done, news;

/* The library asks for its mode here first: a program's own functions come before those of Android. */
__attribute__((visibility("default"))) int __system_property_get(const char *name, char *value)
{
	strcpy(value, strcmp(name, "iball.modem.mode") ? "" : mode);
	return strlen(value);
}

static void say(const char *text)
{
	write(modem, text, strlen(text));
}

static void answer(const char *c)
{
	static const char *const shown[] = { "AT+CGATT", "AT+CGDCONT", "AT+CGPRCO", "AT+EGTYPE", "AT+CGACT", "AT+CGPADDR", "AT+CGDATA", "ATD" };
	u32 i;

	for (i = 0; i < sizeof(shown) / sizeof(*shown); i++)
		if (!strncmp(c, shown[i], strlen(shown[i])))
			printf("> %s\n", c);
	if (!strcmp(c, "AT+CGATT?"))
		say("\r\n+CGATT: 0\r\n");
	else if (!strcmp(c, "AT+CGACT?"))
		say(active ? "\r\n+CGACT: 1,1\r\n" : "\r\n+CGACT: 1,0\r\n");
	else if (!strncmp(c, "AT+CGPADDR=", 11))
		say("\r\n+CGPADDR: 1,\"192.0.2.10\"\r\n"); /* addresses that exist only in examples */
	else if (!strcmp(c, "AT+CGPRCO?"))
		say("\r\n+CGPRCO: 1,\"198.51.100.1\",\"0.0.0.0\",\"198.51.100.2\"\r\n+CGPRCO: 2,\"203.0.113.1\"\r\n");
	else if (!strncmp(c, "AT+CGACT=1", 10) && refuse) {
		say("\r\n+CME ERROR: 3105\r\n"); /* 3072 + 33: not subscribed */
		return;
	} else if (!strncmp(c, "AT+CGACT=1", 10)) {
		active = 1;
		say("\r\n+CGEV: ME PDN ACT 1\r\n");
	} else if (!strncmp(c, "AT+CGACT=0", 10))
		active = 0;
	else if (!strncmp(c, "AT+CPIN", 7)) {
		say("\r\n+CME ERROR: 10\r\n"); /* no card */
		return;
	}
	say("\r\nOK\r\n");
}

static void *play(void *unused)
{
	char command[512], c;
	u32 size = 0;

	while (read(modem, &c, 1) == 1) {
		if (c != '\r' && c != '\n' && size < sizeof(command) - 1) {
			command[size++] = c;
		} else if (size) {
			command[size] = 0;
			size = 0;
			answer(command);
		}
	}
	return 0;
}

static void show(const char *what, const struct reply *r, u32 size)
{
	if (size < sizeof(*r)) {
		printf("%s: no connection\n", what);
		return;
	}
	printf("%s: status %d, cid %d, active %d, %s %s, address %s, dns %s, gateway %s\n", what, r->status, r->cid, r->active, r->type,
	       r->name, r->address, r->dns, r->gateway);
}

static void complete(void *token, int error, void *data, u32 size)
{
	int what = (int)(long)token;

	if (what == SETUP && !error)
		show("setup", data, size);
	else if (what == LIST)
		show("list", data, size);
	else if (what == SETUP || what == END)
		printf("%s: error %d\n", what == SETUP ? "setup" : "end", error);
	done = 1;
}

static void on_news(int what, const void *data, u32 size)
{
	if (what == LIST_CHANGED) {
		show("news", data, size);
		news = 1;
	}
}

static void *run_later(void *with)
{
	struct later *l = with;

	usleep(l->when);
	l->call(l->with);
	return 0;
}

static void later(void (*call)(void *), void *with, const long *when)
{
	struct later *l = malloc(sizeof(*l));
	long thread;

	l->call = call;
	l->with = with;
	l->when = when ? when[0] * 1000000 + when[1] : 0;
	pthread_create(&thread, 0, run_later, l);
}

static void ack(void *token) { }

static void wait_for(volatile int *what)
{
	int i;

	for (i = 0; i < 100 && !*what; i++)
		usleep(50000);
	if (!*what)
		printf("no answer\n");
	*what = 0;
}

static void ask(const struct library *l, int what, void *data, u32 size)
{
	l->request(what, data, size, (void *)(long)what);
	wait_for(&done);
}

static void interface(void)
{
	struct { char name[16]; union { short flags; unsigned char address[16]; } u; } r;
	int fd = socket(2, 2, 0), up;

	memset(&r, 0, sizeof(r));
	strcpy(r.name, "ccmni0");
	up = ioctl(fd, 0x8913, &r) ? -1 : r.u.flags & 1; /* SIOCGIFFLAGS */
	memset(&r.u, 0, sizeof(r.u));
	if (ioctl(fd, 0x8915, &r)) /* SIOCGIFADDR */
		memset(&r.u, 0, sizeof(r.u));
	printf("ccmni0: %s, %d.%d.%d.%d\n", up < 0 ? "missing" : up ? "up" : "down", r.u.address[4], r.u.address[5], r.u.address[6], r.u.address[7]);
	close(fd);
}

static int run(int argc, char **argv, char **envp)
{
	static const struct env env = { complete, on_news, later, ack };
	const struct library *(*start)(const struct env *, int, char **);
	const struct library *l;
	char line[64], settings[256];
	char *args[] = { "rild", "-d", line, 0 };
	const char *data[] = { "5", "0", "internet", "user", "secret", "1", "IP" };
	const char *bad[] = { "5", "0", "x\",\"y", "", "", "0", "IP" };
	const char *first[] = { "1", "0" };
	int on = 1;
	long thread;
	void *lib;

	if (argc > 1)
		mode = argv[1];
	modem = open("/dev/ptmx", 2 | 0400);
	if (modem < 0 || grantpt(modem) || unlockpt(modem))
		return printf("no serial line\n"), 1;
	snprintf(line, sizeof(line), "%s", ptsname(modem));
	tcgetattr(modem, settings);
	cfmakeraw(settings);
	tcsetattr(modem, 0, settings);
	lib = dlopen(argc > 2 ? argv[2] : "/vendor/lib/libmodem-ril.so", 2);
	start = lib ? dlsym(lib, "RIL_Init") : 0;
	if (!start)
		return printf("%s\n", dlerror()), 1;
	pthread_create(&thread, 0, play, 0);
	l = start(&env, 3, args);
	if (!l)
		return printf("the library doesn't start\n"), 1;
	usleep(3000000);
	ask(l, POWER, &on, sizeof(on));
	ask(l, SETUP, data, sizeof(data));
	interface();
	if (!strcmp(mode, "all")) {
		ask(l, LIST, 0, 0);
		ask(l, END, first, sizeof(first));
		interface();
		refuse = 1;
		ask(l, SETUP, data, sizeof(data));
		refuse = 0;
		ask(l, SETUP, bad, sizeof(bad));
		ask(l, SETUP, data, sizeof(data));
		active = 0;
		news = 0;
		say("\r\n+CGEV: NW DEACT \"IP\",\"192.0.2.10\",1\r\n");
		wait_for(&news);
		interface();
	}
	printf("end\n");
	return 0;
}

static int all(int argc, char **argv, char **envp)
{
	int code = run(argc, argv, envp);

	fflush(0);
	_exit(code); /* the library's threads still run */
	return code;
}

__attribute__((used, section(".interp"))) static const char loader[] = "/system/bin/linker";
static void *const structors[] = { 0, 0, 0 };
__attribute__((used)) static void begin(void *args) { __libc_init(args, 0, all, structors); }
__attribute__((naked, used, visibility("default"))) void _start(void) { __asm__("mov r0, sp\n\tb begin"); }
