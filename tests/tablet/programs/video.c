// SPDX-License-Identifier: Apache-2.0
/*
 * video FILE [CODEC]: decodes a film as fast as it can and prints pictures per second and a check of the pictures.
 * The brightness of 8 x 8 fields of some pictures is printed too, so that two codecs can be compared.
 * video encode WIDTH HEIGHT CODEC FILE: encodes 90 made-up pictures and writes the raw H.264 stream.
 */
typedef unsigned int u32;
typedef unsigned char u8;
typedef long long s64;
struct extractor;
struct codec;
struct format;
struct info { int offset, size; s64 time; u32 flags; };

struct extractor *AMediaExtractor_new(void);
int AMediaExtractor_setDataSourceFd(struct extractor *e, int fd, s64 offset, s64 length);
u32 AMediaExtractor_getTrackCount(struct extractor *e);
struct format *AMediaExtractor_getTrackFormat(struct extractor *e, u32 track);
int AMediaExtractor_selectTrack(struct extractor *e, u32 track);
int AMediaExtractor_readSampleData(struct extractor *e, u8 *data, u32 room);
s64 AMediaExtractor_getSampleTime(struct extractor *e);
_Bool AMediaExtractor_advance(struct extractor *e);
struct format *AMediaFormat_new(void);
_Bool AMediaFormat_getString(struct format *f, const char *name, const char **out);
_Bool AMediaFormat_getInt32(struct format *f, const char *name, int *out);
void AMediaFormat_setInt32(struct format *f, const char *name, int value);
void AMediaFormat_setString(struct format *f, const char *name, const char *value);
const char *AMediaFormat_toString(struct format *f);
struct codec *AMediaCodec_createCodecByName(const char *name);
struct codec *AMediaCodec_createDecoderByType(const char *type);
int AMediaCodec_configure(struct codec *c, struct format *f, void *window, void *crypto, u32 flags);
int AMediaCodec_start(struct codec *c);
int AMediaCodec_stop(struct codec *c);
int AMediaCodec_delete(struct codec *c);
int AMediaCodec_dequeueInputBuffer(struct codec *c, s64 wait);
u8 *AMediaCodec_getInputBuffer(struct codec *c, u32 i, u32 *room);
int AMediaCodec_queueInputBuffer(struct codec *c, u32 i, long offset, u32 size, unsigned long long time, u32 flags);
int AMediaCodec_dequeueOutputBuffer(struct codec *c, struct info *info, s64 wait);
u8 *AMediaCodec_getOutputBuffer(struct codec *c, u32 i, u32 *room);
struct format *AMediaCodec_getOutputFormat(struct codec *c);
int AMediaCodec_releaseOutputBuffer(struct codec *c, u32 i, _Bool show);

int open(const char *path, int flags, ...);
long write(int fd, const void *data, u32 size);
s64 lseek64(int fd, s64 offset, int from);
int printf(const char *format, ...);
int fflush(void *file);
int strcmp(const char *a, const char *b);
int strncmp(const char *a, const char *b, u32 n);
int atoi(const char *text);
struct timespec { long s, ns; };
int clock_gettime(int clock, struct timespec *t);
void _exit(int code);
/* Not exit(): a sound or video thread may still run while that takes the libraries apart. */
#define END(code) do { fflush(0); _exit(code); } while (0)
void __libc_init(void *args, void (*unused)(void), int (*main)(int, char **, char **), void *const *structors);

/* The codec's answers arrive on threads that a plain program has to start itself. */
void process_self(void **out) __asm__("_ZN7android12ProcessState4selfEv");
void process_threads(void *process) __asm__("_ZN7android12ProcessState15startThreadPoolEv");

enum { END = 4, FORMAT_CHANGED = -2 };

static s64 now(void) { struct timespec t; clock_gettime(1, &t); return t.s * 1000000LL + t.ns / 1000; }

static void picture(const u8 *y, int stride, int width, int height, int number)
{
	int i, k, a, b;

	printf("picture %d:", number);
	for (i = 0; i < 8; i++)
		for (k = 0; k < 8; k++) {
			u32 sum = 0, n = 0;

			for (a = i * height / 8; a < (i + 1) * height / 8; a += 3)
				for (b = k * width / 8; b < (k + 1) * width / 8; b += 3, n++)
					sum += y[a * stride + b];
			printf(" %u", sum / n);
		}
	printf("\n");
}

static void encode(int argc, char **argv)
{
	int width = atoi(argv[2]), height = atoi(argv[3]), fd = open(argv[5], 01101, 0644), in = 0, out = 0, i, k, bytes = 0, error;
	struct codec *c = AMediaCodec_createCodecByName(argv[4]);
	struct format *f = AMediaFormat_new();
	struct info info;
	u32 room;
	s64 start;

	(void)argc;
	AMediaFormat_setString(f, "mime", "video/avc");
	AMediaFormat_setInt32(f, "width", width);
	AMediaFormat_setInt32(f, "height", height);
	AMediaFormat_setInt32(f, "bitrate", 4000000);
	AMediaFormat_setInt32(f, "frame-rate", 30);
	AMediaFormat_setInt32(f, "i-frame-interval", 1);
	AMediaFormat_setInt32(f, "color-format", 0x7f420888 /* any planar 4:2:0 */);
	if (!c || (error = AMediaCodec_configure(c, f, 0, 0, 1)) || (error = AMediaCodec_start(c))) {
		printf("cannot start %s: %d\n", argv[4], c ? error : 0);
		END(1);
	}
	start = now();
	for (;;) {
		i = in <= 90 ? AMediaCodec_dequeueInputBuffer(c, 2000) : -1;
		if (i >= 0) {
			u8 *data = AMediaCodec_getInputBuffer(c, (u32)i, &room);

			for (k = 0; data && in < 90 && k < width * height * 3 / 2 && k < (int)room; k++)
				data[k] = k < width * height ? (u8)((k % width + k / width + in * 4) & 0xff) : 128;
			AMediaCodec_queueInputBuffer(c, (u32)i, 0, in < 90 ? (u32)(width * height * 3 / 2) : 0, (unsigned long long)in * 33333, in < 90 ? 0 : END);
			in++;
		}
		i = AMediaCodec_dequeueOutputBuffer(c, &info, 2000);
		if (i == FORMAT_CHANGED)
			printf("format: %s\n", AMediaFormat_toString(AMediaCodec_getOutputFormat(c)));
		if (i >= 0) {
			u8 *data = AMediaCodec_getOutputBuffer(c, (u32)i, &room);

			bytes += info.size;
			out += info.size > 0 && !(info.flags & 2);
			write(fd, data + info.offset, (u32)info.size);
			AMediaCodec_releaseOutputBuffer(c, (u32)i, 0);
			if (info.flags & END)
				break;
		}
		if (now() - start > 15000000)
			break;
	}
	printf("%s: %d of 90 pictures, %d bytes, %.1f a second\n", argv[4], out, bytes, out * 1e6 / (double)(now() - start));
	AMediaCodec_stop(c);
	AMediaCodec_delete(c);
	fflush(0);
	END(0);
}

static int run(int argc, char **argv, char **env)
{
	void *process;
	struct extractor *e = AMediaExtractor_new();
	struct format *f = 0;
	struct codec *c;
	struct info info;
	const char *type = "";
	int fd, i, error = 0, done = 0, pictures = 0, stride = 0, width = 0, height = 0, color = 0;
	u32 track, room;
	s64 start;

	(void)env;
	process_self(&process);
	process_threads(process);
	if (argc == 6 && !strcmp(argv[1], "encode"))
		encode(argc, argv);
	fd = argc > 1 ? open(argv[1], 0) : -1;
	if (fd < 0) {
		printf("cannot open the file\n");
		fflush(0);
		END(1);
	}
	AMediaExtractor_setDataSourceFd(e, fd, 0, lseek64(fd, 0, 2));
	for (track = 0; track < AMediaExtractor_getTrackCount(e); track++) {
		f = AMediaExtractor_getTrackFormat(e, track);
		if (AMediaFormat_getString(f, "mime", &type) && !strncmp(type, "video/", 6))
			break;
	}
	AMediaExtractor_selectTrack(e, track);
	c = argc > 2 ? AMediaCodec_createCodecByName(argv[2]) : AMediaCodec_createDecoderByType(type);
	if (!c || (error = AMediaCodec_configure(c, f, 0, 0, 0)) || (error = AMediaCodec_start(c))) {
		printf("cannot start the decoder for %s: %d\n", type, error);
		fflush(0);
		END(1);
	}
	AMediaFormat_getInt32(f, "width", &width);
	AMediaFormat_getInt32(f, "height", &height);
	stride = width;
	start = now();
	for (;;) {
		i = done ? -1 : AMediaCodec_dequeueInputBuffer(c, 2000);
		if (i >= 0) {
			u8 *data = AMediaCodec_getInputBuffer(c, (u32)i, &room);
			int size = AMediaExtractor_readSampleData(e, data, room);

			done = size < 0;
			AMediaCodec_queueInputBuffer(c, (u32)i, 0, done ? 0 : (u32)size, done ? 0 : (unsigned long long)AMediaExtractor_getSampleTime(e), done ? END : 0);
			AMediaExtractor_advance(e);
		}
		i = AMediaCodec_dequeueOutputBuffer(c, &info, 2000);
		if (i == FORMAT_CHANGED) {
			struct format *o = AMediaCodec_getOutputFormat(c);

			printf("format: %s\n", AMediaFormat_toString(o));
			AMediaFormat_getInt32(o, "stride", &stride);
			AMediaFormat_getInt32(o, "color-format", &color);
		}
		if (i >= 0) {
			u8 *data = AMediaCodec_getOutputBuffer(c, (u32)i, &room);

			if (info.size > 0 && pictures++ % 60 == 0 && data)
				picture(data + info.offset, stride, width, height, pictures - 1);
			AMediaCodec_releaseOutputBuffer(c, (u32)i, 0);
			if (info.flags & END)
				break;
		}
		if (now() - start > 15000000) {
			printf("gave up after 15 seconds\n");
			break;
		}
	}
	printf("%s %s: %d pictures, %.1f a second, color 0x%x\n", argc > 2 ? argv[2] : "default codec", type, pictures, pictures * 1e6 / (double)(now() - start), color);
	fflush(0);
	if (now() - start > 15000000)
		END(1); /* a stuck codec can't be stopped either */
	AMediaCodec_stop(c);
	AMediaCodec_delete(c);
	END(0);
	return 0;
}

__attribute__((used, section(".interp"))) static const char loader[] = "/system/bin/linker";
static void *const structors[] = { 0, 0, 0 };
__attribute__((used)) static void begin(void *args) { __libc_init(args, 0, run, structors); }
__attribute__((naked, used, visibility("default"))) void _start(void) { __asm__("mov r0, sp\n\tb begin"); }
