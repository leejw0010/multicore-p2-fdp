/* S40 SE test: phases with different access patterns, for the shared-L2 prefetcher controllers (2026-12-12).
 * usage: phase MIB TRACE
 *   MIB   = size of the streamed array a in MiB (larger than the 512 KiB L2)
 *   TRACE = sequence of phases, each a letter and log2 of its length in 64-byte blocks taken from a, e.g. "S20R20S20R20"
 *     S  sequential read over a (circular): every word of each block
 *     B  random bursts of 6 consecutive blocks at random block-aligned places in a
 *     R  like B, plus 16 random reads of a 320 KiB reuse array w per burst (w fits in L2; prefetches that overrun the
 *        burst evict it)
 *     M  16 interleaved sequential streams (one block of each stream in turn, every word); one load PC sees a different
 *        stream on each block, so the PC-indexed L1D stride prefetcher cannot follow while a region-based L2 stream
 *        prefetcher can (added 2026-12-12 for S40b after the S40 gate failed)
 * Prints one line per phase: letter, blocks, rdtsc cycles spent in the phase, checksum. The checksum depends only on
 * the trace, so every prefetcher configuration must print the same checksums. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <x86intrin.h>

static uint64_t rng = 88172645463325252ULL;
static inline uint64_t xs(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: phase MIB TRACE\n"); return 2; }
    size_t n = (size_t)atoi(argv[1]) * (1 << 20) / 8;     /* words in a */
    size_t nb = n / 8;                                     /* blocks in a */
    size_t nw = 320 * 1024 / 8;                            /* words in w */
    uint64_t *a = malloc(n * 8), *w = malloc(nw * 8);
    if (!a || !w) return 1;
    for (size_t i = 0; i < n; i++) a[i] = i * 2654435761u;
    for (size_t i = 0; i < nw; i++) w[i] = i ^ 0x5bd1e995;
    size_t pos = 0;                                        /* sequential position in blocks, kept across S phases */
    size_t mpos = 0;                                       /* position inside each of the 16 M streams */
    uint64_t total = 0;
    for (const char *t = argv[2]; *t;) {
        char k = *t++;
        int lg = (int)strtol(t, (char **)&t, 10);
        size_t blocks = (size_t)1 << lg;
        uint64_t s = 0;
        uint64_t t0 = __rdtsc();
        if (k == 'S') {
            for (size_t b = 0; b < blocks; b++) {
                const uint64_t *p = a + ((pos + b) % nb) * 8;
                for (int j = 0; j < 8; j++) s += p[j];
            }
            pos = (pos + blocks) % nb;
        } else if (k == 'M') {
            size_t seg = nb / 16;
            for (size_t b = 0; b < blocks / 16; b++)
                for (size_t q = 0; q < 16; q++) {
                    const uint64_t *p = a + (q * seg + (mpos + b) % seg) * 8;
                    for (int j = 0; j < 8; j++) s += p[j];
                }
            mpos = (mpos + blocks / 16) % (nb / 16);
        } else if (k == 'B' || k == 'R') {
            for (size_t i = 0; i < blocks / 6; i++) {
                size_t p = (xs() % (nb - 8)) * 8;
                for (int j = 0; j < 48; j += 8) s += a[p + j];
                if (k == 'R')
                    for (int j = 0; j < 16; j++) s ^= w[xs() % nw] + (s >> 7);
            }
        } else {
            fprintf(stderr, "unknown phase %c\n", k);
            return 2;
        }
        uint64_t t1 = __rdtsc();
        total += s;
        printf("phase %c %zu cycles %lu sum %016lx\n", k, blocks, (unsigned long)(t1 - t0), (unsigned long)s);
    }
    printf("total %016lx\n", (unsigned long)total);
    return 0;
}
