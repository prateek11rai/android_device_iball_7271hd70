// SPDX-License-Identifier: Apache-2.0
/*
 * Window onto the tablet's storage, for install/backup.py and install/recovery.py.
 * Reads everything; writes only inside the recovery slot of Android 4.2.
 *
 * Runs inside an app that shares the system user, which may read the eMMC on
 * the stock Android 4.2. No C library: it only needs a handful of system calls.
 *
 * Request: 16 bytes, little endian: area, MiB offset, byte count, zero.
 * Reply: byte count (or a negative error), then the bytes. Area 3 is "quit".
 * Area 4 writes: the offset counts from the start of the recovery slot, the
 * bytes follow the request, and the reply is only the count.
 */

typedef unsigned int u32;

struct sockaddr_un { unsigned short family; char path[108]; };
struct ucred { int pid; u32 uid, gid; };

enum {
	SYS_exit = 1, SYS_fork = 2, SYS_read = 3, SYS_write = 4, SYS_open = 5,
	SYS_close = 6, SYS_setsid = 66, SYS__llseek = 140, SYS_socket = 281,
	SYS_bind = 282, SYS_listen = 284, SYS_accept = 285, SYS_getsockopt = 295,
};

#define AF_UNIX 1
#define SOCK_STREAM 1
#define SOL_SOCKET 1
#define SO_PEERCRED 17
#define O_WRONLY 01
#define O_SYNC 04010000
#define O_LARGEFILE 0400000
#define UID_SHELL 2000

static const char *const areas[] = {
	"/dev/block/mmcblk0", "/dev/block/mmcblk0boot0", "/dev/block/mmcblk0boot1",
};
#define QUIT 3
#define WRITE 4
#define RECOVERY 0x2380000u
#define RECOVERY_MIB 6

static unsigned char buffer[1 << 20];

static int sys(int number, int a, int b, int c, int d, int e)
{
	register int r7 __asm__("r7") = number;
	register int r0 __asm__("r0") = a;
	register int r1 __asm__("r1") = b;
	register int r2 __asm__("r2") = c;
	register int r3 __asm__("r3") = d;
	register int r4 __asm__("r4") = e;

	__asm__ volatile("svc 0" : "+r"(r0)
		: "r"(r7), "r"(r1), "r"(r2), "r"(r3), "r"(r4) : "memory");
	return r0;
}

static int all(int number, int fd, unsigned char *data, int count)
{
	int done = 0;

	while (done < count) {
		int n = sys(number, fd, (int)(data + done), count - done, 0, 0);

		if (n <= 0)
			return n ? n : done;
		done += n;
	}
	return done;
}

static int write_recovery(int client, u32 mib, u32 count)
{
	long long where;
	int fd, n;

	if (mib >= RECOVERY_MIB || count > sizeof(buffer))
		return -22;
	if (all(SYS_read, client, buffer, count) != (int)count)
		return -32;
	fd = sys(SYS_open, (int)areas[0], O_WRONLY | O_SYNC | O_LARGEFILE, 0, 0, 0);
	if (fd < 0)
		return fd;
	n = sys(SYS__llseek, fd, 0, RECOVERY + (mib << 20), (int)&where, 0);
	if (!n)
		n = all(SYS_write, fd, buffer, count);
	sys(SYS_close, fd, 0, 0, 0, 0);
	return n;
}

static int answer(int client)
{
	u32 request[4];
	long long where;
	int fd, n;

	while (all(SYS_read, client, (unsigned char *)request, 16) == 16) {
		if (request[0] == QUIT)
			return 1;
		if (request[0] == WRITE) {
			n = write_recovery(client, request[1], request[2]);
			if (all(SYS_write, client, (unsigned char *)&n, 4) != 4 || n < 0)
				break;
			continue;
		}
		n = -22;
		if (request[0] < QUIT && request[2] <= sizeof(buffer)) {
			n = fd = sys(SYS_open, (int)areas[request[0]], O_LARGEFILE, 0, 0, 0);
			if (fd >= 0) {
				n = sys(SYS__llseek, fd, request[1] >> 12, request[1] << 20, (int)&where, 0);
				if (!n)
					n = all(SYS_read, fd, buffer, request[2]);
				sys(SYS_close, fd, 0, 0, 0, 0);
			}
		}
		if (all(SYS_write, client, (unsigned char *)&n, 4) != 4)
			break;
		if (n > 0 && all(SYS_write, client, buffer, n) != n)
			break;
	}
	return 0;
}

static void serve(void)
{
	static struct sockaddr_un name = { AF_UNIX, "\0iball-storage" };
	int server = sys(SYS_socket, AF_UNIX, SOCK_STREAM, 0, 0, 0);

	if (server < 0 || sys(SYS_bind, server, (int)&name, 2 + 14, 0, 0) || sys(SYS_listen, server, 1, 0, 0, 0))
		return;
	for (;;) {
		struct ucred peer = { 0, ~0u, ~0u };
		int size = sizeof(peer), quit = 0;
		int client = sys(SYS_accept, server, 0, 0, 0, 0);

		if (client < 0)
			return;
		sys(SYS_getsockopt, client, SOL_SOCKET, SO_PEERCRED, (int)&peer, (int)&size);
		if (peer.uid == UID_SHELL || !peer.uid)
			quit = answer(client);
		sys(SYS_close, client, 0, 0, 0, 0);
		if (quit)
			return;
	}
}

__attribute__((visibility("default")))
void ANativeActivity_onCreate(void *activity, void *state, u32 size)
{
	(void)activity; (void)state; (void)size;
	if (sys(SYS_fork, 0, 0, 0, 0, 0))
		return;
	sys(SYS_setsid, 0, 0, 0, 0, 0);
	serve();
	sys(SYS_exit, 0, 0, 0, 0, 0);
}
