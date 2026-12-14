import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "native-harmonyos" / "overlay" / "android" / "gfx" / "vk_draw.c"
text = SOURCE.read_text(encoding="utf-8")
start_marker = "static int probe_crop_region("
start = text.index(start_marker)
# End at the next static function, not at probe_pass by name: helpers may be inserted between them.
end = text.index("\nstatic ", start + len(start_marker))
function = text[start:end]

prefix = r'''#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

'''
tests = r'''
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
'''
c_path = HERE / "passprobe_crop_test.c"
exe_path = HERE / "passprobe_crop_test"
c_path.write_text(prefix + function + tests, encoding="utf-8")

def wsl_path(path):
    resolved = path.resolve()
    return "/mnt/" + resolved.drive[0].lower() + resolved.as_posix()[2:]

c_wsl = wsl_path(c_path)
exe_wsl = wsl_path(exe_path)
compile_run = subprocess.run(
    ["wsl.exe", "-e", "gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", c_wsl, "-o", exe_wsl],
    capture_output=True, text=True, encoding="utf-8", errors="replace")
print(compile_run.stdout, end="")
print(compile_run.stderr, end="")
if compile_run.returncode:
    raise SystemExit(compile_run.returncode)
run = subprocess.run(["wsl.exe", "-e", exe_wsl], capture_output=True, text=True, encoding="utf-8", errors="replace")
print(run.stdout, end="")
print(run.stderr, end="")
raise SystemExit(run.returncode)
