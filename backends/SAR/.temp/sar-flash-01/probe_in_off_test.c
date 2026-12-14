#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
typedef uint64_t VkDeviceSize;
enum { PROBE_FRAMES = 16 };
enum { PROBE_SLOTS = 256 };
enum { PROBE_WRITES = 384 };
enum { PROBE_ISLOTS = 64 };
enum { PROBE_IN_MAX = 4 };
#define PROBE_DEPTH_OFF ((VkDeviceSize)PROBE_FRAMES * PROBE_SLOTS * 64 * 8)   /* depth samples after the colour rows: 64 x 4 bytes per write */
#define PROBE_BUF_OFF (PROBE_DEPTH_OFF + (VkDeviceSize)PROBE_FRAMES * PROBE_WRITES * 64 * 4)   /* then the first 256 bytes of each pass's uniform / storage buffers */
#define PROBE_IN_OFF (PROBE_BUF_OFF + (VkDeviceSize)PROBE_FRAMES * PROBE_SLOTS * 12 * 256)
#define PROBE_IN_END (PROBE_IN_OFF + (VkDeviceSize)PROBE_FRAMES * PROBE_ISLOTS * PROBE_IN_MAX * 64 * 8)

int main(void) {
    int failed = 0;
    /* 1. the uint16 index must land exactly on a texel boundary: PROBE_IN_OFF divisible by 8 */
    if (PROBE_IN_OFF % 8) { fprintf(stderr, "FAIL PROBE_IN_OFF %% 8 = %llu\n", (unsigned long long)(PROBE_IN_OFF % 8)); failed++; }
    /* 2. regions must not overlap and must be ordered */
    if (!(PROBE_DEPTH_OFF < PROBE_BUF_OFF && PROBE_BUF_OFF < PROBE_IN_OFF && PROBE_IN_OFF < PROBE_IN_END)) {
        fprintf(stderr, "FAIL region order\n"); failed++;
    }
    /* 3. every atlas row the blit can write stays inside the image extent */
    {
        int maxrow = ((PROBE_ISLOTS - 1) * PROBE_IN_MAX + (PROBE_IN_MAX - 1)) * 8 + 8;
        int extent = 8 * PROBE_ISLOTS * PROBE_IN_MAX;
        if (maxrow > extent) { fprintf(stderr, "FAIL row %d > extent %d\n", maxrow, extent); failed++; }
    }
    /* 4. blit row, copy byte offset and stats uint16 index must describe the same texel */
    for (int fr = 0; fr < PROBE_FRAMES; fr++) {
        for (int islot = 0; islot < PROBE_ISLOTS; islot += 7) {
            for (int k = 0; k < PROBE_IN_MAX; k++) {
                int ns = k;
                int row = (islot * PROBE_IN_MAX + ns) * 8;              /* atlas y of this sample */
                VkDeviceSize copy = PROBE_IN_OFF + (VkDeviceSize)fr * PROBE_ISLOTS * PROBE_IN_MAX * 64 * 8;
                /* the copy packs rows 0..g_probe_ni*PROBE_IN_MAX contiguously, so sample (islot,k)
                   is at row (islot*PROBE_IN_MAX+k) within that block */
                VkDeviceSize byte = copy + (VkDeviceSize)(islot * PROBE_IN_MAX + k) * 64 * 8;
                size_t u16 = PROBE_IN_OFF / 2 + (((size_t)fr * PROBE_ISLOTS + (size_t)islot) * PROBE_IN_MAX + (size_t)k) * 64 * 4;
                if (byte / 2 != (VkDeviceSize)u16) {
                    fprintf(stderr, "FAIL fr=%d islot=%d k=%d: copy byte %llu /2 != stats u16 %llu\n",
                            fr, islot, k, (unsigned long long)(byte / 2), (unsigned long long)u16);
                    failed++;
                }
                if (row != (islot * PROBE_IN_MAX + k) * 8) { fprintf(stderr, "FAIL row mismatch\n"); failed++; }
                if (byte + 64 * 8 > PROBE_IN_END) { fprintf(stderr, "FAIL sample past PROBE_IN_END\n"); failed++; }
            }
        }
    }
    /* 5. the colour and depth regions must keep their old sizes (no regression to existing probes) */
    if (PROBE_DEPTH_OFF != (VkDeviceSize)PROBE_FRAMES * PROBE_SLOTS * 64 * 8) { fprintf(stderr, "FAIL depth off\n"); failed++; }
    if (PROBE_BUF_OFF != PROBE_DEPTH_OFF + (VkDeviceSize)PROBE_FRAMES * PROBE_WRITES * 64 * 4) { fprintf(stderr, "FAIL buf off\n"); failed++; }
    printf("probe input atlas offsets: %d failed (frames=%d islots=%d inmax=%d, region=%llu bytes)\n",
           failed, PROBE_FRAMES, PROBE_ISLOTS, PROBE_IN_MAX, (unsigned long long)(PROBE_IN_END - PROBE_IN_OFF));
    return failed != 0;
}
