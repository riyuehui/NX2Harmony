/* DRAGON QUEST XI S 1.0.4 (v262144, 01006C300E9F0000; NintendoSDK 7.3.2, NVN1): the game-code patch file of the shared
   runtime (runtime/game_patches.h), in place of Tears of the Kingdom's game_patches_v143.c, Z-A's game_patches_za.c,
   Kirby Star Allies' game_patches_ksa.c, Mario Kart World's game_patches_mkw.c and Unicorn Overlord's game_patches_uo.c.
   A Switch 1 game without GAME_NS2 or GAME_TOTK, with GAME_SDK_OLD (game_version.h).
   No patch site is known yet. This game's frame rate is not a frame-step patch: Unreal's t.MaxFPS (main+0x8501c38) and
   nvn.SyncInterval (main+0x85270b8) are console variables the rewriter writes by name (nxnative dm/tools/ue_cvar.py,
   game.tsv fps_target 60), and the engine region and SDK region cuts are the rewriter's too (ue_region.py, sdk_patches.py).
   On HarmonyOS the text patches go into the signed guest library when main's text is exported
   (native-harmonyos/prepare_guest.py dqxis262144, tools/export_text.c) and the device only checks them and writes the data
   page after main; the empty table below exports the game's own text unchanged. */
#if defined(TOTK_GAME_DQXIS)   /* built only for DRAGON QUEST XI S (build_ohos.py GAMES): empty for every other game */
#include "game_patches.h"
#include "aspect_patch.h"
#include "game_version.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* Known sites, in the shape game_patches_ksa.c uses: {offset in main, the game's original word, what}. Each is checked
   against the original word before it is written, and written only when main is exported (the device checks the embedded
   words and applies nothing). Empty for 1.0.4: the first patch found (a camera ratio, a wide-screen site, ...) is added
   here with its site, its word and a note saying how it was found and checked. */
typedef struct { uint64_t offset; uint32_t word; const char *what; } DqxisPatch;
static const DqxisPatch dqxis_patches[] = { {0, 0, "none known for 1.0.4 yet"} };
enum { dqxis_patch_count = 0 };

void runtime_game_patches(Module *m) {
    (void)dqxis_patches;
    if (strcmp(m->name, "main")) return;
    for (unsigned i = 0; i < (unsigned)dqxis_patch_count; i++) {
        uint32_t have; memcpy(&have, m->base + dqxis_patches[i].offset, 4);
        if (have != dqxis_patches[i].word) {
            fprintf(stderr, "[dqxis] main+%#llx holds %08x, expected %08x (%s)\n", (unsigned long long)dqxis_patches[i].offset, (unsigned)have,
                    (unsigned)dqxis_patches[i].word, dqxis_patches[i].what);
            runtime_fail("DQXIS game patch: the site does not match 1.0.4");
        }
        /* memcpy(m->base + dqxis_patches[i].offset, &replacement, 4);  the replacement goes in the table above. */
    }
    fprintf(stderr, "[dqxis] game-code patches: %u site(s) for %s %s (runtime/game_patches_dqxis.c)\n", (unsigned)dqxis_patch_count,
            GAME_NAME, TOTK_GAME_VERSION);
}

/* What the shared runtime asks the game-patch file (runtime/runtime.h): Tears of the Kingdom's output and scene overrides
   and its real-time frame step. DRAGON QUEST XI S has none of them: Unreal keeps its own output and render sizes
   (r.ScreenPercentage / the DRS configuration) and steps the game by the time that really passed. (The aspect ratio's
   runtime_aspect_now / runtime_aspect_toggle come from aspect_patch.h; with no site installed they report the game's own
   16:9 and the key-4 toggle does nothing.) */
#include "runtime.h"
int runtime_output_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
uint64_t runtime_output_res_extra_bytes(void) { return 0; }
int runtime_render_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
int runtime_output_mode_cycle(void) { return 0; }
void runtime_frame_step_pin(double ms) { (void)ms; }

/* The SDK functions the host answers for DRAGON QUEST XI S are in dqxis_hle.c (runtime_dqxis_override). */
#endif /* TOTK_GAME_DQXIS */