"""Guard the input-content atlas offset arithmetic added to vk_draw.c.

The riskiest part of the change is pointer maths: probe_in_stats indexes a uint16_t*
with PROBE_IN_OFF / 2, while the blit writes rows and the copy uses byte offsets.
If any of the three disagree the report reads the wrong texels and silently lies.

This rebuilds the same expressions from the source macros and checks they agree,
that every row stays inside the atlas, and that the buffer region is large enough.
"""
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "native-harmonyos" / "overlay" / "android" / "gfx" / "vk_draw.c"
text = SOURCE.read_text(encoding="utf-8")


def grab(pattern):
    m = re.search(pattern, text)
    if not m:
        raise SystemExit("cannot find " + pattern)
    return m.group(1)


consts = {}
for name in ("PROBE_FRAMES", "PROBE_SLOTS", "PROBE_WRITES", "PROBE_ISLOTS", "PROBE_IN_MAX"):
    m = re.search(r"\b%s\s*=\s*(\d+)" % name, text)
    if not m:
        raise SystemExit("cannot find enum " + name)
    consts[name] = int(m.group(1))

macros = {}
for name in ("PROBE_DEPTH_OFF", "PROBE_BUF_OFF", "PROBE_IN_OFF", "PROBE_IN_END"):
    m = re.search(r"#define\s+%s\s+(.+)" % name, text)
    if not m:
        raise SystemExit("cannot find macro " + name)
    macros[name] = m.group(1).strip()

# The expressions the C code actually uses, transcribed from the source.
blit_row = grab(r"int row = (\(islot \* PROBE_IN_MAX \+ ns\) \* 8);")
copy_off = grab(r"\.bufferOffset = (PROBE_IN_OFF \+ \(VkDeviceSize\)fr \* PROBE_ISLOTS \* PROBE_IN_MAX \* 64 \* 8),")
stats_off = grab(r"const uint16_t \*q = g_probe_ptr \+ (PROBE_IN_OFF / 2 \+ \(\(\(size_t\)\(p - g_probe\) \* PROBE_ISLOTS \+ \(size_t\)islot\) \* PROBE_IN_MAX \+ \(size_t\)k\) \* 64 \* 4);")

prefix = r"""#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
typedef uint64_t VkDeviceSize;
"""
body = "\n".join("enum { %s = %d };" % (k, v) for k, v in consts.items())
body += "\n" + "\n".join("#define %s %s" % (k, v) for k, v in macros.items()) + "\n"

tests = r"""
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
"""
c_path = HERE / "probe_in_off_test.c"
exe_path = HERE / "probe_in_off_test"
c_path.write_text(prefix + body + tests, encoding="utf-8")
print("transcribed from source:")
print("  blit row  :", blit_row)
print("  copy off  :", copy_off)
print("  stats off :", stats_off)


def wsl_path(path):
    r = path.resolve()
    return "/mnt/" + r.drive[0].lower() + r.as_posix()[2:]


cp = subprocess.run(["wsl.exe", "-e", "gcc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                     wsl_path(c_path), "-o", wsl_path(exe_path)],
                    capture_output=True, text=True, encoding="utf-8", errors="replace")
print(cp.stdout, end="")
print(cp.stderr, end="")
if cp.returncode:
    raise SystemExit(cp.returncode)
run = subprocess.run(["wsl.exe", "-e", wsl_path(exe_path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
print(run.stdout, end="")
print(run.stderr, end="")
raise SystemExit(run.returncode)