/* Unicorn Overlord (Asia) 1.05 (v262144, 010054B01AD92000; NintendoSDK 16.2.4, NVN1): the SDK functions its modules reach
   that this runtime answers on the host, beyond what the shared tables already answer (runtime/ksa_hle.c's role for SDK
   4.4.1, runtime/za_hle.c's for Z-A). Built for --version uo262144 only (build_ohos.py GAMES); loader.c's relocate asks
   runtime_uo_override for every symbolic relocation before runtime_override and the shared chain, so a name answered here
   wins and NULL leaves it to the rest (services.c's own table, applet_host.c, input.c, fs_host.c ...). The whole file is
   TOTK_GAME_UO, so it preprocesses to nothing for every other game.
   nxnative answers the same SDK calls for this build (seedds/nxnative, MIT, 028a263: dm/host/hle_hid.c, hle_fs.c,
   hle_os.c; dm/games/010054B01AD92000/game.tsv). The import names were checked against the 1.05 update's own main
   (prepared/uo/update/exefs/main dynamic symbols): the mouse, the pad's singular GetNpadState pair, the inactivity pair,
   EnableGlobalFileDataCache and the whole StandardAllocator family are real imports and bind; the offline console
   (nifm / socket / ssl / account / prepo) and the account and fs services are answered here or by the shared chain; the
   remaining entries the profile lists (CleanDirectoryRecursively, GetAudioOutName, IsUserInactivityDetectionTimeExtended,
   GenerateCryptographicallyRandomBytes) are not imported by this main and stay for a build whose main imports them
   (noted where they are). Behaviour follows nxnative; the entry points that the SDK would send to a service this runtime
   does not serve (hid shared memory, fsp-srv, the file data cache, the network services) are answered here so the game
   keeps its boot path, and every answer is logged once at most.
   One of the calls the profile asks for is about the memory layout rather than a service: the `alloc_big_align on` rule
   (nn::mem::StandardAllocator blocks of 64 KB and more, 64 KB aligned), at the end of the file. */
#if defined(TOTK_GAME_UO)   /* built only for Unicorn Overlord (build_ohos.py GAMES): empty for every other game */
#include "runtime.h"
#include "game_version.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/random.h>

typedef uint32_t Result;
#define RES_OK 0u
#define RES_FAIL 0x2A2u   /* nxnative's generic failure for cut features (dm/host/hle.h:14), as ksa_hle.c and za_hle.c answer */

/* nxnative's HLE_FORCE, as ksa_movie.c and ns2_codec.c have it here: a function and its entry in a table made before
   main (constructor). runtime_uo_override searches that table first; the allocator family below has its own dispatch. */
typedef struct { const char *name; void *fn; } uo_entry;
static uo_entry g_uo_tab[32]; static int g_uo_ntab;
static void uo_add(const char *name, void *fn) {
    if (g_uo_ntab < (int)(sizeof g_uo_tab / sizeof *g_uo_tab)) g_uo_tab[g_uo_ntab++] = (uo_entry){name, fn};
    else runtime_fail("uo_hle.c: entry table full");
}
#define HLE_FORCE(sym, why, ret, fn, ...) \
    static ret fn(__VA_ARGS__); __attribute__((constructor)) static void fn##_entry(void) { uo_add(sym, (void *)fn); } static ret fn(__VA_ARGS__)

static void uo_say(const char *what) { static _Atomic unsigned n; if (atomic_fetch_add(&n, 1) < 32) fprintf(stderr, "[uo-hle] %s\n", what); }

/* ---- nn::hid: the mouse (the phone's touch screen becomes the mouse later; runtime/input.c's reader) ----
   The MouseState the shared input.c reads (40 bytes: sampling number, x, y, dx, dy, wheel x, wheel y, buttons,
   attributes; _Static_assert in input.c). UO imports the singular GetMouseState (checked against the 1.05 update's main;
   Kirby's SDK 4.4.1 has only the plural GetMouseStates), whose SDK body would read the hid shared memory this runtime does
   not map. The state is taken from input.c's own reader through the shared chain, so there stays one mouse here: it
   answers a pad-less read today (sampling number, zeros), and the touch screen becoming x / y / buttons is added there and
   reaches the game through this function. Without that reader the state is zero with a rising sampling number. */
typedef struct { int64_t sampling; int32_t x, y, dx, dy, wx, wy; uint32_t buttons, attributes; } uo_mouse;
_Static_assert(sizeof(uo_mouse) == 40, "MouseState ABI");
static Result uo_get_mouse_state(void *out) {
    static int (*states)(void *, int);   /* runtime/input.c's GetMouseStates through services.c runtime_override */
    if (!states) states = (int (*)(void *, int))runtime_override("_ZN2nn3hid14GetMouseStatesEPNS0_10MouseStateEi");
    if (!out) return RES_OK;
    if (states && states(out, 1) >= 1) {
        uo_say("hid::GetMouseState: no mouse (input.c's reader; the touch screen becomes the mouse later)");
        return RES_OK;
    }
    static _Atomic int64_t sample;
    int64_t n = atomic_fetch_add(&sample, 1) + 1;
    memset(out, 0, sizeof(uo_mouse));
    memcpy(out, &n, sizeof n);
    uo_say("hid::GetMouseState: no mouse (zero state)");
    return RES_OK;
}

/* ---- nn::hid: the pad's single-state reads (runtime/input.c's plural readers) ----
   1.05's main imports the singular GetNpadState forms for a full-key and a handheld controller and none of the plural
   ones (checked). The SDK's bodies read the hid shared memory this runtime does not map; the answer is input.c's plural
   reader with a count of 1, as za_hle.c answers Z-A's singular forms. NpadFullKeyState / NpadHandheldState are the 0x20
   bytes the shared NpadState has (input.c). */
typedef int (*uo_npad_states)(void *out, int max, const uint32_t *id);
static void uo_npad_one(const char *plural, void *out, const uint32_t *id) {
    uo_npad_states f = (uo_npad_states)runtime_override(plural);
    if (!f) runtime_fail("npad state reader missing");
    if (f(out, 1, id) < 1) memset(out, 0, 32);
}
HLE_FORCE("_ZN2nn3hid12GetNpadStateEPNS0_16NpadFullKeyStateERKj", "input.c's plural reader, one state", void,
          uo_npad_full_key, void *out, const uint32_t *id) { uo_npad_one("_ZN2nn3hid13GetNpadStatesEPNS0_16NpadFullKeyStateEiRKj", out, id); }
HLE_FORCE("_ZN2nn3hid12GetNpadStateEPNS0_17NpadHandheldStateERKj", "input.c's plural reader, one state", void,
          uo_npad_handheld, void *out, const uint32_t *id) { uo_npad_one("_ZN2nn3hid13GetNpadStatesEPNS0_17NpadHandheldStateEiRKj", out, id); }

/* ---- nn::fs ----
   CleanDirectoryRecursively: the SDK would ask fsp-srv to empty a directory of the application area (the update or
   cache folder of a game that keeps one); the host's file layer keeps the game's data folder as it is, so there is
   nothing to clean and success is the answer the game tests for. Not one of 1.05's main imports (checked): kept for a
   build whose main imports it.
   EnableGlobalFileDataCache: 1.05's main imports the two-argument form (_ZN2nn2fs25EnableGlobalFileDataCacheEPvm, the
   cache buffer and its size), whose SDK body registers that buffer with fsp-srv; this runtime serves the game's files
   itself (fs_host.c) and has no file data cache, so reads stay uncached: success, no state. */
HLE_FORCE("_ZN2nn2fs25CleanDirectoryRecursivelyEPKc", "no fsp-srv: the game's folder is left as it is, success", Result,
          uo_clean_directory, const char *path) { (void)path; uo_say("fs::CleanDirectoryRecursively: nothing to clean (no fsp-srv)"); return RES_OK; }
HLE_FORCE("_ZN2nn2fs25EnableGlobalFileDataCacheEPvm", "no host file data cache: reads stay uncached, success", Result,
          uo_enable_file_cache, void *buffer, size_t size) { (void)buffer; (void)size; uo_say("fs::EnableGlobalFileDataCache: no host cache, reads stay uncached"); return RES_OK; }

/* ---- nn::audio: the one output device's name ----
   The fixed name za_hle.c answers the older nn::audio getters with (GetActiveAudioDeviceName, SDK 20); AudioDeviceName is
   0x100 bytes. Not one of 1.05's main imports (checked): its audio is the nn::audio stream API (OpenDefaultAudioOut and
   the AudioOutBuffer calls, served by audio_out_ohos.c), and this entry answers a build that asks for the name. */
HLE_FORCE("_ZN2nn5audio15GetAudioOutNameEPNS0_15AudioDeviceNameE", "the phone's one output, a fixed name", Result,
          uo_audio_out_name, void *name) {
    if (name) { memset(name, 0, 0x100); snprintf((char *)name, 0x100, "AudioStereoJackOutput"); }
    uo_say("audio::GetAudioOutName: AudioStereoJackOutput");
    return RES_OK;
}

/* ---- nn::oe: the screen never sleeps through the system (the app owns its window) ----
   1.05's main imports both SetUserInactivityDetectionTimeExtended forms; applet_host.c already answers them with the same
   no-op for every game (inactivity_extended), and they are registered here too so UO's answers are in one place. The
   Is... form is not one of 1.05's main imports (checked) and is kept for a build that asks it: never extended, as
   za_hle.c answers it for Z-A. */
static Result uo_set_inactivity(unsigned char on) { (void)on; uo_say("oe::SetUserInactivityDetectionTimeExtended: the host never sleeps the console"); return RES_OK; }
static uint32_t uo_get_inactivity(void) { return 0; }
HLE_FORCE("_ZN2nn2oe38SetUserInactivityDetectionTimeExtendedEb", "the host never sleeps the console", Result,
          uo_set_inactivity_ex, unsigned char on) { return uo_set_inactivity(on); }
HLE_FORCE("_ZN2nn2oe44SetUserInactivityDetectionTimeExtendedUnsafeEb", "the host never sleeps the console (unsafe form)", Result,
          uo_set_inactivity_unsafe, unsigned char on) { return uo_set_inactivity(on); }
HLE_FORCE("_ZN2nn2oe37IsUserInactivityDetectionTimeExtendedEv", "never extended", uint32_t,
          uo_is_inactivity_ex, void) { return uo_get_inactivity(); }

/* ---- nn::crypto: the host's entropy source ----
   nxnative hle_os.c serves this from getentropy; the host's getrandom is the same source (offline_host.c random_bytes).
   1.05's main does not import it (its crypto imports are SHA-1 / MD5 helpers only, checked), and sdk's own calls to it
   are direct intra-module calls no HLE can bind: the entry is kept, as the profile asks, for a build whose main imports
   it (the game's random draws then come from the phone's entropy, never from a fixed seed). */
HLE_FORCE("_ZN2nn6crypto36GenerateCryptographicallyRandomBytesEPvm", "host entropy (getrandom)", void,
          uo_random_bytes, void *out, uint64_t n) {
    for (uint8_t *p = out; n; ) {
        ssize_t k = getrandom(p, n > 256 ? 256 : (size_t)n, 0);
        if (k <= 0) runtime_fail("getrandom");
        p += k; n -= (uint64_t)k;
    }
}

/* ================================ alloc_big_align ================================
   nxnative's game.tsv 010054B01AD92000: `alloc_big_align on` - nn::mem::StandardAllocator blocks of 64 KB and more are
   64 KB aligned (its hle_os.c; Vanillaware's memory pool storage). The cause, from the same profile: a memory pool's GPU
   address is big-page (64 KB) aligned on hardware; on a host that maps guest memory 1:1 the GPU address is the CPU
   address, so the pool's storage, which comes from the engine's allocator, must itself be 64 KB aligned. Without it a
   thread's ring heap keeps base 0 and the game writes to 0x268 right after the title screen.
   The binding is complete for 1.05: its main imports exactly Allocate(size), Allocate(size, alignment), Free, Reallocate,
   and the Initialize / Finalize / constructor forms (checked against the update's main dynamic symbols), and sdk defines
   all of them; sdk has no relocation to its own StandardAllocator methods, so every call in the process comes through
   main's imports and reaches these wrappers. Initialize and the constructors are not taken over: the SDK lays the
   allocator out and each wrapper delegates the real allocation to it (runtime_symbol, which never returns a host
   override), so nothing is assumed about the object's layout. A block of 64 KB or more is asked for with 64 KB - 1 extra
   bytes and the aligned block inside is returned; the real block and the requested size are remembered in a host side
   table, and Free / Reallocate / the size query look the returned pointer up there and answer with the real block, so the
   SDK allocator's own bookkeeping stays correct. A pointer that is not in the table is the SDK's and goes straight
   through, which keeps a build that binds only part of the family correct: every wrapper delegates when it has no answer.
   If a name is missing from the game's modules it is not answered at all (one red line) and the SDK's allocator stays
   untouched. The profile switch controls it: TOTK_ALLOC_BIG_ALIGN (game_version.h) compiles it in, TOTK_ALLOC_BIG_ALIGN=0
   in the environment switches it off at run time (A/B on the device). */
#if defined(TOTK_ALLOC_BIG_ALIGN)
#define UO_BIG_ALIGN 0x10000u                 /* the console's big page / the profile's alignment */
enum { UO_SA_SLOTS = 1u << 15 };             /* concurrent big blocks remembered (32 K x 1 MB chunks would be over 30 GB) */
typedef struct { void *user, *real; size_t size; } uo_sa_slot;   /* size 0: empty; SIZE_MAX: tombstone of a freed block */
static uo_sa_slot g_sa[UO_SA_SLOTS];
static pthread_mutex_t g_sa_lock = PTHREAD_MUTEX_INITIALIZER;

static int uo_sa_on(void) {
    static _Atomic int on = -1;
    int v = atomic_load_explicit(&on, memory_order_relaxed);
    if (v < 0) {
        const char *e = getenv("TOTK_ALLOC_BIG_ALIGN");
        v = !(e && *e && !strcmp(e, "0"));
        atomic_store_explicit(&on, v, memory_order_relaxed);
        fprintf(stderr, "[uo-hle] nn::mem::StandardAllocator: blocks of 64 KB and more %s (TOTK_ALLOC_BIG_ALIGN)\n",
                v ? "aligned to 64 KB (alloc_big_align on)" : "left as the SDK aligns them (TOTK_ALLOC_BIG_ALIGN=0)");
    }
    return v;
}
/* A guest thread waiting for another one's side-table update gives its virtual core up, as ksa_movie.c's lock_guest. */
static void uo_sa_lock(void) {
    if (!pthread_mutex_trylock(&g_sa_lock)) return;
    int away = runtime_core_away();
    pthread_mutex_lock(&g_sa_lock);
    runtime_core_back(&away);
}
static size_t uo_sa_hash(const void *p) {
    uint64_t x = (uint64_t)(uintptr_t)p >> 16;
    x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 29;
    return (size_t)x & (UO_SA_SLOTS - 1);
}
/* Returns 1 when the block was remembered; 0 when the table is full. */
static int uo_sa_record(void *user, void *real, size_t size) {
    size_t i = uo_sa_hash(user), tomb = UO_SA_SLOTS;
    uo_sa_lock();
    for (unsigned n = 0; n < UO_SA_SLOTS; n++, i = (i + 1) & (UO_SA_SLOTS - 1)) {
        if (g_sa[i].size == 0) { g_sa[i] = (uo_sa_slot){user, real, size ? size : 1}; pthread_mutex_unlock(&g_sa_lock); return 1; }
        if (g_sa[i].size == SIZE_MAX && tomb == UO_SA_SLOTS) tomb = i;
    }
    if (tomb != UO_SA_SLOTS) { g_sa[tomb] = (uo_sa_slot){user, real, size ? size : 1}; pthread_mutex_unlock(&g_sa_lock); return 1; }
    pthread_mutex_unlock(&g_sa_lock);
    return 0;
}
static int uo_sa_peek(const void *user, size_t *size) {
    size_t i = uo_sa_hash(user);
    uo_sa_lock();
    for (unsigned n = 0; n < UO_SA_SLOTS; n++, i = (i + 1) & (UO_SA_SLOTS - 1)) {
        if (g_sa[i].size == 0) break;
        if (g_sa[i].size != SIZE_MAX && g_sa[i].user == user) { if (size) *size = g_sa[i].size; pthread_mutex_unlock(&g_sa_lock); return 1; }
    }
    pthread_mutex_unlock(&g_sa_lock);
    return 0;   /* not ours: the SDK's own pointer */
}
static int uo_sa_take(void *user, void **real, size_t *size) {
    size_t i = uo_sa_hash(user);
    uo_sa_lock();
    for (unsigned n = 0; n < UO_SA_SLOTS; n++, i = (i + 1) & (UO_SA_SLOTS - 1)) {
        if (g_sa[i].size == 0) break;
        if (g_sa[i].size != SIZE_MAX && g_sa[i].user == user) {
            if (real) *real = g_sa[i].real;
            if (size) *size = g_sa[i].size;
            g_sa[i] = (uo_sa_slot){NULL, NULL, SIZE_MAX};
            pthread_mutex_unlock(&g_sa_lock);
            return 1;
        }
    }
    pthread_mutex_unlock(&g_sa_lock);
    return 0;
}

/* The SDK's own function under this name (never a host override: loader.c module_symbol answers defined symbols only).
   Called once per wrapper; a missing name leaves that wrapper to the SDK (one red line). */
static void *uo_sa_real(const char *name) {
    void *p = runtime_symbol(name);
    if (!p) { fprintf(stderr, "[uo-hle] \xe3\x80\x90\xe7\xba\xa2\xe3\x80\x91%s is not in the game's modules: the SDK's allocator stays\n", name); return NULL; }
    fprintf(stderr, "[uo-hle] alloc_big_align: %s is the SDK's own (blocks of 64 KB and more 64 KB aligned)\n", name);
    return p;
}

/* The aligned block inside the SDK's block, remembered with the block; the block untouched when it is already aligned
   (or when the table is full, so nothing is ever returned that Free could not find). */
static void *uo_sa_finish(void *real_block, size_t real_size, size_t size, size_t align) {
    uintptr_t p = (uintptr_t)real_block, a = (p + align - 1) & ~(uintptr_t)(align - 1);
    if (a + size > p + real_size) a = p;   /* cannot happen: real_size >= size + align - 1 */
    if (uo_sa_record((void *)a, real_block, size)) return (void *)a;
    static _Atomic int said;
    if (!atomic_exchange(&said, 1)) fprintf(stderr, "[uo-hle] alloc_big_align: side table full: blocks stay as the SDK aligned them\n");
    return real_block;
}

static void *uo_sa_alloc_body(void *(*real)(void *, size_t), void *self, size_t size) {
    if (!uo_sa_on() || size < UO_BIG_ALIGN) return real(self, size);
    void *b = real(self, size + UO_BIG_ALIGN - 1);
    if (b) return uo_sa_finish(b, size + UO_BIG_ALIGN - 1, size, UO_BIG_ALIGN);
    /* The alignment slack did not fit the allocator's space (the engine sizes its pools exactly): the plain request is
       tried rather than failing an allocation the console makes; it stays aligned only when the block happens to be. */
    b = real(self, size);
    if (!b) return NULL;
    if (!((uintptr_t)b & (UO_BIG_ALIGN - 1)) && uo_sa_record(b, b, size)) return b;
    static _Atomic int said;
    if (!atomic_exchange(&said, 1)) fprintf(stderr, "[uo-hle] alloc_big_align: no room for the alignment slack: a %zu-byte block stays unaligned\n", size);
    return b;
}
/* Allocate(size, alignment): the caller's alignment too, 64 KB as the floor. The SDK is asked for the alignment itself
   and for the slack an unaligned answer needs, so a SDK that refuses a byte alignment is not a case (the answer is placed
   by uo_sa_finish either way). */
static void *uo_sa_alloc_al_body(void *(*real)(void *, size_t, size_t), void *self, size_t size, size_t align) {
    size_t want = align > UO_BIG_ALIGN ? align : UO_BIG_ALIGN;
    if (!uo_sa_on() || (size < UO_BIG_ALIGN && align <= UO_BIG_ALIGN)) return real(self, size, align);
    void *b = real(self, size + want - 1, want);
    if (b) return uo_sa_finish(b, size + want - 1, size, want);
    b = real(self, size, align);
    if (!b) return NULL;
    if (!((uintptr_t)b & (want - 1)) && uo_sa_record(b, b, size)) return b;
    static _Atomic int said;
    if (!atomic_exchange(&said, 1)) fprintf(stderr, "[uo-hle] alloc_big_align: no room for the alignment slack: a %zu-byte block stays unaligned\n", size);
    return b;
}
static void uo_sa_free_body(void (*real)(void *, void *), void *self, void *p) {
    void *rb;
    if (p && uo_sa_take(p, &rb, NULL)) { real(self, rb); return; }
    real(self, p);
}
static size_t uo_sa_size_body(size_t (*real)(void *, void *), void *self, void *p) {
    size_t size;
    if (p && uo_sa_peek(p, &size)) return size;
    return real(self, p);
}

/* The wrappers: one per mangled entry, each caching its own SDK function (a const method's _ZNK... name is a distinct
   symbol; only the form the game imports is ever called). */
#define UO_SA_ALLOC_WRAPPER(fn, realname) \
    static void *fn(void *self, size_t size) { \
        static void *(*real)(void *, size_t); \
        if (!real && !(real = (void *(*)(void *, size_t))uo_sa_real(realname))) return NULL; \
        return uo_sa_alloc_body(real, self, size); }
#define UO_SA_ALLOC_AL_WRAPPER(fn, realname) \
    static void *fn(void *self, size_t size, size_t align) { \
        static void *(*real)(void *, size_t, size_t); \
        if (!real && !(real = (void *(*)(void *, size_t, size_t))uo_sa_real(realname))) return NULL; \
        return uo_sa_alloc_al_body(real, self, size, align); }
#define UO_SA_FREE_WRAPPER(fn, realname) \
    static void fn(void *self, void *p) { \
        static void (*real)(void *, void *); \
        if (!real && !(real = (void (*)(void *, void *))uo_sa_real(realname))) return; \
        uo_sa_free_body(real, self, p); }
#define UO_SA_SIZE_WRAPPER(fn, realname) \
    static size_t fn(void *self, void *p) { \
        static size_t (*real)(void *, void *); \
        if (!real && !(real = (size_t (*)(void *, void *))uo_sa_real(realname))) return 0; \
        return uo_sa_size_body(real, self, p); }

UO_SA_ALLOC_WRAPPER(uo_sa_alloc, "_ZN2nn3mem17StandardAllocator8AllocateEm")
UO_SA_ALLOC_WRAPPER(uo_sa_alloc_k, "_ZNK2nn3mem17StandardAllocator8AllocateEm")
UO_SA_ALLOC_AL_WRAPPER(uo_sa_alloc_al, "_ZN2nn3mem17StandardAllocator8AllocateEmm")
UO_SA_ALLOC_AL_WRAPPER(uo_sa_alloc_al_k, "_ZNK2nn3mem17StandardAllocator8AllocateEmm")
UO_SA_FREE_WRAPPER(uo_sa_free, "_ZN2nn3mem17StandardAllocator4FreeEPv")
UO_SA_FREE_WRAPPER(uo_sa_free_k, "_ZNK2nn3mem17StandardAllocator4FreeEPv")
/* The SDK's size query (GetAllocationSize here; this SDK exports GetSizeOf, one const form). main does not import it,
   so it never binds in 1.05; kept for a build that does. */
UO_SA_SIZE_WRAPPER(uo_sa_size_k, "_ZNK2nn3mem17StandardAllocator9GetSizeOfEPKv")

/* Reallocate: a block of ours is copied into a block allocated under the same rule, then the SDK's real block is freed;
   any other pointer (the SDK's own) goes straight to the SDK's Reallocate. */
static void *uo_sa_realloc_impl(void *(*real)(void *, void *, size_t), void *(*alloc)(void *, size_t), void (*freer)(void *, void *),
                                void *self, void *p, size_t size) {
    void *rb; size_t old;
    if (!p || !uo_sa_take(p, &rb, &old)) return real(self, p, size);
    void *np = uo_sa_alloc_body(alloc, self, size);
    if (np) memcpy(np, p, old < size ? old : size);
    freer(self, rb);
    return np;
}
static void *uo_sa_realloc(void *self, void *p, size_t size) {
    static void *(*real)(void *, void *, size_t); static void *(*alloc)(void *, size_t); static void (*freer)(void *, void *);
    if (!real && !(real = (void *(*)(void *, void *, size_t))uo_sa_real("_ZN2nn3mem17StandardAllocator10ReallocateEPvm"))) return NULL;
    if (!alloc && !(alloc = (void *(*)(void *, size_t))uo_sa_real("_ZN2nn3mem17StandardAllocator8AllocateEm"))) return NULL;
    if (!freer && !(freer = (void (*)(void *, void *))uo_sa_real("_ZN2nn3mem17StandardAllocator4FreeEPv"))) return NULL;
    return uo_sa_realloc_impl(real, alloc, freer, self, p, size);
}
static void *uo_sa_realloc_k(void *self, void *p, size_t size) {
    static void *(*real)(void *, void *, size_t); static void *(*alloc)(void *, size_t); static void (*freer)(void *, void *);
    if (!real && !(real = (void *(*)(void *, void *, size_t))uo_sa_real("_ZNK2nn3mem17StandardAllocator10ReallocateEPvm"))) return NULL;
    if (!alloc && !(alloc = (void *(*)(void *, size_t))uo_sa_real("_ZN2nn3mem17StandardAllocator8AllocateEm"))) return NULL;
    if (!freer && !(freer = (void (*)(void *, void *))uo_sa_real("_ZN2nn3mem17StandardAllocator4FreeEPv"))) return NULL;
    return uo_sa_realloc_impl(real, alloc, freer, self, p, size);
}

static const struct { const char *name; void *fn; } g_sa_tab[] = {
    {"_ZN2nn3mem17StandardAllocator8AllocateEm", (void *)uo_sa_alloc},
    {"_ZNK2nn3mem17StandardAllocator8AllocateEm", (void *)uo_sa_alloc_k},
    {"_ZN2nn3mem17StandardAllocator8AllocateEmm", (void *)uo_sa_alloc_al},
    {"_ZNK2nn3mem17StandardAllocator8AllocateEmm", (void *)uo_sa_alloc_al_k},
    {"_ZN2nn3mem17StandardAllocator4FreeEPv", (void *)uo_sa_free},
    {"_ZNK2nn3mem17StandardAllocator4FreeEPv", (void *)uo_sa_free_k},
    {"_ZN2nn3mem17StandardAllocator10ReallocateEPvm", (void *)uo_sa_realloc},
    {"_ZNK2nn3mem17StandardAllocator10ReallocateEPvm", (void *)uo_sa_realloc_k},
    {"_ZNK2nn3mem17StandardAllocator9GetSizeOfEPKv", (void *)uo_sa_size_k},
};
#endif /* TOTK_ALLOC_BIG_ALIGN */

/* ---- the offline console: nn::nifm, nn::socket, nn::ssl, nn::ldn, nn::account's network calls, nn::prepo ----
   1.05's main imports nn::nifm::Initialize / SubmitNetworkRequest / IsNetworkAvailable, the socket and ssl clients and the
   account calls (checked against its dynamic symbols); the SDK's own versions open services this runtime does not serve,
   and sm answers an unknown service by stopping the boot ("IPC service not implemented"). runtime/offline_host.c is the
   offline console every Switch 2 game here runs with; services.c's chain asks it for GAME_NS2 builds only, and UO is not
   one, so its table is asked here. The only name it shares with the shared chain is applet_host.c's exit-request section
   no-op pair (the same answer), so asking it first changes nothing else; every network call fails and the game keeps its
   offline paths. */
static void *uo_offline(const char *name) {
    static void *(*offline)(const char *);
    if (!offline) offline = (void *(*)(const char *))runtime_offline_override;
    return offline ? offline(name) : NULL;
}
/* Two of those calls 1.05 imports under another mangling than offline_host.c answers (checked: nifm's address getter takes
   a plain in_addr, the socket's fcntl is variadic); without an answer the SDK would open nifm:u / bsd:u through sm, which
   this runtime does not serve, and stop the boot. */
HLE_FORCE("_ZN2nn4nifm26GetCurrentPrimaryIpAddressEP7in_addr", "no network: no address", Result,
          uo_nifm_ip, void *addr) { if (addr) memset(addr, 0, 4); uo_say("nifm::GetCurrentPrimaryIpAddress: no network, no address"); return RES_FAIL; }
HLE_FORCE("_ZN2nn6socket5FcntlEiiz", "no network: no socket to control", int,
          uo_socket_fcntl, int fd, int cmd, ...) { (void)fd; (void)cmd; uo_say("socket::Fcntl: no sockets (offline)"); return -1; }

void *runtime_uo_override(const char *name) {
    static _Atomic int ready;
    if (!atomic_exchange(&ready, 1)) {
        fprintf(stderr, "[uo-hle] %s %s: %d host answer(s) (uo_hle.c)\n", GAME_NAME, TOTK_GAME_VERSION, g_uo_ntab);
#if defined(TOTK_ALLOC_BIG_ALIGN)
        if (getenv("TOTK_ALLOC_BIG_ALIGN")) fprintf(stderr, "[uo-hle] TOTK_ALLOC_BIG_ALIGN=%s (the block alignment of nn::mem::StandardAllocator)\n", getenv("TOTK_ALLOC_BIG_ALIGN"));
#endif
    }
    for (int i = 0; i < g_uo_ntab; i++) if (!strcmp(name, g_uo_tab[i].name)) return g_uo_tab[i].fn;
    /* Overloads the exact names above do not spell: matched by method name, so another arity or cv-qualification still
       gets the same answer (the SDK's signatures differ between games, not within one). */
    if (strstr(name, "nn3hid13GetMouseState")) return (void *)uo_get_mouse_state;
    if (strstr(name, "nn2fs25CleanDirectoryRecursively")) return (void *)uo_clean_directory;
    if (strstr(name, "nn2fs25EnableGlobalFileDataCache")) return (void *)uo_enable_file_cache;
    if (strstr(name, "nn5audio15GetAudioOutName")) return (void *)uo_audio_out_name;
    if (strstr(name, "nn2oe44SetUserInactivityDetectionTimeExtendedUnsafe")) return (void *)uo_set_inactivity_ex;
    if (strstr(name, "nn2oe38SetUserInactivityDetectionTimeExtended")) return (void *)uo_set_inactivity_ex;
    if (strstr(name, "nn2oe37IsUserInactivityDetectionTimeExtended")) return (void *)uo_is_inactivity_ex;
#if defined(TOTK_ALLOC_BIG_ALIGN)
    for (size_t i = 0; i < sizeof g_sa_tab / sizeof *g_sa_tab; i++) if (!strcmp(name, g_sa_tab[i].name)) return g_sa_tab[i].fn;
#endif
    { void *offline = uo_offline(name); if (offline) return offline; }   /* the offline console (nifm / socket / ssl / ...) */
    return NULL;
}
#endif /* TOTK_GAME_UO */
