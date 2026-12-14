/* The Legend of Zelda: Breath of the Wild (01007EF00011E000): services BotW's sdk module connects to during init that no other port implements
   (the Switch 2's ns2_host.c serves "stpl:u" instead of "pl:u"). ConnectToNamedPort for these names would otherwise
   abort the IPC service manager ("IPC service not implemented"). Each stub answers every command with success (0): the game
   only asks Initialize / Enable during boot, and a zero result lets it proceed (the service is inert on this host).
   pl:u  nn::PlayLog (play tracking), hid  nn::HID (applet server proxy + sessions). */
#if defined(TOTK_GAME_BOTW)
#include "runtime.h"
#include "ipc.h"
#include <string.h>

static void pl_handler(IpcSession *s, const IpcRequest *rq, IpcResponse *rs) {
    (void)s; rs->result = 0;   /* every PlayLog command succeeds; no report data */
}

/* IHidServer: the applet HID server the game activates (nn::hid::server::IHidServer). The game calls
   GetSession / GetSettings through it; each returns success with no data (no pad events on this host). */
static void ihid_server_handler(IpcSession *s, const IpcRequest *rq, IpcResponse *rs) {
    (void)s; (void)rq;
    rs->result = 0;   /* every IHidServer command succeeds */
}

static void hid_handler(IpcSession *s, const IpcRequest *rq, IpcResponse *rs) {
    (void)s;
    /* the game's CreateHidServerProxy asks for an IHidServer session: return one via move */
    rs->move[rs->nmove++] = runtime_ipc_new_session("IHidServer", ihid_server_handler, NULL, NULL);
    rs->result = 0;
}

__attribute__((constructor)) static void register_botw_stubs(void) {
    runtime_ipc_register("pl:u", pl_handler, NULL, NULL);
    runtime_ipc_register("hid", hid_handler, NULL, NULL);
}
#endif /* TOTK_GAME_BOTW */
