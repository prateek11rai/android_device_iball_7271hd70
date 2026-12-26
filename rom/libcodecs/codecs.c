// SPDX-License-Identifier: Apache-2.0
/*
 * What MediaTek's video decoder (libMtkOmxVdec.so) expects from MediaTek's changed Android and doesn't find
 * in LineageOS: libgui_ext, libmmprofile and libmhalImageCodec, and three functions with another shape in
 * Android 8.1. rom/assemble.py lets the decoder load this library in place of the three.
 *
 * It also stands between the decoder and three libraries: the driver (libvcodecdrv.so), which is one MediaTek
 * release newer and answers two questions differently, and the two that handle pictures for the screen, see
 * below. And it gives the encoder (libMtkOmxVenc.so) clean memory. rom/assemble.py puts an x in place of the first letter of those calls, so that they end up here.
 */
typedef __UINT32_TYPE__ u32;
typedef __INT64_TYPE__ s64;
struct handle;
struct rect;

#define INVALID_OPERATION (-38)
#define AS(name) __asm__(name) __attribute__((visibility("default")))

/* The function got an unsigned usage. */
int mapper_lock_new(void *mapper, const struct handle *buffer, u32 usage, const struct rect *bounds, void **out)
	__asm__("_ZN7android19GraphicBufferMapper4lockEPK13native_handlejRKNS_4RectEPPv");
int mapper_lock(void *mapper, const struct handle *buffer, int usage, const struct rect *bounds, void **out)
	AS("_ZN7android19GraphicBufferMapper4lockEPK13native_handleiRKNS_4RectEPPv");
int mapper_lock(void *mapper, const struct handle *buffer, int usage, const struct rect *bounds, void **out)
{
	return mapper_lock_new(mapper, buffer, (u32)usage, bounds, out);
}

int acquire_load(const volatile int *at) AS("android_atomic_acquire_load");
int acquire_load(const volatile int *at) { return __atomic_load_n(at, __ATOMIC_ACQUIRE); }

/*
 * How far playback is, asked while the decoder decides whether it needs a higher priority. The player that
 * knew it is gone since Android 7. "At the start" means: no hurry.
 */
void current_time(void *player, s64 *us) AS("_ZN7android13AwesomePlayer24mtk_omx_get_current_timeEPx");
void current_time(void *player, s64 *us) { (void)player; *us = 0; }

/* A shared pool for scaled pictures. The decoder uses its own memory when there is none. */
u32 pool_lock AS("_ZN7android9SingletonINS_20GuiExtClientProducerEE5sLockE");
u32 pool_lock;
void *pool_instance AS("_ZN7android9SingletonINS_20GuiExtClientProducerEE9sInstanceE");
void *pool_instance;
void *pool_new(void *pool) AS("_ZN7android20GuiExtClientProducerC1Ev");
void *pool_new(void *pool) { return pool; }
int pool_alloc(void *pool, u32 usage, u32 width, u32 height, u32 *id) AS("_ZN7android20GuiExtClientProducer5allocEjjjPj");
int pool_alloc(void *pool, u32 usage, u32 width, u32 height, u32 *id)
{
	(void)pool; (void)usage; (void)width; (void)height; (void)id;
	return INVALID_OPERATION;
}
int pool_free(void *pool, u32 id) AS("_ZN7android20GuiExtClientProducer4freeEj");
int pool_free(void *pool, u32 id) { (void)pool; (void)id; return 0; }

/* JPEG inside a video: the chip's picture decoder isn't used, 0 means failed. */
int jpeg(int what, void *in, void *out) AS("mHalJpeg");
int jpeg(int what, void *in, void *out) { (void)what; (void)in; (void)out; return 0; }

/* MediaTek's time measurements. */
#define NOTHING(name) int name(void) AS(#name); int name(void) { return 0; }
NOTHING(MMProfileRegisterEvent)
NOTHING(MMProfileEnableEvent)
NOTHING(MMProfileFindEvent)
NOTHING(MMProfileLogMetaStringEx)

/*
 * Memory for the encoder. It hands out settings whose size it never filled in. Android refuses them
 * unless the memory happened to be empty, so that recording failed now and then.
 */
void *calloc(u32 count, u32 size);
void *new_clean(u32 size) AS("xZnwj");
void *new_clean(u32 size) { return calloc(1, size ? size : 1); }

/* How many pictures the decoder keeps. The driver says yes and answers nothing; the decoder then takes over 200. */
enum { MPEG4 = 0x40, H263 = 0x80, ASK_FORMAT = 1, PICTURE_INFO = 4, PICTURES_KEPT = 0x16 };
int driver_get(void *driver, u32 what, void *in, u32 *out) __asm__("eVDecDrvGetParam");
int get(void *driver, u32 what, void *in, u32 *out) AS("xVDecDrvGetParam");
int get(void *driver, u32 what, void *in, u32 *out)
{
	u32 picture[16] = { 0 }, blocks, kept = 16;

	if (what != PICTURES_KEPT)
		return driver_get(driver, what, in, out);
	/* As many as H.264 level 4.1 allows for this size, at most 16. */
	if (driver_get(driver, PICTURE_INFO, 0, picture) == 0) {
		blocks = (picture[0] + 15) / 16 * ((picture[1] + 15) / 16);
		if (blocks > 32768 / 16)
			kept = blocks < 32768 / 4 ? 32768 / blocks : 4;
	}
	*out = kept;
	return 0;
}

/* The decoder asks for MPEG-4 and H.263 level 23, the driver counts to 16. */
int driver_can(u32 what, u32 *in, u32 *out) __asm__("eVDecDrvQueryCapability");
int can(u32 what, u32 *in, u32 *out) AS("xVDecDrvQueryCapability");
int can(u32 what, u32 *in, u32 *out)
{
	if (what == ASK_FORMAT && in && (in[0] == MPEG4 || in[0] == H263) && in[2] > 16)
		in[2] = 16;
	return driver_can(what, in, out);
}

/*
 * Pictures for the screen. The decoder writes MediaTek's block format, which only the overlay can show: apps
 * that draw video with the GPU, and screenshots, stay green. rom/assemble.py turns on a mode that nobody used:
 * the decoder keeps its own pictures and has the chip's converter copy each one to the screen's buffer as YV12.
 * It then assumes that lines follow each other without a gap, and the converter only knows the other order of
 * the two colour planes. So remember the shape of each screen buffer and correct the target.
 */
#define YV12 0x32315659
#define ALIGN16(x) (((x) + 15) & ~15u)
enum { BUFFER_STRIDE = 0xc, BUFFER_LINES = 0xd, BUFFER_SIZE = 0xe, BUFFER_FORMAT = 0xf };
struct shape { void *owner; u32 stride, lines; };
static struct shape buffers[256], threads[16]; /* by address, and what a thread is working on */
static int busy;

static void lock(void) { while (__atomic_exchange_n(&busy, 1, __ATOMIC_ACQUIRE)) __asm__("yield"); }
static void unlock(void) { __atomic_store_n(&busy, 0, __ATOMIC_RELEASE); }

static void remember(struct shape *list, int count, void *owner, struct shape shape)
{
	struct shape *slot = 0;
	int i;

	lock();
	for (i = 0; i < count && !(slot && slot->owner == owner); i++)
		if (list[i].owner == owner || (!slot && !list[i].owner))
			slot = &list[i];
	if (slot) {
		*slot = shape;
		slot->owner = shape.stride ? owner : 0;
	}
	unlock();
}

static struct shape recall(struct shape *list, int count, void *owner)
{
	struct shape found = { 0, 0, 0 };
	int i;

	lock();
	for (i = 0; i < count; i++)
		if (list[i].owner == owner)
			found = list[i];
	unlock();
	return found;
}
#define REMEMBER(list, owner, shape) remember(list, sizeof(list) / sizeof(*(list)), owner, shape)
#define RECALL(list, owner) recall(list, sizeof(list) / sizeof(*(list)), owner)
#define THREAD __builtin_thread_pointer()
static const struct shape none;

/* The decoder asks for a screen buffer's size and maps it right after that. */
int gralloc_extra_query(const struct handle *buffer, int what, void *out);
int buffer_query(const struct handle *buffer, int what, void *out) AS("xralloc_extra_query");
int buffer_query(const struct handle *buffer, int what, void *out)
{
	struct shape shape = none;
	u32 format = 0;

	if (what == BUFFER_SIZE && !gralloc_extra_query(buffer, BUFFER_FORMAT, &format) && format == YV12
	    && !gralloc_extra_query(buffer, BUFFER_STRIDE, &shape.stride)
	    && !gralloc_extra_query(buffer, BUFFER_LINES, &shape.lines))
		REMEMBER(threads, THREAD, shape);
	return gralloc_extra_query(buffer, what, out);
}

void *ion_mmap(int ion, void *at, u32 size, int protection, int flags, int fd, long offset);
void *buffer_map(int ion, void *at, u32 size, int protection, int flags, int fd, long offset) AS("xon_mmap");
void *buffer_map(int ion, void *at, u32 size, int protection, int flags, int fd, long offset)
{
	void *mapped = ion_mmap(ion, at, size, protection, flags, fd, offset);

	if (mapped != (void *)-1)
		REMEMBER(buffers, mapped, RECALL(threads, THREAD));
	REMEMBER(threads, THREAD, none);
	return mapped;
}

int ion_munmap(int ion, void *at, u32 size);
int buffer_unmap(int ion, void *at, u32 size) AS("xon_munmap");
int buffer_unmap(int ion, void *at, u32 size)
{
	REMEMBER(buffers, at, none);
	return ion_munmap(ion, at, size);
}

/* Planes by address and by the hardware's address. The second function lets the converter map memory itself. */
int target(void *blit, void **at, void **mapped, u32 *size, u32 planes) __asm__("_ZN12DpBlitStream12setDstBufferEPPvS1_Pjj");
int target_plain(void *blit, void **at, u32 *size, u32 planes) __asm__("_ZN12DpBlitStream12setDstBufferEPPvPjj");
int set_target(void *blit, void **at, void **mapped, u32 *size, u32 planes) AS("xZN12DpBlitStream12setDstBufferEPPvS1_Pjj");
int set_target(void *blit, void **at, void **mapped, u32 *size, u32 planes)
{
	struct shape shape = RECALL(buffers, at[0]);
	u32 i, plane = 0;

	if (!shape.stride)
		return target_plain(blit, at, size, planes);
	REMEMBER(threads, THREAD, shape); /* for set_shape() */
	size[0] = shape.stride * shape.lines;
	size[1] = size[2] = ALIGN16(shape.stride / 2) * (shape.lines / 2);
	for (i = 2; i; i--) { /* YV12: brightness, red, blue. The converter wants blue first */
		plane += i == 2 ? size[0] : size[1];
		at[i] = (char *)at[0] + plane;
		mapped[i] = (char *)mapped[0] + plane;
	}
	return target(blit, at, mapped, size, planes);
}

int shape_real(void *blit, int width, int height, int stride, int stride_colour, int colour, int profile, int interlace,
	       void *crop, int secure, int flush)
	__asm__("_ZN12DpBlitStream12setDstConfigEiiii13DP_COLOR_ENUM15DP_PROFILE_ENUM17DpInterlaceFormatP6DpRect8DpSecureb");
int set_shape(void *blit, int width, int height, int stride, int stride_colour, int colour, int profile, int interlace,
	      void *crop, int secure, int flush)
	AS("xZN12DpBlitStream12setDstConfigEiiii13DP_COLOR_ENUM15DP_PROFILE_ENUM17DpInterlaceFormatP6DpRect8DpSecureb");
int set_shape(void *blit, int width, int height, int stride, int stride_colour, int colour, int profile, int interlace,
	      void *crop, int secure, int flush)
{
	struct shape shape = RECALL(threads, THREAD);

	if (shape.stride) {
		stride = shape.stride;
		stride_colour = ALIGN16(shape.stride / 2);
		REMEMBER(threads, THREAD, none);
	}
	return shape_real(blit, width, height, stride, stride_colour, colour, profile, interlace, crop, secure, flush);
}
