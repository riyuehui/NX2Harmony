/* Unicorn Overlord (Asia) 1.05 (v262144, 010054B01AD92000; NintendoSDK 16.2.4, NVN1): the game-code patch file of the
   shared runtime (runtime/game_patches.h), in place of Tears of the Kingdom's game_patches_v143.c, Z-A's
   game_patches_za.c, Kirby Star Allies' game_patches_ksa.c and Mario Kart World's game_patches_mkw.c. A Switch 1 game
   without GAME_NS2, GAME_SDK_OLD or GAME_TOTK (game_version.h).
   No patch site is known yet: UO has no frame-step patch and no wide-screen camera site found, so this file is the hook
   and the place they go. On HarmonyOS the text patches go into the signed guest library when main's text is exported
   (native-harmonyos/prepare_guest.py uo262144, tools/export_text.c) and the device only checks them and writes the data
   page after main; the empty table below exports the game's own text unchanged. */
#if defined(TOTK_GAME_UO)   /* built only for Unicorn Overlord (build_ohos.py GAMES): empty for every other game */
#include "game_patches.h"
#include "aspect_patch.h"
#include "game_version.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* Known sites, in the shape game_patches_ksa.c uses: {offset in main, the game's original word, what}. Each is checked
   against the original word before it is written, and written only when main is exported (the device checks the embedded
   words and applies nothing). Empty for 1.05: the first patch found (the frame step, a camera ratio, ...) is added here
   with its site, its word and a note saying how it was found and checked. */
typedef struct { uint64_t offset; uint32_t word; const char *what; } UoPatch;
static const UoPatch uo_patches[] = { {0, 0, "none known for 1.05 yet"} };
enum { uo_patch_count = 0 };

void runtime_game_patches(Module *m) {
    (void)uo_patches;
    if (strcmp(m->name, "main")) return;
    for (unsigned i = 0; i < (unsigned)uo_patch_count; i++) {
        uint32_t have; memcpy(&have, m->base + uo_patches[i].offset, 4);
        if (have != uo_patches[i].word) {
            fprintf(stderr, "[uo] main+%#llx holds %08x, expected %08x (%s)\n", (unsigned long long)uo_patches[i].offset, (unsigned)have,
                    (unsigned)uo_patches[i].word, uo_patches[i].what);
            runtime_fail("UO game patch: the site does not match 1.05");
        }
        /* memcpy(m->base + uo_patches[i].offset, &replacement, 4);  the replacement goes in the table above. */
    }
    fprintf(stderr, "[uo] game-code patches: %u site(s) for %s %s (runtime/game_patches_uo.c)\n", (unsigned)uo_patch_count,
            GAME_NAME, TOTK_GAME_VERSION);
}

/* What the shared runtime asks the game-patch file (runtime/runtime.h): Tears of the Kingdom's output and scene overrides
   and its real-time frame step. Unicorn Overlord has none of them: its own output and render sizes and its own frame
   timing. (The aspect ratio's runtime_aspect_now / runtime_aspect_toggle come from aspect_patch.h; with no site installed
   they report the game's own 16:9 and the key-4 toggle does nothing.) */
#include "runtime.h"
int runtime_output_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
uint64_t runtime_output_res_extra_bytes(void) { return 0; }
int runtime_render_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
int runtime_output_mode_cycle(void) { return 0; }
void runtime_frame_step_pin(double ms) { (void)ms; }

/* The SDK functions the host answers for Unicorn Overlord are in uo_hle.c (runtime_uo_override). */
#endif /* TOTK_GAME_UO */
