// SPDX-License-Identifier: Apache-2.0
/* restart [REASON]: restart at once, e.g. into the "recovery" slot. Needs no libraries. */
static long call(long nr, long a, long b, long c, long d)
{
	register long r7 __asm__("r7") = nr, r0 __asm__("r0") = a, r1 __asm__("r1") = b;
	register long r2 __asm__("r2") = c, r3 __asm__("r3") = d;

	__asm__ volatile("svc 0" : "+r"(r0) : "r"(r7), "r"(r1), "r"(r2), "r"(r3) : "memory");
	return r0;
}

__attribute__((used)) static void run(long *stack)
{
	const char *reason = stack[0] > 1 ? (const char *)stack[2] : "";

	call(88 /* reboot */, 0xfee1dead, 672274793, 0xa1b2c3d4, (long)reason);
	call(1 /* exit */, 1, 0, 0, 0);
}

__attribute__((naked, noreturn)) void _start(void)
{
	__asm__("mov r0, sp\n bl run\n");
}
