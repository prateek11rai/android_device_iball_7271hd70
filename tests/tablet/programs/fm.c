// SPDX-License-Identifier: Apache-2.0
/*
 * fm: turns the FM radio on without the app, tunes from 87.5 to 108 MHz and prints how strong each channel is.
 * fm TENTHS: tunes to that channel, for example 1041 for 104.1 MHz, and records 2 seconds of it the way the app
 * does. Prints the level, and how much of it is high-pitched: an empty channel's noise has 8 % on this chip.
 * The headphone cable is the antenna. Without one all channels look alike, but the chip still has to answer.
 * 104.0 and 104.1 look strong then: that is four times the tablet's own 26 MHz clock, not a station.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

/* As in the kernel's fmradio/inc/fm_main.h and fm_ioctl.h; the size in the number is a pointer's. */
struct tune { u8 error, band, space, side; u16 channel; }; /* in 100 kHz */
#define FM(number) (0xc0000000 | sizeof(void *) << 16 | 0xf5 << 8 | (number))
enum { POWER_UP = FM(0), POWER_DOWN = FM(1), TUNE = FM(2), VOLUME = FM(4), MUTE = FM(6), GET_STRENGTH = FM(7), CHIP = FM(10) };

int open(const char *name, int flags);
int close(int file);
int ioctl(int file, u32 command, void *data);
int atoi(const char *text);
void _exit(int code);
/* Not exit(): a sound or video thread may still run while that takes the libraries apart. */
#define END(code) do { fflush(0); _exit(code); } while (0)
int printf(const char *format, ...);
int fflush(void *file);
void __libc_init(void *args, void (*unused)(void), int (*main)(int, char **, char **), void *const *structors);

/* android::AudioRecord and String16, declared here by hand. Large enough for both. */
struct text { void *data; };
void text_new(struct text *text, const char *from) __asm__("_ZN7android8String16C1EPKc");
void record_new(void *record, u32 source, u32 rate, u32 format, u32 channels, const struct text *who, u32 frames,
		void *callback, void *user, u32 every, int session, int transfer, int flags, u32 uid, int pid, void *attributes)
	__asm__("_ZN7android11AudioRecordC1E14audio_source_tj14audio_format_tjRKNS_8String16EjPFviPvS6_ES6_j15audio_session_"
		"tNS0_13transfer_typeE19audio_input_flags_tjiPK18audio_attributes_t");
int record_start(void *record, int event, int session)
	__asm__("_ZN7android11AudioRecord5startENS_11AudioSystem12sync_event_tE15audio_session_t");
int record_read(void *record, void *to, u32 size, _Bool wait) __asm__("_ZN7android11AudioRecord4readEPvjb");

static int listen(int file, int channel)
{
	enum { RATE = 44100, TUNER = 1998, STEREO = 0xc, PCM16 = 1 };
	static u32 record[2048];
	static short heard[4 * RATE];
	struct tune tune = { 0, 1, 1, 0, channel };
	double total = 0, hiss = 0;
	struct text who;
	int volume = 15, mute = 0, got = 0, n = 0, i, peak = 0;

	ioctl(file, TUNE, &tune);
	ioctl(file, VOLUME, &volume);
	ioctl(file, MUTE, &mute);
	text_new(&who, "fm");
	record_new(record, TUNER, RATE, PCM16, STEREO, &who, RATE / 2, 0, 0, 0, 0, 0, 0, -1, -1, 0);
	if (record_start(record, 0, 0)) {
		printf("FAIL  Android doesn't record from the tuner\n");
		return 1;
	}
	while (got < (int)sizeof(heard) && (n = record_read(record, (char *)heard + got, sizeof(heard) - got, 1)) > 0)
		got += n;
	for (i = got / 8; i < got / 2 - 2; i += 2) { /* one side, without the start */
		double next = heard[i + 2] - heard[i];

		total += (double)heard[i] * heard[i];
		hiss += next * next;
		if (heard[i] > peak)
			peak = heard[i];
	}
	n = got / 4 - got / 16;
	printf("%s  %d.%d MHz: %d bytes, level %d, peak %d, hiss %d %%\n", got && peak ? "PASS" : "FAIL", channel / 10,
	       channel % 10, got, n ? (int)(total / n) : 0, peak, total > 0 ? (int)(100 * hiss / total) : 0);
	return !(got && peak);
}

static int test(int channel)
{
	struct tune tune = { 0, 1, 1, 0, 980 };
	int file = open("/dev/fm", 2), at, strength, sum = 0, count = 0, best = -999, best_at = 0, failed = 0, off = 0;
	u16 chip = 0;

	if (file < 0 || ioctl(file, POWER_UP, &tune) < 0) {
		printf("FAIL  the radio doesn't start\n");
		return 1;
	}
	ioctl(file, CHIP, &chip);
	printf("chip %#x is on\n", chip);
	if (channel) {
		failed = listen(file, channel);
		ioctl(file, POWER_DOWN, &off);
		END(failed);
	}
	for (at = 875; at <= 1080; at++) {
		tune.channel = at;
		strength = -999;
		if (ioctl(file, TUNE, &tune) < 0 || ioctl(file, GET_STRENGTH, &strength) < 0) {
			failed++;
			continue;
		}
		printf("%s%d.%d %d", (at - 875) % 10 ? "  " : "\n", at / 10, at % 10, strength);
		sum += strength;
		count++;
		if (strength > best) {
			best = strength;
			best_at = at;
		}
	}
	ioctl(file, POWER_DOWN, &off);
	close(file);
	printf("\n%s  %d channels answered, %d did not; average %d dBm, strongest %d.%d MHz with %d dBm\n",
	       count > 200 ? "PASS" : "FAIL", count, failed, count ? sum / count : 0, best_at / 10, best_at % 10, best);
	return count <= 200;
}

static int run(int argc, char **argv, char **env) { return test(argc > 1 ? atoi(argv[1]) : 0); }

__attribute__((used, section(".interp"))) static const char loader[] = "/system/bin/linker";
static void *const structors[] = { 0, 0, 0 };
__attribute__((used)) static void begin(void *args) { __libc_init(args, 0, run, structors); }
__attribute__((naked, used, visibility("default"))) void _start(void) { __asm__("mov r0, sp\n\tb begin"); }
