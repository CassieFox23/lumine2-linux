/* Hide the time a game spends frozen (SIGSTOP) from the game itself.
 *
 * Loaded with LD_PRELOAD into the game only. LUMINE_TIMESHIM names an 8-byte
 * file holding the total frozen nanoseconds; the controller adds to it before
 * each resume. Monotonic clocks read here come back minus that total, so a
 * game stepping by wall time sees one smooth 200 ms between frames instead of
 * a jump. Wall-clock time (CLOCK_REALTIME) is left alone.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

static int (*real_clock_gettime)(clockid_t, struct timespec *);
static volatile const int64_t *frozen_ns;

__attribute__((constructor)) static void timeshim_init(void) {
    real_clock_gettime = dlsym(RTLD_NEXT, "clock_gettime");
    const char *path = getenv("LUMINE_TIMESHIM");
    if (!path)
        return;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return;
    void *p = mmap(NULL, sizeof(int64_t), PROT_READ, MAP_SHARED, fd, 0);
    close(fd);
    if (p != MAP_FAILED)
        frozen_ns = p;
}

static int shifted(clockid_t id) {
    return id == CLOCK_MONOTONIC || id == CLOCK_MONOTONIC_RAW || id == CLOCK_MONOTONIC_COARSE ||
           id == CLOCK_BOOTTIME;
}

int clock_gettime(clockid_t id, struct timespec *ts) {
    if (!real_clock_gettime)
        real_clock_gettime = dlsym(RTLD_NEXT, "clock_gettime");
    int r = real_clock_gettime(id, ts);
    if (r == 0 && frozen_ns && shifted(id)) {
        int64_t t = (int64_t)ts->tv_sec * 1000000000LL + ts->tv_nsec - *frozen_ns;
        ts->tv_sec = t / 1000000000LL;
        ts->tv_nsec = t % 1000000000LL;
    }
    return r;
}
