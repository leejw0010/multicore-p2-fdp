/* SE test workload for the P2 prefetcher work: kernels with known access patterns.
 * usage: stream SCALE [KERNELS]   (array = SCALE MiB of 8-byte words; KERNELS = bit mask, default 63 = all)
 * Prints one checksum line per kernel; all prefetcher configurations must print the same lines. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uint64_t rng = 88172645463325252ULL;
static inline uint64_t xs(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }

int main(int argc, char **argv) {
    size_t mib = argc > 1 ? (size_t)atoi(argv[1]) : 8;
    int km = argc > 2 ? atoi(argv[2]) : 63;
    size_t n = mib * (1 << 20) / 8;
    uint64_t *a = malloc(n * 8), *b = malloc(n * 8);
    if (!a || !b) return 1;
    for (size_t i = 0; i < n; i++) { a[i] = i * 2654435761u; b[i] = i ^ 0x5bd1e995; }
    uint64_t s;

    s = 0; if (km & 1) for (size_t i = 0; i < n; i++) s += a[i];                       /* one ascending stream   */
    printf("seq_up %016lx\n", s);
    s = 0; if (km & 2) for (size_t i = n; i-- > 0;) s += a[i] ^ (s >> 3);              /* one descending stream  */
    printf("seq_down %016lx\n", s);
    s = 0; if (km & 4) for (size_t i = 0; i < n; i++) s += a[i] * b[n - 1 - i];        /* two opposite streams   */
    printf("two_streams %016lx\n", s);
    s = 0; if (km & 8) for (size_t i = 0; i < n; i += 24) s += a[i];                   /* stride of 3 blocks     */
    printf("stride3 %016lx\n", s);
    s = 0; if (km & 16) for (size_t i = 0; i < n / 16; i++) s += a[xs() % n];           /* random: nothing to find */
    printf("random %016lx\n", s);
    s = 0;                                                               /* short bursts of 6 blocks at random places */
    if (km & 32) for (size_t i = 0; i < n / 256; i++) { size_t p = (xs() % (n - 64)) & ~7UL; for (int k = 0; k < 48; k += 8) s += a[p + k]; }
    printf("bursts %016lx\n", s);
    return 0;
}
