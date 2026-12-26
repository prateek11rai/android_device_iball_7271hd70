// SPDX-License-Identifier: Apache-2.0
/*
 * Functions that MediaTek's Android 7 camera files expect and Android 8.1 no
 * longer has. cameraserver loads it first (rom/system/etc/init/cameraserver.rc).
 * The long names are C++ functions; "self" is their object.
 */
typedef __SIZE_TYPE__ size_t;

extern void *malloc(size_t size);
extern void abort(void) __attribute__((noreturn));

/*
 * The camera files reserve room for their Android 7 objects; in 8.1 GraphicBuffer
 * and SensorManager are bigger and would write past the end.
 */
#define SLACK 64

void *_Znwj(size_t size) /* operator new */
{
	void *p = malloc(size + SLACK);

	if (!p)
		abort();
	return p;
}

/* GraphicBuffer(width, height, format, usage): 8.1 wants a name as well */
struct string { /* libc++'s std::string; all zero is "" */
	size_t words[3];
};
extern void *_ZN7android13GraphicBufferC1EjjijNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE(
	void *self, unsigned int w, unsigned int h, int format, unsigned int usage, struct string *name);

void *_ZN7android13GraphicBufferC1Ejjij(void *self, unsigned int w, unsigned int h, int format, unsigned int usage)
{
	struct string name = { { 0, 0, 0 } };

	return _ZN7android13GraphicBufferC1EjjijNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE(
		self, w, h, format, usage, &name);
}

/* GraphicBuffer(width, height, format, usage, stride, handle, keep): 8.1 has a layer count before the usage */
extern void *_ZN7android13GraphicBufferC1EjjijjjP13native_handleb(
	void *self, unsigned int w, unsigned int h, int format, unsigned int layers, unsigned int usage,
	unsigned int stride, void *handle, _Bool keep);

void *_ZN7android13GraphicBufferC1EjjijjP13native_handleb(
	void *self, unsigned int w, unsigned int h, int format, unsigned int usage,
	unsigned int stride, void *handle, _Bool keep)
{
	return _ZN7android13GraphicBufferC1EjjijjjP13native_handleb(self, w, h, format, 1, usage, stride, handle, keep);
}

/*
 * Cam1DeviceBase::setCallbacks. The camera files ask for memory with an empty last
 * argument, but 8.1 finds its camera object through it: fill it in.
 */
#define SET_CALLBACKS _ZN7android14Cam1DeviceBase12setCallbacksEPFviiiPvEPFviPK13camera_memoryjP21camera_frame_metadataS1_EPFvxiS6_jS1_EPFPS4_ijjS1_ES1_
#define TEXT(name) #name
#define NAME_OF(name) TEXT(name)
#define RTLD_NOW_NOLOAD 6
#define INVALID_OPERATION (-38)
extern void *dlopen(const char *file, int flags);
extern void *dlsym(void *library, const char *name);

typedef void *(*get_memory_fn)(int fd, size_t size, unsigned int count, void *user);
typedef void (*set_callbacks_fn)(void *self, void *notify, void *data, void *timed, get_memory_fn get, void *user);
static get_memory_fn real_get_memory;
static void *camera_user;

static void *get_memory(int fd, size_t size, unsigned int count, void *user)
{
	return real_get_memory(fd, size, count, user ? user : camera_user);
}

static void *original(const char *name)
{
	void *f = dlsym(dlopen("libcam.device1.so", RTLD_NOW_NOLOAD), name);

	if (!f)
		abort();
	return f;
}

void SET_CALLBACKS(void *self, void *notify, void *data, void *timed, get_memory_fn get, void *user)
{
	set_callbacks_fn real = (set_callbacks_fn)original(NAME_OF(SET_CALLBACKS));

	real_get_memory = get;
	camera_user = user;
	real(self, notify, data, timed, get ? get_memory : get, user);
}

/*
 * Cam1DeviceBase::storeMetaDataInBuffers: hand out video frames as references that only
 * MediaTek's own encoder can read? No; Android then asks for the frames themselves.
 */
int _ZN7android14Cam1DeviceBase22storeMetaDataInBuffersEb(void *self, _Bool enable)
{
	(void)self;
	return enable ? INVALID_OPERATION : 0;
}

/*
 * Cam1DeviceBase::setPreviewWindow. The camera files take each picture handle for a
 * part of an ANativeWindowBuffer and read the sizes around it. 8.1 passes the bare
 * handle, so put it into such a buffer on the way in and take it out on the way back.
 */
struct window_buffer { /* ANativeWindowBuffer */
	int magic, version;
	void *reserved[4];
	void (*inc_ref)(void *), (*dec_ref)(void *);
	int width, height, stride, format, usage;
	void *reserved2[2];
	const void *handle; /* the camera files get the address of this */
	void *reserved3[8];
};

struct window { /* preview_stream_ops */
	int (*dequeue)(struct window *w, const void ***buffer, int *stride);
	int (*enqueue)(struct window *w, const void **buffer);
	int (*cancel)(struct window *w, const void **buffer);
	int (*set_count)(struct window *w, int count);
	int (*set_geometry)(struct window *w, int width, int height, int format);
	int (*set_crop)(struct window *w, int left, int top, int right, int bottom);
	int (*set_usage)(struct window *w, int usage);
	int (*set_swap_interval)(struct window *w, int interval);
	int (*get_min_count)(const struct window *w, int *count);
	int (*lock)(struct window *w, const void **buffer);
	int (*set_timestamp)(struct window *w, long long timestamp);
};

#define BUFFERS 32
static struct {
	struct window_buffer buffer;
	const void **real; /* 0: free */
} slots[BUFFERS];
static struct window *real_window;
static int window_width, window_height, window_format;

static void no_ref(void *buffer) { (void)buffer; }

static int slot_of(const void **buffer)
{
	int i;

	for (i = 0; i < BUFFERS; i++)
		if (&slots[i].buffer.handle == buffer)
			return i;
	abort();
}

static int window_dequeue(struct window *w, const void ***buffer, int *stride)
{
	const void **real = 0;
	struct window_buffer *b;
	int i, err = real_window->dequeue(real_window, &real, stride);

	(void)w;
	*buffer = 0;
	if (err || !real)
		return err;
	for (i = 0; i < BUFFERS && slots[i].real; i++)
		;
	if (i == BUFFERS)
		abort();
	slots[i].real = real;
	b = &slots[i].buffer;
	b->magic = 0x5f626672; /* "_bfr" */
	b->version = sizeof(*b);
	b->inc_ref = b->dec_ref = no_ref;
	b->width = window_width;
	b->height = window_height;
	b->stride = *stride;
	b->format = window_format;
	b->handle = *real;
	*buffer = &b->handle;
	return 0;
}

static int window_give_back(const void **buffer, int (*how)(struct window *w, const void **buffer))
{
	int i = slot_of(buffer);
	const void **real = slots[i].real;

	slots[i].real = 0;
	return how(real_window, real);
}

static int window_enqueue(struct window *w, const void **b) { (void)w; return window_give_back(b, real_window->enqueue); }
static int window_cancel(struct window *w, const void **b) { (void)w; return window_give_back(b, real_window->cancel); }
static int window_lock(struct window *w, const void **b) { (void)w; return real_window->lock(real_window, slots[slot_of(b)].real); }
static int window_set_count(struct window *w, int n) { (void)w; return real_window->set_count(real_window, n); }
static int window_set_crop(struct window *w, int l, int t, int r, int b) { (void)w; return real_window->set_crop(real_window, l, t, r, b); }
static int window_set_usage(struct window *w, int usage) { (void)w; return real_window->set_usage(real_window, usage); }
static int window_set_swap_interval(struct window *w, int n) { (void)w; return real_window->set_swap_interval(real_window, n); }
static int window_get_min_count(const struct window *w, int *n) { (void)w; return real_window->get_min_count(real_window, n); }
static int window_set_timestamp(struct window *w, long long t) { (void)w; return real_window->set_timestamp(real_window, t); }

static int window_set_geometry(struct window *w, int width, int height, int format)
{
	(void)w;
	window_width = width;
	window_height = height;
	window_format = format;
	return real_window->set_geometry(real_window, width, height, format);
}

int _ZN7android14Cam1DeviceBase16setPreviewWindowEP18preview_stream_ops(void *self, struct window *window)
{
	static struct window ours = {
		window_dequeue, window_enqueue, window_cancel, window_set_count, window_set_geometry, window_set_crop,
		window_set_usage, window_set_swap_interval, window_get_min_count, window_lock, window_set_timestamp,
	};
	int (*real)(void *self, struct window *window) =
		(int (*)(void *, struct window *))original("_ZN7android14Cam1DeviceBase16setPreviewWindowEP18preview_stream_ops");

	if (window)
		real_window = window;
	return real(self, window ? &ours : 0);
}

/*
 * Cam1DeviceBase::getParameters. The camera files offer the same photo sizes for every
 * chip, up to 8 megapixels, and enlarge the picture. Offer no more than the chip has.
 */
#define GET_PARAMETERS _ZN7android14Cam1DeviceBase13getParametersEv
#define CAMERA_NUMBER 0xb8 /* in Cam1DeviceBase: 0 back, 1 front */
#define QUERY_SIZE "_ZN9NSCamShot21querySensorResolutionEjjRjS0_"

static char *find(char *s, const char *text)
{
	int i;

	for (; *s; s++) {
		for (i = 0; text[i] && s[i] == text[i]; i++)
			;
		if (!text[i])
			return s;
	}
	return 0;
}

/* the chip's widest picture over its ways of working: preview, video, photo */
static unsigned int chip_width(unsigned int camera)
{
	int (*query)(unsigned int device, unsigned int way, unsigned int *w, unsigned int *h) =
		(int (*)(unsigned int, unsigned int, unsigned int *, unsigned int *))dlsym(
			dlopen("libcam.camshot.so", RTLD_NOW_NOLOAD), QUERY_SIZE);
	unsigned int way, w, h, widest = 0;

	for (way = 0; query && way < 3; way++) {
		w = h = 0;
		if (query(1 << camera, way, &w, &h) && w > widest)
			widest = w;
	}
	return widest + widest / 32; /* chips leave out a few pixels at the edge */
}

char *GET_PARAMETERS(void *self)
{
	static const char key[] = "picture-size-values=";
	char *(*real)(void *self) = (char *(*)(void *))original(NAME_OF(GET_PARAMETERS));
	char *text = real(self), *from = text ? find(text, key) : 0, *to, *start;
	unsigned int width, limit = from ? chip_width(*(unsigned int *)((char *)self + CAMERA_NUMBER)) : 0;

	if (!limit)
		return text;
	start = to = from += sizeof(key) - 1;
	while (*from && *from != ';') {
		const char *size = from;

		for (width = 0; *from >= '0' && *from <= '9'; from++)
			width = width * 10 + *from - '0';
		while (*from && *from != ',' && *from != ';')
			from++;
		if (width <= limit) {
			if (to != start)
				*to++ = ',';
			while (size < from)
				*to++ = *size++;
		}
		if (*from == ',')
			from++;
	}
	while ((*to++ = *from++))
		;
	return text;
}

/* 8.1's libc keeps this one for itself and offers it under a new name */
extern int pthread_gettid_np(long thread);

int __pthread_gettid(long thread)
{
	return pthread_gettid_np(thread);
}

/* The old atomic functions; those that change a value return what it was before. */
int android_atomic_inc(volatile int *p) { return __atomic_fetch_add(p, 1, __ATOMIC_SEQ_CST); }
int android_atomic_dec(volatile int *p) { return __atomic_fetch_sub(p, 1, __ATOMIC_SEQ_CST); }
int android_atomic_and(int v, volatile int *p) { return __atomic_fetch_and(p, v, __ATOMIC_SEQ_CST); }
int android_atomic_or(int v, volatile int *p) { return __atomic_fetch_or(p, v, __ATOMIC_SEQ_CST); }
int android_atomic_acquire_load(volatile const int *p) { return __atomic_load_n(p, __ATOMIC_SEQ_CST); }
int android_atomic_release_load(volatile const int *p) { return __atomic_load_n(p, __ATOMIC_SEQ_CST); }
void android_atomic_release_store(int v, volatile int *p) { __atomic_store_n(p, v, __ATOMIC_SEQ_CST); }
