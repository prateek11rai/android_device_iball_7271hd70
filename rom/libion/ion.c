// SPDX-License-Identifier: Apache-2.0
/*
 * libion for MediaTek's Android 5 graphics files on a prebuilt Android 8.1.
 * The structures and numbers match drivers/staging/android/uapi/ion.h.
 */
typedef __SIZE_TYPE__ size_t;
typedef int ion_user_handle_t;

struct ion_allocation_data {
	size_t len, align;
	unsigned int heap_id_mask, flags;
	ion_user_handle_t handle;
};
struct ion_fd_data {
	ion_user_handle_t handle;
	int fd;
};

#define IOWR(nr, type) (int)(3u << 30 | sizeof(type) << 16 | 'I' << 8 | (nr))
#define ION_IOC_ALLOC  IOWR(0, struct ion_allocation_data)
#define ION_IOC_FREE   IOWR(1, ion_user_handle_t)
#define ION_IOC_MAP    IOWR(2, struct ion_fd_data)
#define ION_IOC_SHARE  IOWR(4, struct ion_fd_data)
#define ION_IOC_IMPORT IOWR(5, struct ion_fd_data)
#define ION_IOC_SYNC   IOWR(7, struct ion_fd_data)

#define O_RDONLY   0
#define O_CLOEXEC  02000000
#define MAP_FAILED ((void *)-1)
#define EINVAL     22

extern int open(const char *path, int flags, ...);
extern int close(int fd);
extern int ioctl(int fd, int request, ...);
extern void *mmap(void *addr, size_t len, int prot, int flags, int fd, long off);
extern int *__errno(void);

static int ion_ioctl(int fd, int request, void *arg)
{
	return ioctl(fd, request, arg) < 0 ? -*__errno() : 0;
}

int ion_open(void)
{
	int fd = open("/dev/ion", O_RDONLY | O_CLOEXEC);

	return fd < 0 ? -*__errno() : fd;
}

/* the camera files open it under this name and say who they are */
int mt_ion_open(const char *name)
{
	(void)name;
	return ion_open();
}

int ion_close(int fd)
{
	return close(fd) < 0 ? -*__errno() : 0;
}

int ion_alloc(int fd, size_t len, size_t align, unsigned int heap_mask,
	      unsigned int flags, ion_user_handle_t *handle)
{
	struct ion_allocation_data data = { len, align, heap_mask, flags, 0 };
	int err;

	if (!handle)
		return -EINVAL;
	err = ion_ioctl(fd, ION_IOC_ALLOC, &data);
	if (!err)
		*handle = data.handle;
	return err;
}

int ion_free(int fd, ion_user_handle_t handle)
{
	return ion_ioctl(fd, ION_IOC_FREE, &handle);
}

static int handle_to_fd(int fd, int request, ion_user_handle_t handle, int *out)
{
	struct ion_fd_data data = { handle, -1 };
	int err;

	if (!out)
		return -EINVAL;
	err = ion_ioctl(fd, request, &data);
	if (err)
		return err;
	*out = data.fd;
	return data.fd < 0 ? -EINVAL : 0;
}

int ion_share(int fd, ion_user_handle_t handle, int *share_fd)
{
	return handle_to_fd(fd, ION_IOC_SHARE, handle, share_fd);
}

int ion_map(int fd, ion_user_handle_t handle, size_t len, int prot, int flags,
	    long off, unsigned char **ptr, int *map_fd)
{
	void *addr;
	int err;

	if (!ptr)
		return -EINVAL;
	err = handle_to_fd(fd, ION_IOC_MAP, handle, map_fd);
	if (err)
		return err;
	addr = mmap(0, len, prot, flags, *map_fd, off);
	if (addr == MAP_FAILED)
		return -*__errno();
	*ptr = addr;
	return 0;
}

int ion_alloc_fd(int fd, size_t len, size_t align, unsigned int heap_mask,
		 unsigned int flags, int *handle_fd)
{
	ion_user_handle_t handle;
	int err = ion_alloc(fd, len, align, heap_mask, flags, &handle);

	if (err)
		return err;
	err = ion_share(fd, handle, handle_fd);
	ion_free(fd, handle);
	return err;
}

int ion_import(int fd, int share_fd, ion_user_handle_t *handle)
{
	struct ion_fd_data data = { 0, share_fd };
	int err;

	if (!handle)
		return -EINVAL;
	err = ion_ioctl(fd, ION_IOC_IMPORT, &data);
	if (!err)
		*handle = data.handle;
	return err;
}

int ion_sync_fd(int fd, int handle_fd)
{
	struct ion_fd_data data = { 0, handle_fd };

	return ion_ioctl(fd, ION_IOC_SYNC, &data);
}

/* MediaTek's log call. It isn't part of ion, but every program that needs it loads this library. */
typedef __builtin_va_list va_list;
extern int __android_log_vprint(int prio, const char *tag, const char *fmt, va_list args);

struct xlog_record {
	const char *tag, *fmt;
	int prio;
};

int __xlog_buf_printf(int buffer, const struct xlog_record *record, ...)
{
	va_list args;
	int written;

	(void)buffer;
	__builtin_va_start(args, record);
	written = __android_log_vprint(record->prio, record->tag, record->fmt, args);
	__builtin_va_end(args);
	return written;
}
