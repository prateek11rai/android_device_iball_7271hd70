/* The reference library also runs in Google's emulator; this one never does. */
static inline int qemu_pipe_open(const char *name) { (void)name; return -1; }
