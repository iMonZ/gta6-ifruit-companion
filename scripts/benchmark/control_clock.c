// Build only for a disposable test. One USB request byte yields one timestamp.
// CLOCK_MONOTONIC matches Android uptime, including its exclusion of suspend.
#include <stdio.h>
#include <time.h>

int main(void) {
    while (getchar() == 'x') {
        struct timespec now;
        if (clock_gettime(CLOCK_MONOTONIC, &now)) return 1;
        printf("%lld\n", (long long)now.tv_sec * 1000000 + now.tv_nsec / 1000);
        if (fflush(stdout)) return 1;
    }
    return 0;
}
