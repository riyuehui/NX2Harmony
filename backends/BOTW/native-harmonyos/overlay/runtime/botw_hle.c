/* Breath of the Wild 1.8.2, Switch 1 (v917504). No console recording
   applet on HarmonyOS. Calling the SDK implementation after first present
   dereferences a missing applet object at sdk+0x409930. */
#if defined(TOTK_GAME_BOTW)
#include "runtime.h"
#include <stdbool.h>
#include <string.h>

static void enable_recording(void) {
    /* This notification has no return value and never starts a recording. */
}

static bool is_running_on_ounce(void) { return false; }

void *runtime_botw_override(const char *name) {
    if (!strcmp(name, "_ZN2nn2oe15EnableRecordingEv")) return enable_recording;
    if (!strcmp(name, "_ZN2nn2pl16IsRunningOnOunceEv")) return is_running_on_ounce;
    return NULL;
}
#endif
