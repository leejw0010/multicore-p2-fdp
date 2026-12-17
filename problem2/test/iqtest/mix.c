/* SE test for the issue-queue models (problem2). Four kernels with different
 * scheduling behaviour; prints one checksum per kernel so that every IQ model
 * must produce identical program output.
 *   chase : pointer chasing over a shuffled list (cache misses, long chains)
 *   multi : 4 independent chases interleaved (memory-level parallelism)
 *   hist  : read-modify-write through memory (store-to-load dependences)
 *   arith : branchy integer/FP arithmetic incl. mul and div (ILP)
 * usage: mix [scale]   (default 1)
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct node { struct node *next; uint64_t val; uint64_t pad[6]; } node_t;

static uint64_t rng = 88172645463325252ull;
static inline uint64_t xs(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }

static node_t *build(node_t *pool, uint32_t *perm, int n) {
    for (int i = 0; i < n; i++) perm[i] = i;
    for (int i = n - 1; i > 0; i--) { int j = xs() % (i + 1); uint32_t t = perm[i]; perm[i] = perm[j]; perm[j] = t; }
    for (int i = 0; i < n; i++) { pool[perm[i]].next = &pool[perm[(i + 1) % n]]; pool[perm[i]].val = xs() & 0xffff; }
    return &pool[perm[0]];
}

int main(int argc, char **argv) {
    int scale = argc > 1 ? atoi(argv[1]) : 1;
    if (scale < 1) scale = 1;
    int n = 1 << 16;                       /* 64 B nodes -> 4 MiB, larger than L2 */
    node_t *pool = malloc(sizeof(node_t) * n);
    uint32_t *perm = malloc(sizeof(uint32_t) * n);
    node_t *head = build(pool, perm, n);

    uint64_t c1 = 0;
    node_t *p = head;
    for (int i = 0; i < 60000 * scale; i++) { c1 += p->val ^ (c1 >> 3); p = p->next; }

    uint64_t c2 = 0;
    node_t *a = &pool[perm[1000]], *b = &pool[perm[20000]], *c = &pool[perm[40000]], *d = &pool[perm[60000]];
    for (int i = 0; i < 40000 * scale; i++) {
        c2 += a->val + 3 * b->val; c2 ^= c->val - d->val;
        a = a->next; b = b->next; c = c->next; d = d->next;
    }

    static uint32_t hist[4096];
    static uint8_t keys[1 << 16];
    for (int i = 0; i < (1 << 16); i++) keys[i] = xs() >> 60 ? xs() & 0xff : 7;  /* skewed: frequent aliasing */
    for (int r = 0; r < 6 * scale; r++)
        for (int i = 0; i < (1 << 16); i++) hist[keys[i] * 16] += i ^ r;
    uint64_t c3 = 0;
    for (int i = 0; i < 4096; i++) c3 = c3 * 31 + hist[i];

    uint64_t c4 = 1; double f = 1.0;
    for (int i = 1; i < 300000 * scale; i++) {
        uint64_t x = xs();
        if (x & 1) c4 = c4 * (x | 1) + i; else c4 ^= x / (uint64_t)(i | 1);
        if ((x & 0xf0) == 0x30) f = f * 1.0000001 + (double)(x & 0xff) / (double)(i + 1);
        c4 += (c4 >> 7) ^ (x << 3);
    }

    printf("chase %016lx\nmulti %016lx\nhist  %016lx\narith %016lx %.6f\n", c1, c2, c3, c4, f);
    return 0;
}
