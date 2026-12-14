#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int probe_crop_region(const char *setting, uint32_t width, uint32_t height, uint32_t out[4]) {
    out[0] = out[1] = 0; out[2] = width; out[3] = height;
    if (!setting || !*setting || !strcmp(setting, "0")) return 0;
    if (*setting < '0' || *setting > '9') return -1;
    errno = 0; char *end; unsigned long w = strtoul(setting, &end, 10);
    if (errno || end == setting || *end != 'x' || !w || w > UINT32_MAX) return -1;
    const char *hs = end + 1; if (*hs < '0' || *hs > '9') return -1;
    errno = 0; unsigned long h = strtoul(hs, &end, 10);
    if (errno || end == hs || *end || !h || h > UINT32_MAX) return -1;
    if (w > width || h > height) return 2;
    out[2] = (uint32_t)w; out[3] = (uint32_t)h; return 1;
}
/* Diagnostic: can this texture be blitted into the float probe atlas? The same restrictions the colour path applies. */
typedef struct {
    const char *setting;
    uint32_t width, height;
    int result;
    uint32_t region[4];
} test_case;

int main(void) {
    static const test_case cases[] = {
        {NULL, 1920, 1080, 0, {0, 0, 1920, 1080}},
        {"", 1920, 1080, 0, {0, 0, 1920, 1080}},
        {"0", 1920, 1080, 0, {0, 0, 1920, 1080}},
        {"1280x720", 1920, 1080, 1, {0, 0, 1280, 720}},
        {"1920x1080", 1920, 1080, 1, {0, 0, 1920, 1080}},
        {"1280x720", 1280, 720, 1, {0, 0, 1280, 720}},
        {"1x1", 1920, 1080, 1, {0, 0, 1, 1}},
        {"1281x720", 1280, 720, 2, {0, 0, 1280, 720}},
        {"1280x721", 1280, 720, 2, {0, 0, 1280, 720}},
        {"0x720", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"1280x0", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"-1x720", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"+1280x720", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {" 1280x720", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"1280X720", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"1280*720", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"1280x720x", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"1280x720 ", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"4294967296x1", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"999999999999999999999999x1", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"1280x", 1920, 1080, -1, {0, 0, 1920, 1080}},
        {"x720", 1920, 1080, -1, {0, 0, 1920, 1080}},
    };
    int failed = 0;
    for (unsigned i = 0; i < sizeof cases / sizeof *cases; i++) {
        const test_case *tc = &cases[i];
        uint32_t region[4] = {99, 99, 99, 99};
        int result = probe_crop_region(tc->setting, tc->width, tc->height, region);
        if (result != tc->result || memcmp(region, tc->region, sizeof region)) {
            fprintf(stderr, "FAIL case %u setting=%s: result=%d region=%u,%u %ux%u\n", i,
                    tc->setting ? tc->setting : "(null)", result, region[0], region[1], region[2], region[3]);
            failed++;
        }
    }
    printf("passprobe crop: %u cases, %d failed\n", (unsigned)(sizeof cases / sizeof *cases), failed);
    return failed != 0;
}
