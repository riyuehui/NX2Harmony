/* 13 Sentinels: Aegis Rim (Asia) 1.00 (01008D7016438000; NintendoSDK 11.4.3, NVN1).
   No game-code patch site is known for this build. This file supplies the hooks shared by the runtime; exporting main
   therefore preserves every verified text word. Frame pacing, output size and camera ratio stay under the game's control. */
#if defined(TOTK_GAME_SAR)
#include "game_patches.h"
#include "aspect_patch.h"
#include "game_version.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

void runtime_game_patches(Module *m) {
    if (strcmp(m->name, "main")) return;
    fprintf(stderr, "[sar] game-code patches: 0 site(s) for %s %s (runtime/game_patches_sar.c)\n",
            GAME_NAME, TOTK_GAME_VERSION);
}

#include "runtime.h"
int runtime_output_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
uint64_t runtime_output_res_extra_bytes(void) { return 0; }
int runtime_render_res(unsigned *w, unsigned *h) { (void)w; (void)h; return 0; }
int runtime_output_mode_cycle(void) { return 0; }
void runtime_frame_step_pin(double ms) { (void)ms; }

/* SDK functions with verified host answers are in sar_hle.c (runtime_sar_override). */
#endif /* TOTK_GAME_SAR */
