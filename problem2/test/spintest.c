/*
 * Unit test for the spin detector / park (Problem 2).
 *
 * Reproduces the PARSEC streamcluster barrier (parsec_barrier.cpp,
 * ENABLE_SPIN_BARRIER): waiters spin `while(!flag && i<SPIN_MAX) i++` on a
 * volatile stack counter, then fall back to pthread_cond_wait. Thread 0 is
 * made late by `work[round]` iterations so that some rounds end while the
 * others still spin (short wait) and some exceed the budget (fallback).
 *
 * Output: per-thread number of fallbacks and a checksum. Budget preservation
 * means the fallback counts match the no-park run.
 */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

#define SPIN_MAX (350 * 100)
#define NROUNDS 12

typedef struct {
    pthread_mutex_t mutex;
    pthread_cond_t cond;
    volatile int is_arrival_phase;
    int n, count;
} barrier_t;

static barrier_t bar;
static int nthreads;
static volatile unsigned long sink[64 * 8];
static int fallbacks[8];
/* work for the late thread, in loop iterations; others do 1000 */
static const long work[NROUNDS] = {2000, 20000, 400000, 5000, 600000, 30000,
                                   1000, 800000, 15000, 250000, 3000, 500000};

static void barrier_wait(int tid)
{
    pthread_mutex_lock(&bar.mutex);
    if (++bar.count == bar.n) {
        bar.count = 0;
        bar.is_arrival_phase = 0;
        pthread_cond_broadcast(&bar.cond);
        pthread_mutex_unlock(&bar.mutex);
    } else {
        pthread_mutex_unlock(&bar.mutex);
        volatile long i = 0;
        while (bar.is_arrival_phase && i < SPIN_MAX) i++;
        pthread_mutex_lock(&bar.mutex);
        if (bar.is_arrival_phase) fallbacks[tid]++;
        while (bar.is_arrival_phase) pthread_cond_wait(&bar.cond, &bar.mutex);
        pthread_mutex_unlock(&bar.mutex);
    }
    /* departure: last leaver re-arms (simplified two-phase) */
    pthread_mutex_lock(&bar.mutex);
    if (++bar.count == bar.n) {
        bar.count = 0;
        bar.is_arrival_phase = 1;
        pthread_cond_broadcast(&bar.cond);
    } else {
        while (!bar.is_arrival_phase) pthread_cond_wait(&bar.cond, &bar.mutex);
    }
    pthread_mutex_unlock(&bar.mutex);
}

static void *worker(void *arg)
{
    int tid = (int)(long)arg;
    for (int r = 0; r < NROUNDS; r++) {
        long n = tid == 0 ? work[r] : 1000;
        unsigned long x = tid + r;
        for (long k = 0; k < n; k++) x = x * 6364136223846793005UL + 1;
        sink[tid * 8] += x;
        barrier_wait(tid);
    }
    return NULL;
}

int main(int argc, char **argv)
{
    nthreads = argc > 1 ? atoi(argv[1]) : 4;
    pthread_mutex_init(&bar.mutex, NULL);
    pthread_cond_init(&bar.cond, NULL);
    bar.is_arrival_phase = 1;
    bar.n = nthreads;
    pthread_t th[8];
    for (long t = 1; t < nthreads; t++) pthread_create(&th[t], NULL, worker, (void *)t);
    worker((void *)0);
    for (int t = 1; t < nthreads; t++) pthread_join(th[t], NULL);
    unsigned long sum = 0;
    for (int t = 0; t < nthreads; t++) sum += sink[t * 8];
    printf("checksum %lx\n", sum);
    for (int t = 0; t < nthreads; t++) printf("fallbacks[%d] %d\n", t, fallbacks[t]);
    return 0;
}
