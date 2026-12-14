/* DRAGON QUEST XI S 1.0.4 (v262144, NintendoSDK 7.3.2): the SDK functions its modules reach that this runtime answers on
   the host, beyond what the shared tables already answer. Built for --version dqxis262144 only (build_ohos.py);
   services.c runtime_override asks runtime_dqxis_override first, so a name answered here wins and NULL leaves it to the
   rest of the chain. The SDK's own versions would open prepo:u, lm or appletOE through sm, which this runtime does not
   serve, and stop with "IPC service not implemented".

   This file starts with the takeovers every game on this host needs (the game's own log lines, the backtrace walk, the
   offline play reports), then answers this game's known service gaps (nxnative dm/games/01006C300E9F0000/README.md
   "Services"). Their exact mangled names are taken from the game's own symbol table (prepare_guest.py dqxis262144 /
   runtime-tables.bin) and from the first boot's list_sdk_imports line (loader.c, enabled for this game), not guessed.
   Behaviour follows seedds/nxnative's takeovers (seedds/nxnative, MIT, 028a263: dm/host/hle_*.c), cited per entry as it
   is added. What is not an SDK name takeover (the SEAD audio queue, the movie decoder, the NVN getters, the cube-map
   array's layer-face count) is listed at the bottom. */
#if defined(TOTK_GAME_DQXIS)   /* built only for DRAGON QUEST XI S (build_ohos.py GAMES): empty for every other game */
#include "runtime.h"
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

void hle_signal_system_event(void *event);   /* runtime/threads.c */

typedef uint32_t Result;
#define RES_OK 0u
#define RES_FAIL 0x2A2u              /* nxnative's failure for cut features (dm/host/hle.h:14) */

static void dqxis_log(const char *what) { static _Atomic unsigned n; if (atomic_fetch_add(&n, 1) < 64) fprintf(stderr, "[dqxis-hle] %s\n", what); }
static void dqxis_once(_Atomic int *flag, const char *what) { if (!atomic_exchange(flag, 1)) dqxis_log(what); }

/* ---- diag: the game's log lines go to the host log (nxnative hle_sdk16.c:336-338) ----
   Only PutImpl, the SDK's output end, is taken over. LogImpl (NN_LOG) stays the SDK's own: it formats in the game's
   memory and hands the text to PutImpl through sdk's PLT, which lands here. A variadic host LogImpl would be unsafe:
   the thunk (loader.c relocate -> hle_stack.S runtime_hle_switch) runs a replacement on the host stack and copies only
   the guest's first 8 stack slots there, so va_arg past them reads the thunk's frame and the host stack's top.
   Unreal Engine 4 logs through UE_LOG to the same SDK end, so this is where the engine's own boot log appears. */
enum { DQXIS_GAME_LOG_MAX = 4000 };
static _Atomic unsigned game_lines;
static void dqxis_game_line(const char *s, size_t n) {
    while (n && (s[n - 1] == '\n' || s[n - 1] == '\r' || s[n - 1] == '\0')) n--;
    if (!n) return;
    unsigned k = atomic_fetch_add(&game_lines, 1);
    if (k < DQXIS_GAME_LOG_MAX) fprintf(stderr, "[dqxis-game] %.*s\n", (int)n, s);
    else if (k == DQXIS_GAME_LOG_MAX) fprintf(stderr, "[dqxis-game] (further game log lines are not shown)\n");
}
static void dqxis_diag_put(const void *meta, const char *s, size_t n) { (void)meta; if (s) dqxis_game_line(s, strnlen(s, n)); }

/* nn::diag::GetBacktrace: no frames (nxnative hle_sdk16.c:348 takes it over for every game): the SDK's walk follows the
   frame-pointer chain, which leaves the guest's frames for host ones here. */
static int dqxis_backtrace(uint64_t *out, int n) { (void)out; (void)n; return 0; }

/* ---- prepo, oe ---- */
/* nxnative hle_offline.c:16: the original connects to the prepo service through sm; play reports stay local here
   (applet_host.c takes PlayReport::Save). */
static Result dqxis_prepo_initialize(void) { static _Atomic int once; dqxis_once(&once, "prepo::Initialize: play reports stay on the host"); return RES_OK; }
static void dqxis_noop(void) {}   /* oe::DisableRecording (nxnative hle_oe.c:254): the host has no system recording */

/* ---- nn::ec: the shop service accessors (nxnative hle_misc.c; README "Services") ----
   Unreal's FOnlineSubsystemSwitch::Init calls ec::InitializeForShopServiceAccessors at the start of nnMain. The SDK's own
   body reaches ShopServiceAccessServer::Proxy::Initialize, whose SVCs (0x15 / 0x1f / 0x21) are placeholders here and end
   in Break with sm::Finalize under it: an abort before the engine starts. The library init succeeds with nothing to set
   up, an accessor never initializes, and its async response is complete at once with no data. The accessor and the
   response are answered whole because the SDK's destructor aborts unless Finalize succeeds.

   Most answers below read no argument. The thunk (loader.c relocate -> hle_stack.S runtime_hle_switch) runs a replacement
   on the host stack with the guest's arguments in registers, and x0-x7 are caller-saved, so an answer that ignores them
   is safe whatever the SDK's own parameter list is; only the ones that write through a pointer take it. TryWait answers
   true (nn::gs::TryWaitNativeSync and nn::syncpt's are bool here too, ns2_codec.c): a response that is complete at once
   must not leave a caller polling. GetEvent answers a bound, signalled SystemEvent, as time_host.c's network clock task
   does. The signatures the symbol table alone cannot settle (Request's PostData / TimeSpan, Attach's NativeHandle) are
   read by none of these answers, so only their return value is decided here; the first boot's log shows which are
   reached. */
#define DQXIS_RES(tag, what, value) static Result dqxis_##tag(void) { dqxis_log(what); return value; }
#define DQXIS_VOID(tag, what) static void dqxis_##tag(void) { dqxis_log(what); }
#define DQXIS_BOOL(tag, what, value) static bool dqxis_##tag(void) { dqxis_log(what); return value; }

DQXIS_RES(ec_init, "ec::InitializeForShopServiceAccessors: nothing to set up", RES_OK)
DQXIS_RES(ec_fini, "ec::FinalizeForShopServiceAccessors: success (the SDK's destructor aborts otherwise)", RES_OK)
DQXIS_VOID(ec_acc_ctor, "ec::ShopServiceAccessor: constructed, no service behind it")
DQXIS_VOID(ec_acc_dtor, "ec::ShopServiceAccessor: destroyed (Finalize already succeeded)")
DQXIS_RES(ec_acc_init, "ec::ShopServiceAccessor::Initialize: never initializes (offline)", RES_FAIL)
DQXIS_RES(ec_acc_fini, "ec::ShopServiceAccessor::Finalize: success", RES_OK)
DQXIS_RES(ec_acc_attach, "ec::ShopServiceAccessor::Attach: nothing to attach to", RES_OK)
DQXIS_RES(ec_acc_detach, "ec::ShopServiceAccessor::Detach: nothing to detach from", RES_OK)
DQXIS_RES(ec_acc_request, "ec::ShopServiceAccessor::Request: unavailable (offline)", RES_FAIL)
DQXIS_BOOL(ec_acc_avail, "ec::ShopServiceAccessor::IsAvailable: no", false)
DQXIS_VOID(ec_rsp_ctor, "ec::AsyncResponse: constructed, complete at once with no data")
DQXIS_VOID(ec_rsp_dtor, "ec::AsyncResponse: destroyed (Finalize already succeeded)")
DQXIS_RES(ec_rsp_fini, "ec::AsyncResponse::Finalize: success", RES_OK)
DQXIS_RES(ec_rsp_wait, "ec::AsyncResponse::Wait: complete at once", RES_OK)
DQXIS_BOOL(ec_rsp_trywait, "ec::AsyncResponse::TryWait: complete at once", true)
DQXIS_RES(ec_rsp_err, "ec::AsyncResponse::GetErrorCode: no error", RES_OK)
DQXIS_RES(ec_rsp_cancel, "ec::AsyncResponse::Cancel: nothing in flight", RES_OK)
DQXIS_RES(ec_rsp_attach, "ec::AsyncResponse::Attach: no service session", RES_OK)
DQXIS_RES(ec_rsp_detach, "ec::AsyncResponse::Detach: no service session", RES_OK)
DQXIS_RES(ec_rsp_get, "ec::AsyncResponse::Get: no data", RES_OK)
static Result dqxis_ec_size(size_t *n) { if (n) *n = 0; dqxis_log("ec::AsyncResponse::GetSize: no data"); return RES_OK; }
static uint8_t dqxis_ec_event[0x80] __attribute__((aligned(16)));
static void *dqxis_ec_event_get(void) {
    static int bound;
    if (!bound) { bound = 1; hle_bind_system_event(dqxis_ec_event, 0); hle_signal_system_event(dqxis_ec_event); }
    dqxis_log("ec::AsyncResponse::GetEvent: signalled at once");
    return dqxis_ec_event;
}

/* ---- nn::oe / nn::applet: the auto-sleep sections (nxnative hle_oe.c) ----
   The SDK's bodies ask am's ISelfController through sm, which this runtime does not serve. The host never sleeps the
   game, so a section is nothing to begin or end and auto-sleep is not disabled. */
DQXIS_VOID(sleep_begin, "oe/applet::BeginAutoSleepDisabledSection: the host never sleeps the game")
DQXIS_VOID(sleep_end, "oe/applet::EndAutoSleepDisabledSection: nothing to end")
DQXIS_BOOL(sleep_is, "oe/applet::IsAutoSleepDisabled: no", false)

/* ---- nn::pctl, nn::album, nn::fs ----
   pctl: the host has no parental controls, so free communication is allowed (ns2_host.c answers TryBeginFreeCommunication
   the same way). album: SDK 7's SaveScreenshot has no orientation argument; the screenshots go nowhere and the call
   fails, as ns2_host.c's album_fail answers it (0x1). fs: the host's file layer (fs_host.c) has no global data cache. */
DQXIS_RES(pctl_free, "pctl::CheckFreeCommunicationPermission: allowed (no parental controls here)", RES_OK)
DQXIS_RES(album_save, "album::SaveScreenshot: no host album, fails", 0x1u)
DQXIS_RES(fs_cache_off, "fs::DisableGlobalFileDataCache: no host cache", RES_OK)
/* EnableGlobalFileDataCache is the form this game's nnMain actually calls (nnMain+0x9c -> sdk+0x2206a0). The SDK's body
   registers the cache with fsp-srv: IsEnabledAccessLog -> GetFileSystemProxyServiceObject -> ConnectToHipcService ->
   sm::GetServiceHandle("fsp-srv"), which this runtime does not serve, and the first boot stopped there. The host supplies
   the files itself and keeps no cache, so reads stay uncached and the call succeeds with nothing to set up, exactly as
   uo_hle.c:98-99 answers the same two-argument SDK 7 form for Zelda: Tears of the Kingdom 1.0.5. Neither argument is read
   (the buffer is the SDK's own cache memory, which nothing here allocates from). */
static Result dqxis_fs_cache_on(void *buffer, size_t size) { (void)buffer; (void)size; dqxis_log("fs::EnableGlobalFileDataCache: no host cache, reads stay uncached"); return RES_OK; }

/* ---- nn::friends: offline (nxnative hle_misc.c / hle_oe.c; README "Services") ----
   GetBlockedUserList reports a failure, which this game takes as it is; the count is zeroed so a caller that reads it
   anyway sees an empty list. All three overloads answer through the one function: it reads only the count pointer.
   DeclareOpenOnlinePlaySession is unavailable offline. DeclareClose answers success: there is no session to close, and a
   failure there would be a shutdown path rather than the offline answer the game expects. */
static Result dqxis_friends_blocked(int *count) { if (count) *count = 0; dqxis_log("friends::GetBlockedUserList: unavailable (offline), no users"); return RES_FAIL; }
DQXIS_RES(friends_open, "friends::DeclareOpenOnlinePlaySession: unavailable (offline)", RES_FAIL)
DQXIS_RES(friends_close, "friends::DeclareCloseOnlinePlaySession: no session, success", RES_OK)

/* ---- nn::err: the error applet, and the reason behind it ----
   The SDK's ShowApplicationError builds a library applet (nn::applet::CreateLibraryApplet ->
   StartLibraryAppletImmediately), whose accessor this host does not serve: the third boot stopped on a read of address 0
   inside StartLibraryAppletImmediately (sdk+0x7bd94), reached from nnMain through Unreal. The applet is not shown, as
   ns2_host.c:139 and za_hle.c:49 answer it. What this game needs from it here is the reason: Unreal calls it when it gives
   up, so the argument is printed as text. 4116 bytes is the SDK's own size for ApplicationErrorArg, the immediate
   ShowApplicationError passes to the common implementation (sdk+0x19509c), so reading that much stays in bounds. Runs of
   printable ASCII and of UTF-16LE are both printed, so the message is read whatever field holds it. */
enum { DQXIS_ERR_ARG_BYTES = 4116 };
static void dqxis_err_runs(const uint8_t *p, size_t n, int wide) {
    char run[256]; size_t nrun = 0; size_t step = wide ? 2u : 1u;
    for (size_t i = 0; i <= n; i += step) {
        unsigned c = 0;
        if (i + step <= n) c = wide ? (unsigned)(p[i] | ((unsigned)p[i + 1] << 8)) : p[i];
        if (c >= 0x20 && c < 0x7f) { if (nrun < sizeof run - 1) run[nrun++] = (char)c; }
        else { if (nrun >= 6) { run[nrun] = 0; fprintf(stderr, "[dqxis-err] %s +%zu: %s\n", wide ? "utf16" : "ascii", i - nrun * step, run); } nrun = 0; }
    }
}
static void dqxis_err_app(const void *arg) {
    dqxis_log("err::ShowApplicationError: the error applet is not shown; the argument follows");
    if (!arg) return;
    dqxis_err_runs(arg, DQXIS_ERR_ARG_BYTES, 0);
    dqxis_err_runs(arg, DQXIS_ERR_ARG_BYTES, 1);
}
/* nn::err::ShowError: ErrorCode is the two halves za_hle.c:50 prints; the variant form is only noted (za_hle.c:51). */
static void dqxis_err_code(uint64_t code) { fprintf(stderr, "[dqxis-err] err::ShowError: %04u-%04u\n", (unsigned)(code & 0xffffffffu), (unsigned)(code >> 32)); }
static void dqxis_err_variant(const void *v) { (void)v; dqxis_log("err::ShowError(ErrorResultVariant): the error applet is not shown"); }

/* ---- nn::aoc: the add-on content list-changed event ----
   services.c answers aoc::Initialize / CountAddOnContent / ListAddOnContent but not this getter, and
   runtime_za_override (which has it, za_hle.c:416) is only asked under TOTK_GAME_ZA. The SDK's own version reads an
   accessor this host never makes: the tenth boot took SIGSEGV on address 0 at sdk+0x78224 (this function +0x24),
   reached from Unreal through nn::os::detail::ThreadManager::StartThread. Bound and never signalled, as za_hle.c:42
   answers it; the game polls with TryWait, so an event that never fires reads as "no add-on content change". */
static void dqxis_aoc_changed_event(void *ev) {
    static int said; if (!said) { said = 1; dqxis_log("aoc::GetAddOnContentListChangedEvent: bound, never signalled"); }
    if (ev) hle_bind_system_event(ev, 0);
}

void *runtime_dqxis_override(const char *name) {
    static const struct { const char *name; void *fn; } entries[] = {
        {"_ZN2nn4diag6detail7PutImplERKNS0_11LogMetaDataEPKcm", (void *)dqxis_diag_put},
        {"_ZN2nn4diag12GetBacktraceEPmi", (void *)dqxis_backtrace},
        {"_ZN2nn5prepo10InitializeEv", (void *)dqxis_prepo_initialize},
        {"_ZN2nn2oe16DisableRecordingEv", (void *)dqxis_noop},
        /* ec: the library, the accessor and its async response, whole */
        {"_ZN2nn2ec33InitializeForShopServiceAccessorsEPvm", (void *)dqxis_ec_init},
        {"_ZN2nn2ec33InitializeForShopServiceAccessorsEPvmNS_13ApplicationIdE", (void *)dqxis_ec_init},
        {"_ZN2nn2ec31FinalizeForShopServiceAccessorsEv", (void *)dqxis_ec_fini},
        {"_ZN2nn2ec19ShopServiceAccessorC1Ev", (void *)dqxis_ec_acc_ctor},
        {"_ZN2nn2ec19ShopServiceAccessorC2Ev", (void *)dqxis_ec_acc_ctor},
        {"_ZN2nn2ec19ShopServiceAccessorD1Ev", (void *)dqxis_ec_acc_dtor},
        {"_ZN2nn2ec19ShopServiceAccessorD2Ev", (void *)dqxis_ec_acc_dtor},
        {"_ZN2nn2ec19ShopServiceAccessor10InitializeERKNS0_11ShopServiceE", (void *)dqxis_ec_acc_init},
        {"_ZN2nn2ec19ShopServiceAccessor8FinalizeEv", (void *)dqxis_ec_acc_fini},
        {"_ZN2nn2ec19ShopServiceAccessor6AttachEPNS1_13AsyncResponseE", (void *)dqxis_ec_acc_attach},
        {"_ZN2nn2ec19ShopServiceAccessor6DetachEPNS1_13AsyncResponseE", (void *)dqxis_ec_acc_detach},
        {"_ZN2nn2ec19ShopServiceAccessor7RequestEPNS1_13AsyncResponseERKNS_7account3UidENS0_11ShopService6MethodEPKcRKNS1_8PostDataENS_8TimeSpanE", (void *)dqxis_ec_acc_request},
        {"_ZNK2nn2ec19ShopServiceAccessor11IsAvailableEv", (void *)dqxis_ec_acc_avail},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponseC1Ev", (void *)dqxis_ec_rsp_ctor},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponseC2Ev", (void *)dqxis_ec_rsp_ctor},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponseD1Ev", (void *)dqxis_ec_rsp_dtor},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponseD2Ev", (void *)dqxis_ec_rsp_dtor},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse8FinalizeEv", (void *)dqxis_ec_rsp_fini},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse4WaitEv", (void *)dqxis_ec_rsp_wait},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse7TryWaitEv", (void *)dqxis_ec_rsp_trywait},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse7GetSizeEPm", (void *)dqxis_ec_size},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse11GetSizeImplEPm", (void *)dqxis_ec_size},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse3GetEPvm", (void *)dqxis_ec_rsp_get},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse7GetImplEPvm", (void *)dqxis_ec_rsp_get},
        {"_ZNK2nn2ec19ShopServiceAccessor13AsyncResponse12GetErrorCodeEv", (void *)dqxis_ec_rsp_err},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse6CancelEv", (void *)dqxis_ec_rsp_cancel},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse6AttachEPS1_PNS_3nim6detail17IShopServiceAsyncERKNS_2sf12NativeHandleE", (void *)dqxis_ec_rsp_attach},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse6DetachEv", (void *)dqxis_ec_rsp_detach},
        {"_ZN2nn2ec19ShopServiceAccessor13AsyncResponse8GetEventEv", (void *)dqxis_ec_event_get},
        /* oe / applet: the auto-sleep sections */
        {"_ZN2nn2oe29BeginAutoSleepDisabledSectionEv", (void *)dqxis_sleep_begin},
        {"_ZN2nn2oe27EndAutoSleepDisabledSectionEv", (void *)dqxis_sleep_end},
        {"_ZN2nn2oe19IsAutoSleepDisabledEv", (void *)dqxis_sleep_is},
        {"_ZN2nn6applet29BeginAutoSleepDisabledSectionEv", (void *)dqxis_sleep_begin},
        {"_ZN2nn6applet27EndAutoSleepDisabledSectionEv", (void *)dqxis_sleep_end},
        {"_ZN2nn6applet19IsAutoSleepDisabledEv", (void *)dqxis_sleep_is},
        /* oe: system capture and the copyright overlay. services.c answers oe::Initialize with nothing behind it, so the
           SDK never built its appletOE proxy and this SDK reads a null one: the seventh boot stopped on a read of address
           0 in EnableScreenShot (sdk+0x323940, the import bound to sdk+0x323930). The host has no system capture and no
           copyright overlay to draw, so each is empty, as sw5_hle.c:381-384 and mkw_hle.c:451-452 answer them. */
        {"_ZN2nn2oe16EnableScreenShotEv", (void *)dqxis_noop},
        {"_ZN2nn2oe17DisableScreenShotEv", (void *)dqxis_noop},
        {"_ZN2nn2oe15EnableRecordingEv", (void *)dqxis_noop},
        {"_ZN2nn2oe30InitializeCopyrightFrameBufferEPvm", (void *)dqxis_noop},
        {"_ZN2nn2oe17SetCopyrightImageEPKvmiiiiNS0_16WindowOriginModeE", (void *)dqxis_noop},
        {"_ZN2nn2oe22SetCopyrightVisibilityEb", (void *)dqxis_noop},
        /* aoc: the list-changed event, bound and never signalled (see above) */
        {"_ZN2nn3aoc31GetAddOnContentListChangedEventEPNS_2os11SystemEventE", (void *)dqxis_aoc_changed_event},
        /* pctl, album (SDK 7's form, no orientation), fs */
        {"_ZN2nn4pctl32CheckFreeCommunicationPermissionEb", (void *)dqxis_pctl_free},
        {"_ZN2nn5album14SaveScreenshotEPKvmNS0_9ImageSizeENS0_17AlbumReportOptionE", (void *)dqxis_album_save},
        {"_ZN2nn2fs26DisableGlobalFileDataCacheEv", (void *)dqxis_fs_cache_off},
        {"_ZN2nn2fs25EnableGlobalFileDataCacheEPvm", (void *)dqxis_fs_cache_on},
        /* friends: offline */
        {"_ZN2nn7friends18GetBlockedUserListEPiPNS0_11BlockedUserERKNS_7account3UidEii", (void *)dqxis_friends_blocked},
        {"_ZN2nn7friends18GetBlockedUserListEPiPNS_7account23NetworkServiceAccountIdEii", (void *)dqxis_friends_blocked},
        {"_ZN2nn7friends18GetBlockedUserListEPiPNS_7account23NetworkServiceAccountIdERKNS2_3UidEii", (void *)dqxis_friends_blocked},
        {"_ZN2nn7friends28DeclareOpenOnlinePlaySessionEv", (void *)dqxis_friends_open},
        {"_ZN2nn7friends28DeclareOpenOnlinePlaySessionERKNS_7account3UidE", (void *)dqxis_friends_open},
        {"_ZN2nn7friends29DeclareCloseOnlinePlaySessionEv", (void *)dqxis_friends_close},
        {"_ZN2nn7friends29DeclareCloseOnlinePlaySessionERKNS_7account3UidE", (void *)dqxis_friends_close},
        {"_ZN2nn7friends12UserPresence28DeclareOpenOnlinePlaySessionEv", (void *)dqxis_friends_open},
        {"_ZN2nn7friends12UserPresence29DeclareCloseOnlinePlaySessionEv", (void *)dqxis_friends_close},
        /* err: the error applet is not shown, and its argument is read for the reason */
        {"_ZN2nn3err20ShowApplicationErrorERKNS0_19ApplicationErrorArgE", (void *)dqxis_err_app},
        {"_ZN2nn3err9ShowErrorENS0_9ErrorCodeE", (void *)dqxis_err_code},
        {"_ZN2nn3err9ShowErrorERKNS0_18ErrorResultVariantE", (void *)dqxis_err_variant},
    };
    for (size_t i = 0; i < sizeof entries / sizeof *entries; i++) if (!strcmp(name, entries[i].name)) return entries[i].fn;
    return NULL;
}

/* ---- Not SDK name takeovers: this game's host bring-up (nxnative dm/games/01006C300E9F0000/README.md) ----
   Read against this backend's own code: already right, nothing to change.
     nvnCommandBufferGetCommandMemorySize (hle_nvn.c) answers the segment's game size, GetCommandMemoryUsed
       min(hw_used, size) and GetCommandMemoryFree size - min(hw_used, size): used + free == size, as the README asks.
     nvnTextureGetTextureAddress (totk_nvn_ext.c) answers the texture's mem, which hle_nvn.c sets to pool->mem + off:
       the pool address plus the offset, the same rule as nvnMemoryPoolGetBufferAddress.
     The cube-map array of 510 faces (85 cubes): nvn_tex.c already counts depth in layer-faces (a multiple of 6, not
       cubes) and keeps it for a layered cube array, and vk_res.c builds the array layers and the cube-array view from
       that count, so the texture descriptor validation the README describes does not arise on this Vulkan backend.
   Still open, in the order the first boot reaches them:
     The SEAD audio queue wait (main+0x442c5c0, hle_audren.c): an update with a full queue waits at most 50 ms for the
       render thread, or the loop runs 11,000 updates a second and the sound runs about 50 times faster. The update lock
       on this SDK is MutexType at +0x1d8.
     The movie decoder's MD_NOUT 32/64 quirk and this game's audio host: movie_host.c (the shared VP9 host, libvpx is
       linked for this version too) answers VP9 in buffer mode and already keeps md_event / in_eos; a decoder of any
       other type or mode is left to the SDK's own library and logged by h_ctor, which is where this game's two
       6-channel Vorbis streams land. That line gives their type / mode / format, the parameters a Vorbis host of this
       game's own needs, together with stb_vorbis's type-2 residue fix for more than two channels (PR #60).
     The LZ5 decompression service: the game's own LZ5_decompress_safe reached through main+0x16f5c70, served after
       nninitStartup (the seed was built with it in tool mode; at runtime the game's own code inflates).
   The slice-writing geometry shader is answered in gfx/vk_layer_gs.inc (the LUT vertex shader's own slice component),
   not here. */
#endif /* TOTK_GAME_DQXIS */