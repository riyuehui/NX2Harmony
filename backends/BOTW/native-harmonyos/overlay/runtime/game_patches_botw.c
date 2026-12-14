/* The Legend of Zelda: Breath of the Wild (01007EF00011E000) 1.8.2 (v917504; NintendoSDK 20.5.22 as of the 1.9.0
   build nxnative verified, NVN1): the game-code patch file of the shared runtime (runtime/game_patches.h), in place of
   Tears of the Kingdom's game_patches_v143.c, Z-A's game_patches_za.c, Kirby Star Allies' game_patches_ksa.c and Mario
   Kart World's game_patches_mkw.c. A Switch 1 game without GAME_NS2 or GAME_TOTK (game_version.h).
   The patches are nxnative's profile ones (dm/games/01007EF00011E000/patches.py, MIT, github.com/seedds/nxnative),
   transcribed for this host: the 60 fps cuts of the framework's interval controller, the host frame step at
   setWaitVsyncInterval and ksys::VFR::updateInterval, and the held-button counts that step by the VFR's ratio. Every site
   is checked against its original word first: one that does not match 1.8.2 is skipped with a red line (the game then
   keeps its own 30 fps controller) instead of failing the boot. On HarmonyOS the text patches and the stubs go into the
   signed guest library when main's text is exported (native-harmonyos/prepare_guest.py botw917504, tools/export_text.c)
   and the device only checks them and writes the data page after main. */
#if defined(TOTK_GAME_BOTW)   /* built only for Breath of the Wild (build_ohos.py GAMES): empty for every other game */
#include "game_patches.h"
#include "aspect_patch.h"
#include "game_version.h"
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* The state page after main (the loader maps one page past the module's file, like Tears of the Kingdom's): the frame
   step's words, in nxnative's FS_STATE layout (dm/games/01007EF00011E000/patches.py frame_step). */
enum { BOTW_FS_TARGET = 0x00,   /* u32: target fps (0 = the game's own interval controller) */
       BOTW_FS_STEP = 0x04,    /* u32: the host's step in vsyncs (1 = 60 fps on a 60 Hz panel) */
       BOTW_FS_RESCALE = 0x10, /* f32: render scale (1.0 = the game's dynamic resolution) */
       BOTW_FS_WORDS = 8 };    /* the page the loader maps after main (file_size rounded up) */

/* The 60 fps cuts (nxnative patches.py CUTS, the 1.9.0 build): the framework's interval controller (sead::GameFrameworkNx,
   main+0x112660c) steps its candidate interval between 2 and 3 on the Switch; lowering the floor to 1 lets the controller
   run 60 fps and fall back to 30 by itself when its input shows slow frames. Each is checked against its original word;
   one that differs on 1.8.2 is skipped (the game then runs its own 30 fps controller, still playable). */
typedef struct { uint64_t off; uint32_t word; uint32_t replacement; const char *what; } BotwCut;
static const BotwCut botw_cuts[] = {
    {0x112670c, 0x6041201e, 0x4041201e, "lower bound of the candidate interval: fmov s0,s11 (2.0) to fmov s0,s10 (1.0)"},
    {0x1126710, 0x7f0b0071, 0x7f070071, "lower bound of the candidate interval: cmp w27,#2 to cmp w27,#1"},
    {0x112665c, 0x78008052, 0x58008052, "step-down target recorded when stepping up: mov w24,#3 to mov w24,#2"},
    {0x1126748, 0x1f0d0071, 0x1f090071, "step-down target: cmp w8,#3 to cmp w8,#2"},
    {0x1126794, 0x3f0d0071, 0x3f090071, "stepping down stops at: cmp w9,#3 to cmp w9,#2"},
    {0x112691c, 0xc00000b4, 0x03000014, "interval controller takes the GPU time path: cbz x0 to b"},
    {0x1126974, 0xc00000b4, 0x03000014, "interval controller takes max(CPU span, GPU time): cbz x0 to b"},
};
enum { botw_cut_count = sizeof botw_cuts / sizeof *botw_cuts };

/* The frame step (nxnative patches.py frame_step): the framework hands its interval to setWaitVsyncInterval
   (main+0x11269b8, called once a frame from main+0x11267c0), which VFR::updateInterval (main+0x151d3d0) reads next
   frame; the stubs replace the interval with the host's step (state +0x04, target fps at +0x00), except while the
   game's own VFR override (+0x29 flag) is set, which the update stub publishes at state +0x24 so the host holds
   frames that long. The held-button counts (main+0xeb0f88) step by the VFR's ratio (+0x3c) so menus repeat in game
   time at any frame step. */
enum { FS_SITE_SET = 0x11269b8, FS_SITE_VFR = 0x151d3d0, FS_SITE_BTN = 0xeb0f88,
       FS_SITE_BTN_BACK = 0xeb0f8c, FS_SITE_BTN_WORD = 0xbd401408,
       FS_ORIG_STP = 0xa9be7bfd,   /* stp x29,x30,[sp,#-0x20]! at both entries */
       VFR_PAGE = 0x1e93890, VFR_OFF = 0x890, VFR_FLAG = 0x29, VFR_INTERVAL = 0x2c, VFR_RATIO = 0x3c };

static _Atomic(uint32_t) *fs;
static _Atomic(uint32_t) pinned_step_us;
static uint64_t last_present_ns;
static double frame_samples[5];
static unsigned frame_sample_count, frame_sample_next;

static uint32_t adrp(unsigned reg, uint64_t pc, uint64_t target) {
    int64_t pages = (int64_t)(target >> 12) - (int64_t)(pc >> 12);
    if (pages < -(1 << 20) || pages >= (1 << 20)) runtime_fail("BotW patch: state page outside ADRP range");
    uint32_t imm = (uint32_t)pages & 0x1fffff;
    return 0x90000000u | ((imm & 3) << 29) | ((imm >> 2) << 5) | reg;
}
static uint32_t branch(uint64_t pc, uint64_t target) {
    int64_t delta = (int64_t)target - (int64_t)pc;
    if ((delta & 3) || delta < -(1LL << 27) || delta >= (1LL << 27)) runtime_fail("BotW patch: stub branch out of range");
    return 0x14000000u | (((uint32_t)(delta >> 2)) & 0x3ffffff);
}
static uint32_t ldr64(unsigned rt, unsigned rn, uint64_t off) {   /* ldr Xt,[Xn,#imm] */
    if (off & 7 || off > 0xfff << 3) runtime_fail("BotW patch: VFR load out of range");
    return 0xf9400000u | (((uint32_t)(off >> 3) & 0xfff) << 10) | (rn << 5) | rt;
}
static uint32_t ldr32(unsigned rt, unsigned rn, uint64_t off) {   /* ldr Wt,[Xn,#imm] */
    if (off & 3 || off > 0xfff << 2) runtime_fail("BotW patch: state load out of range");
    return 0xb9400000u | (((uint32_t)(off >> 2) & 0xfff) << 10) | (rn << 5) | rt;
}
static uint32_t str32(unsigned rt, unsigned rn, uint64_t off) {   /* str Wt,[Xn,#imm] */
    if (off & 3 || off > 0xfff << 2) runtime_fail("BotW patch: state store out of range");
    return 0xb9000000u | (((uint32_t)(off >> 2) & 0xfff) << 10) | (rn << 5) | rt;
}
static uint32_t str64(unsigned rt, unsigned rn, uint64_t off) {   /* str Xt,[Xn,#imm] */
    if (off & 7 || off > 0xfff << 3) runtime_fail("BotW patch: state store out of range");
    return 0xf9000000u | (((uint32_t)(off >> 3) & 0xfff) << 10) | (rn << 5) | rt;
}
static uint32_t cbz(unsigned rt, uint64_t pc, uint64_t target) {   /* cbz Wt, <target> */
    int64_t delta = (int64_t)target - (int64_t)pc;
    if ((delta & 3) || delta < 0 || delta >= (1 << 19)) runtime_fail("BotW patch: cbz out of range");
    return 0x34000000u | (((uint32_t)(delta >> 2) & 0x7ffff) << 5) | rt;
}
static uint32_t cbnz(unsigned rt, uint64_t pc, uint64_t target) {
    int64_t delta = (int64_t)target - (int64_t)pc;
    if ((delta & 3) || delta < 0 || delta >= (1 << 19)) runtime_fail("BotW patch: cbnz out of range");
    return 0x35000000u | (((uint32_t)(delta >> 2) & 0x7ffff) << 5) | rt;
}
static uint32_t bcond(unsigned cond, uint64_t pc, uint64_t target) {   /* b.cond */
    int64_t delta = (int64_t)target - (int64_t)pc;
    if ((delta & 3) || delta < -(1 << 19) || delta >= (1 << 19)) runtime_fail("BotW patch: b.cond out of range");
    return 0x54000000u | (((uint32_t)(delta >> 2) & 0x7ffff) << 5) | cond;
}
static uint32_t ldrb(unsigned rt, unsigned rn, uint64_t off) {   /* ldrb Wt,[Xn,#imm] */
    if (off > 0xfff) runtime_fail("BotW patch: VFR flag load out of range");
    return 0x39400000u | (((uint32_t)off & 0xfff) << 10) | (rn << 5) | rt;
}

/* The stub bytes, laid out once and installed at the patch area: setWaitVsyncInterval first, VFR::updateInterval next,
   the held-button ratio last. Emitted as words; a stub is entered by a branch from its site and re-executes the
   site's original instruction before continuing (nxnative's frame_step shape). */
static uint32_t stub_set[16], stub_vfr[14], stub_btn[10];
static unsigned stub_set_n, stub_vfr_n, stub_btn_n;

static void emit_set(uint64_t here) {
    unsigned n = 0;
    stub_set[n++] = ldr32(17, 16, BOTW_FS_TARGET);                  /* ldr w17,[x16]       target fps */
    stub_set[n++] = cbz(17, here + 4 * 1, here + 4 * 13);           /* cbz w17,orig       0: the game's interval */
    stub_set[n++] = adrp(17, here + 4 * 2, VFR_PAGE);               /* adrp x17, the VFR */
    stub_set[n++] = ldr64(17, 17, VFR_OFF);                         /* ldr x17,[x17,#0x890] */
    stub_set[n++] = 0xb4000131u;                                    /* cbz x17,orig       none */
    stub_set[n++] = ldrb(17, 17, VFR_FLAG);                         /* ldrb w17,[x17,#0x29] the VFR's override */
    stub_set[n++] = cbnz(17, here + 4 * 6, here + 4 * 13);          /* cbnz w17,orig      the framework keeps it */
    stub_set[n++] = ldr32(17, 16, BOTW_FS_STEP);                     /* ldr w17,[x16,#4]   step in vsyncs */
    stub_set[n++] = cbz(17, here + 4 * 8, here + 4 * 13);           /* cbz w17,orig       not decided yet */
    stub_set[n++] = 0x2a1103e1u;                                    /* mov w1,w17 */
    stub_set[n++] = ldr64(17, 16, 0x30);                            /* ldr x17,[x16,#0x30] */
    stub_set[n++] = 0x8b214231u;                                    /* add x17,x17,w1,uxtw */
    stub_set[n++] = str64(17, 16, 0x30);                            /* str x17,[x16,#0x30] vsyncs stepped */
    stub_set[n++] = FS_ORIG_STP;                                    /* orig: stp x29,x30,[sp,#-0x20]! */
    stub_set[n++] = branch(here + 4 * 14, FS_SITE_SET + 4);          /* b after the site */
    stub_set_n = n;
}
static void emit_vfr(uint64_t here) {
    unsigned n = 0;
    stub_vfr[n++] = ldr32(17, 16, BOTW_FS_TARGET);                  /* ldr w17,[x16]       target fps */
    stub_vfr[n++] = cbz(17, here + 4 * 1, here + 4 * 6);            /* cbz w17,orig */
    stub_vfr[n++] = ldrb(17, 0, VFR_FLAG);                          /* ldrb w17,[x0,#0x29] the VFR's override */
    stub_vfr[n++] = cbz(17, here + 4 * 3, here + 4 * 5);            /* cbz w17,pub         none: 0 */
    stub_vfr[n++] = ldr32(17, 0, VFR_INTERVAL);                     /* ldr w17,[x0,#0x2c] */
    stub_vfr[n++] = str32(17, 16, 0x24);                            /* pub: str w17,[x16,#0x24] the game's step */
    stub_vfr[n++] = FS_ORIG_STP;                                    /* orig: stp x29,x30,[sp,#-0x20]! */
    stub_vfr[n++] = branch(here + 4 * 7, FS_SITE_VFR + 4);          /* b after the site */
    stub_vfr_n = n;
}
static void emit_btn(uint64_t here) {
    unsigned n = 0;
    stub_btn[n++] = 0xbd400108u;                                    /* ldr s8,[x8]        the constant 1.0 */
    stub_btn[n++] = adrp(8, here + 4 * 1, VFR_PAGE);                /* adrp x8, the VFR */
    stub_btn[n++] = ldr64(8, 8, VFR_OFF);                           /* ldr x8,[x8,#0x890] */
    stub_btn[n++] = 0xb40000a8u;                                    /* cbz x8,back */
    stub_btn[n++] = 0xbd403d00u;                                    /* ldr s0,[x8,#0x3c]   its ratio */
    stub_btn[n++] = 0x1e202008u;                                    /* fcmp s0,#0.0 */
    stub_btn[n++] = bcond(1, here + 4 * 6, here + 4 * 9);           /* b.le back */
    stub_btn[n++] = 0x1e204008u;                                    /* fmov s8,s0 */
    stub_btn[n++] = branch(here + 4 * 8, FS_SITE_BTN_BACK);         /* back */
    stub_btn_n = n;
}

static void fs_store(uint32_t target, uint32_t step) {
    atomic_store_explicit(&fs[BOTW_FS_TARGET / 4], target, memory_order_release);
    atomic_store_explicit(&fs[BOTW_FS_STEP / 4], step, memory_order_release);
}

void runtime_game_patches(Module *m) {
    if (strcmp(m->name, "main")) return;
    const uint64_t data_off = (m->file_size + 0x3fff) & ~0x3fffULL;   /* the page the loader maps after main */
    if (data_off + BOTW_FS_WORDS * 4 > m->size) runtime_fail("BotW patch: no data page after main");
    fs = (_Atomic(uint32_t) *)(void *)(m->base + data_off);
    /* The 60 fps cuts: checked first, so a mismatch is reported before anything is written. */
    unsigned cut_ok = 0;
    for (unsigned i = 0; i < botw_cut_count; i++) {
        uint32_t have; memcpy(&have, m->base + botw_cuts[i].off, 4);
        if (have == botw_cuts[i].word) {
#if !defined(TOTK_OHOS)   /* the export: write the replacement */
            memcpy(m->base + botw_cuts[i].off, &botw_cuts[i].replacement, 4);
#endif
            cut_ok++;
        } else {
            fprintf(stderr, "[botw] main+%#llx holds %08x, not 1.9.0's %08x (%s): cut skipped, the game keeps its own 30 fps controller\n",
                    (unsigned long long)botw_cuts[i].off, have, botw_cuts[i].word, botw_cuts[i].what);
        }
    }
    fprintf(stderr, "[botw] game-code patches: %u/%u 60 fps cuts", cut_ok, botw_cut_count);
    /* The frame step sites, checked against 1.9.0's words: 1.8.2 may differ; a mismatch skips the stub (the game
       keeps its own pacing) instead of failing the boot. */
    uint32_t set_word, vfr_word, btn_word;
    memcpy(&set_word, m->base + FS_SITE_SET, 4); memcpy(&vfr_word, m->base + FS_SITE_VFR, 4);
    memcpy(&btn_word, m->base + FS_SITE_BTN, 4);
    int sites_ok = set_word == FS_ORIG_STP && vfr_word == FS_ORIG_STP && btn_word == FS_SITE_BTN_WORD;
    if (!sites_ok) {
        fprintf(stderr, ": the frame step sites do not match 1.9.0 (set %08x, vfr %08x, btn %08x): no frame step, the game's own pacing\n",
                set_word, vfr_word, btn_word);
        fprintf(stderr, "\n");
        return;
    }
    fprintf(stderr, ", frame step sites match\n");
    /* The stubs live at the patch area (seal() maps it RX): setWaitVsyncInterval, VFR::updateInterval, held buttons. */
    const uint64_t stub_base = m->patch_off;
    uint64_t here = stub_base;
    emit_set(here); here += stub_set_n * 4;
    emit_vfr(here); here += stub_vfr_n * 4;
    emit_btn(here);
#if !defined(TOTK_OHOS)   /* the export: the stubs and the jumps go into the exported text */
    memcpy(m->base + stub_base, stub_set, stub_set_n * 4);
    memcpy(m->base + stub_base + stub_set_n * 4, stub_vfr, stub_vfr_n * 4);
    memcpy(m->base + stub_base + (stub_set_n + stub_vfr_n) * 4, stub_btn, stub_btn_n * 4);
    memcpy(m->base + FS_SITE_SET, &(uint32_t){ branch(FS_SITE_SET, stub_base) }, 4);
    memcpy(m->base + FS_SITE_VFR, &(uint32_t){ branch(FS_SITE_VFR, stub_base + stub_set_n * 4) }, 4);
    memcpy(m->base + FS_SITE_BTN, &(uint32_t){ branch(FS_SITE_BTN, stub_base + (stub_set_n + stub_vfr_n) * 4) }, 4);
    fprintf(stderr, "[botw] frame step stubs at main+%#llx (set / vfr / buttons), state page +%llu\n",
            (unsigned long long)stub_base, (unsigned long long)data_off);
#else   /* the device: the signed library's text must hold them */
    uint32_t set_jump, vfr_jump, btn_jump;
    set_jump = branch(FS_SITE_SET, stub_base); vfr_jump = branch(FS_SITE_VFR, stub_base + stub_set_n * 4);
    btn_jump = branch(FS_SITE_BTN, stub_base + (stub_set_n + stub_vfr_n) * 4);
    uint32_t have; memcpy(&have, m->base + FS_SITE_SET, 4);
    if (have != set_jump || memcmp(m->base + stub_base, stub_set, stub_set_n * 4)) runtime_fail("BotW patch: the embedded main text has no setWaitVsyncInterval stub (prepare_guest.py botw917504)");
    memcpy(&have, m->base + FS_SITE_VFR, 4);
    if (have != vfr_jump || memcmp(m->base + stub_base + stub_set_n * 4, stub_vfr, stub_vfr_n * 4)) runtime_fail("BotW patch: the embedded main text has no VFR stub (prepare_guest.py botw917504)");
    memcpy(&have, m->base + FS_SITE_BTN, 4);
    if (have != btn_jump || memcmp(m->base + stub_base + (stub_set_n + stub_vfr_n) * 4, stub_btn, stub_btn_n * 4)) runtime_fail("BotW patch: the embedded main text has no held-button stub (prepare_guest.py botw917504)");
#endif
    fs_store(60, 1);   /* 60 fps on a 60 Hz panel until the runtime's frame step takes over */
    fprintf(stderr, "[botw] game-code patches for %s %s (runtime/game_patches_botw.c)\n", GAME_NAME, TOTK_GAME_VERSION);
}

/* The job-queue trap's hook (loader.c crash(), TOTK_JQ_CHECK diagnostics): nothing to check for 1.8.2 yet, so it
   reports the faulting context's pc and lets the crash report go on. */
int botw_jq_hook(void *u) {
    (void)u; return 0;
}

/* What the shared runtime asks the game-patch file (runtime/runtime.h): Breath of the Wild's own output and render
   sizes (the dynamic resolution keeps them) and its frame step, driven from the data page by the stubs above. */
int runtime_output_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
uint64_t runtime_output_res_extra_bytes(void) { return 0; }
int runtime_render_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
int runtime_output_mode_cycle(void) { return 0; }
void runtime_frame_step_pin(double ms) {
    uint32_t us = ms > 0 ? (uint32_t)(ms * 1000.0 + 0.5) : 0;
    atomic_store_explicit(&pinned_step_us, us, memory_order_relaxed);
    if (us) {
        uint32_t step = (uint32_t)(us * 60.0 / 1000000.0 + 0.5);
        if (step < 1) step = 1;
        if (step > 8) step = 8;
        fs_store(60, step);   /* target fps 60, the step in vsyncs */
    } else fs_store(0, 0);    /* 0: the game's own interval controller */
    fprintf(stderr, "[botw] frame step %s (pin %.3f ms, %u vsyncs)\n", us ? "pinned" : "the game's own", us / 1000.0,
            us ? (uint32_t)(us * 60.0 / 1000000.0 + 0.5) : 0);
}
void runtime_frame_step_update(uint64_t now_ns) {
    if (!fs || !now_ns) return;
    if (atomic_load_explicit(&pinned_step_us, memory_order_relaxed)) { last_present_ns = now_ns; return; }
    if (!last_present_ns) { last_present_ns = now_ns; return; }
    double dt = (double)(now_ns - last_present_ns) * 1e-9; last_present_ns = now_ns;
    if (dt > 0.25 || dt < 0.001) { frame_sample_count = frame_sample_next = 0; return; }
    if (dt > 1.0 / 15.0) dt = 1.0 / 15.0;
    frame_samples[frame_sample_next++ % 5] = dt; if (frame_sample_count < 5) frame_sample_count++;
    double sum = 0; for (unsigned i = 0; i < frame_sample_count; i++) sum += frame_samples[i];
    uint32_t step = (uint32_t)(sum / frame_sample_count * 60.0 + 0.5);
    if (step < 1) step = 1;
    if (step > 8) step = 8;
    fs_store(60, step);
}
#endif /* TOTK_GAME_BOTW */
