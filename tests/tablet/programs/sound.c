// SPDX-License-Identifier: Apache-2.0
/*
 * sound [HERTZ]: plays a tone (1000 by default) and records at the same time,
 * then prints how loud that pitch is before, during and after it. Shows that
 * speaker and microphone both work without anyone listening. Uses OpenSL ES,
 * declared here by hand (no NDK).
 */
typedef unsigned int u32;
typedef const struct object **Object;
struct object {
	u32 (*realize)(Object self, u32 async);
	u32 (*resume)(Object self, u32 async);
	u32 (*get_state)(Object self, u32 *state);
	u32 (*get_interface)(Object self, const void *id, void *out);
};
typedef const struct engine **Engine;
struct engine {
	void *led, *vibra;
	u32 (*player)(Engine self, Object *out, void *source, void *sink, u32 n, const void **ids, const u32 *required);
	u32 (*recorder)(Engine self, Object *out, void *source, void *sink, u32 n, const void **ids, const u32 *required);
	void *midi, *listener, *group;
	u32 (*mix)(Engine self, Object *out, u32 n, const void **ids, const u32 *required);
};
typedef const struct state **State;		/* play and record both start with the setter */
struct state { u32 (*set)(State self, u32 state); };
typedef const struct queue **Queue;
struct queue { u32 (*enqueue)(Queue self, const void *data, u32 size); };

extern const void *SL_IID_ENGINE, *SL_IID_PLAY, *SL_IID_RECORD, *SL_IID_ANDROIDSIMPLEBUFFERQUEUE;
u32 slCreateEngine(Object *out, u32 options, const void *o, u32 n, const void **ids, const u32 *required);
int printf(const char *format, ...);
int fflush(void *file);
int usleep(u32 us);
int atoi(const char *text);
double sin(double x);
double cos(double x);
void _exit(int code);
/* Not exit(): a sound or video thread may still run while that takes the libraries apart. */
#define END(code) do { fflush(0); _exit(code); } while (0)
void __libc_init(void *args, void (*unused)(void), int (*main)(int, char **, char **), void *const *structors);

enum { RATE = 44100, SECOND = RATE, SKIP = RATE / 4 };
static short tone[SECOND], heard[3 * SECOND];
static double step;				/* of the tone, in radians per sample */

#define TRY(call) do { u32 r = (call); if (r) { printf("%s: error %u\n", #call, r); END(1); } } while (0)

/* power at the tone's pitch and in total, as mean squares (Goertzel) */
static void level(const char *when, const short *s, int n)
{
	double c = 2 * cos(step), a = 0, b = 0, total = 0;
	int i, peak = 0;

	for (i = 0; i < n; i++) {
		double next = s[i] + c * a - b;

		b = a;
		a = next;
		total += (double)s[i] * s[i];
		if (s[i] > peak)
			peak = s[i];
	}
	printf("%s: tone %u, everything %u, peak %d\n", when,
	       (u32)((a * a + b * b - c * a * b) * 2 / n / n), (u32)(total / n), peak);
}

static int run(int argc, char **argv, char **env)
{
	u32 format[] = { 2, 1, RATE * 1000, 16, 16, 4, 2 }, buffers[] = { 0x800007BD, 1 };
	u32 mic[] = { 3, 1, 0xffffffff, 0 }, yes[] = { 1 };
	void *out_locator[2], *source[] = { buffers, format }, *sink[] = { out_locator, 0 }, *in[] = { mic, 0 };
	const void *ids[] = { SL_IID_ANDROIDSIMPLEBUFFERQUEUE };
	Object engine_object, mix, player, recorder;
	Engine engine;
	State play, record;
	Queue play_queue, record_queue;
	int i;

	step = 6.283185307 * (argc > 1 ? atoi(argv[1]) : 1000) / RATE;
	for (i = 0; i < SECOND; i++)
		tone[i] = 6000 * sin(i * step);
	TRY(slCreateEngine(&engine_object, 0, 0, 0, 0, 0));
	TRY((*engine_object)->realize(engine_object, 0));
	TRY((*engine_object)->get_interface(engine_object, SL_IID_ENGINE, &engine));
	TRY((*engine)->mix(engine, &mix, 0, 0, 0));
	TRY((*mix)->realize(mix, 0));
	out_locator[0] = (void *)4;
	out_locator[1] = mix;
	TRY((*engine)->player(engine, &player, source, sink, 1, ids, yes));
	TRY((*player)->realize(player, 0));
	TRY((*player)->get_interface(player, SL_IID_PLAY, &play));
	TRY((*player)->get_interface(player, SL_IID_ANDROIDSIMPLEBUFFERQUEUE, &play_queue));
	TRY((*engine)->recorder(engine, &recorder, in, source, 1, ids, yes));
	TRY((*recorder)->realize(recorder, 0));
	TRY((*recorder)->get_interface(recorder, SL_IID_RECORD, &record));
	TRY((*recorder)->get_interface(recorder, SL_IID_ANDROIDSIMPLEBUFFERQUEUE, &record_queue));
	TRY((*record_queue)->enqueue(record_queue, heard, sizeof(heard)));
	TRY((*record)->set(record, 3));
	usleep(1300000);
	TRY((*play_queue)->enqueue(play_queue, tone, sizeof(tone)));
	TRY((*play)->set(play, 3));
	usleep(2200000);
	for (i = 0; i < 12; i++) {
		static const char *const when[] = { "0.00 s", "0.25 s", "0.50 s", "0.75 s", "1.00 s", "1.25 s",
						    "1.50 s", "1.75 s", "2.00 s", "2.25 s", "2.50 s", "2.75 s" };
		level(when[i], heard + i * SKIP, SKIP);
	}
	END(0);
	return 0;
}

__attribute__((used, section(".interp"))) static const char loader[] = "/system/bin/linker";
static void *const structors[] = { 0, 0, 0 };
__attribute__((used)) static void begin(void *args) { __libc_init(args, 0, run, structors); }
__attribute__((naked, used, visibility("default"))) void _start(void) { __asm__("mov r0, sp\n\tb begin"); }
