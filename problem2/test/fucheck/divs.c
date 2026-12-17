/* Independent integer divisions: more ready IntDiv ops than the 2 IntMultDiv
 * units of DefaultFUPool. Used only to check that statFuBusy counts at all. */
#include <stdio.h>
#include <stdint.h>
int main(void) {
    volatile uint64_t seed = 123456789;
    uint64_t a = seed, b = seed + 1, c = seed + 2, d = seed + 3, s = 0;
    for (int i = 0; i < 200000; i++) {
        s += a / (i | 3) + b / (i | 5) + c / (i | 7) + d / (i | 9);
        a ^= s; b += 1; c += 3; d ^= i;
    }
    printf("%llu\n", (unsigned long long)s);
    return 0;
}
