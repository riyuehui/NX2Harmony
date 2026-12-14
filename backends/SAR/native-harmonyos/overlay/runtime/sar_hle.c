/* 13 Sentinels: Aegis Rim (Asia) 1.00: minimal, independently compiled host answers for its actual SDK 11.4.3 imports.
   loader.c asks runtime_sar_override before the shared runtime_override chain. Only exact, checked mangled names are
   answered here. GetAudioOutName(const AudioOut *) is still deliberately left to its module until its return/object ABI
   has been established; the audio_out_ohos.c audout:u server is separate. The SDK 11 movie decoder is now taken over by
   ksa_movie.c (asked first below): SAR's cutscenes are H.264 / NV12 / CPU-buffer, which movie_host.c (VP9 only) handed
   back to the module, where the SDK's DecoderImpl reaches NVDEC through nvdrv and the guest Breaks. */
#if defined(TOTK_GAME_SAR)
#include "runtime.h"
#include "game_version.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t Result;
#define RES_OK 0u

static void sar_say(const char *what) {
    static _Atomic unsigned n;
    if (atomic_fetch_add(&n, 1) < 32) fprintf(stderr, "[sar-hle] %s\n", what);
}

/* input.c owns the MouseState reader. This game imports the singular form; delegate to the plural reader with count 1. */
typedef struct { int64_t sampling; int32_t x, y, dx, dy, wx, wy; uint32_t buttons, attributes; } SarMouseState;
_Static_assert(sizeof(SarMouseState) == 40, "MouseState ABI");
static Result sar_get_mouse_state(void *out) {
    static int (*states)(void *, int);
    if (!states) states = (int (*)(void *, int))runtime_override("_ZN2nn3hid14GetMouseStatesEPNS0_10MouseStateEi");
    if (!out) return RES_OK;
    if (states && states(out, 1) >= 1) {
        sar_say("hid::GetMouseState: input.c plural reader, one state");
        return RES_OK;
    }
    static _Atomic int64_t sample;
    int64_t n = atomic_fetch_add(&sample, 1) + 1;
    memset(out, 0, sizeof(SarMouseState));
    memcpy(out, &n, sizeof n);
    sar_say("hid::GetMouseState: zero state fallback");
    return RES_OK;
}

/* fs_host.c serves files directly and has no fsp-srv global data cache. Directory cleanup is not forwarded to a host
   path here: the minimal answer leaves the application's files untouched and reports success, as the UO profile does. */
static Result sar_clean_directory(const char *path) {
    (void)path;
    sar_say("fs::CleanDirectoryRecursively: no fsp-srv, files left untouched");
    return RES_OK;
}
static Result sar_enable_file_cache(void *buffer, size_t size) {
    (void)buffer; (void)size;
    sar_say("fs::EnableGlobalFileDataCache: no host cache, reads stay uncached");
    return RES_OK;
}
static Result sar_set_inactivity_unsafe(unsigned char on) {
    (void)on;
    sar_say("oe::SetUserInactivityDetectionTimeExtendedUnsafe: host owns the window lifecycle");
    return RES_OK;
}

static const struct { const char *name; void *fn; } g_sar_basic[] = {
    {"_ZN2nn3hid13GetMouseStateEPNS0_10MouseStateE", (void *)sar_get_mouse_state},
    {"_ZN2nn2fs25CleanDirectoryRecursivelyEPKc", (void *)sar_clean_directory},
    {"_ZN2nn2fs25EnableGlobalFileDataCacheEPvm", (void *)sar_enable_file_cache},
    {"_ZN2nn2oe44SetUserInactivityDetectionTimeExtendedUnsafeEb", (void *)sar_set_inactivity_unsafe},
};

/* nxnative's SAR profile has alloc_big_align=on. Wrap only the non-const Allocate(size), Allocate(size, alignment),
   Free and Reallocate forms imported by this main. Initialize, Finalize and constructors remain the SDK's own code.
   A block of at least 64 KiB receives 64 KiB alignment; a host side table maps the returned pointer to the SDK's real
   block so Free and Reallocate preserve the SDK allocator's bookkeeping. */
#if defined(TOTK_ALLOC_BIG_ALIGN)
#define SAR_BIG_ALIGN 0x10000u
enum { SAR_SA_SLOTS = 1u << 15 };
typedef struct { void *user, *real; size_t size; } SarSaSlot;   /* size 0: empty; SIZE_MAX: tombstone */
static SarSaSlot g_sar_sa[SAR_SA_SLOTS];
static pthread_mutex_t g_sar_sa_lock = PTHREAD_MUTEX_INITIALIZER;

static int sar_sa_on(void) {
    static _Atomic int on = -1;
    int v = atomic_load_explicit(&on, memory_order_relaxed);
    if (v < 0) {
        const char *e = getenv("TOTK_ALLOC_BIG_ALIGN");
        v = !(e && *e && !strcmp(e, "0"));
        atomic_store_explicit(&on, v, memory_order_relaxed);
        fprintf(stderr, "[sar-hle] StandardAllocator big blocks: %s\n",
                v ? "64 KiB aligned (alloc_big_align on)" : "SDK alignment (TOTK_ALLOC_BIG_ALIGN=0)");
    }
    return v;
}
static void sar_sa_lock(void) {
    if (!pthread_mutex_trylock(&g_sar_sa_lock)) return;
    int away = runtime_core_away();
    pthread_mutex_lock(&g_sar_sa_lock);
    runtime_core_back(&away);
}
static size_t sar_sa_hash(const void *p) {
    uint64_t x = (uint64_t)(uintptr_t)p >> 16;
    x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 29;
    return (size_t)x & (SAR_SA_SLOTS - 1);
}
static int sar_sa_record(void *user, void *real, size_t size) {
    size_t i = sar_sa_hash(user), tomb = SAR_SA_SLOTS;
    sar_sa_lock();
    for (unsigned n = 0; n < SAR_SA_SLOTS; n++, i = (i + 1) & (SAR_SA_SLOTS - 1)) {
        if (g_sar_sa[i].size == 0) {
            g_sar_sa[i] = (SarSaSlot){user, real, size ? size : 1};
            pthread_mutex_unlock(&g_sar_sa_lock); return 1;
        }
        if (g_sar_sa[i].size == SIZE_MAX && tomb == SAR_SA_SLOTS) tomb = i;
    }
    if (tomb != SAR_SA_SLOTS) {
        g_sar_sa[tomb] = (SarSaSlot){user, real, size ? size : 1};
        pthread_mutex_unlock(&g_sar_sa_lock); return 1;
    }
    pthread_mutex_unlock(&g_sar_sa_lock); return 0;
}
static int sar_sa_take(void *user, void **real, size_t *size) {
    size_t i = sar_sa_hash(user);
    sar_sa_lock();
    for (unsigned n = 0; n < SAR_SA_SLOTS; n++, i = (i + 1) & (SAR_SA_SLOTS - 1)) {
        if (g_sar_sa[i].size == 0) break;
        if (g_sar_sa[i].size != SIZE_MAX && g_sar_sa[i].user == user) {
            if (real) *real = g_sar_sa[i].real;
            if (size) *size = g_sar_sa[i].size;
            g_sar_sa[i] = (SarSaSlot){NULL, NULL, SIZE_MAX};
            pthread_mutex_unlock(&g_sar_sa_lock); return 1;
        }
    }
    pthread_mutex_unlock(&g_sar_sa_lock); return 0;
}
static void *sar_sa_real(const char *name) {
    void *p = runtime_symbol(name);   /* defined guest symbol only, never a host override */
    if (!p) fprintf(stderr, "[sar-hle] allocator symbol absent, wrapper disabled: %s\n", name);
    return p;
}
static void *sar_sa_finish(void *real_block, size_t real_size, size_t size, size_t align) {
    uintptr_t p = (uintptr_t)real_block, a = (p + align - 1) & ~(uintptr_t)(align - 1);
    if (a + size > p + real_size) a = p;
    if (sar_sa_record((void *)a, real_block, size)) return (void *)a;
    static _Atomic int said;
    if (!atomic_exchange(&said, 1)) fprintf(stderr, "[sar-hle] allocator side table full; SDK alignment retained\n");
    return real_block;
}
static void *sar_sa_alloc_body(void *(*real)(void *, size_t), void *self, size_t size) {
    if (!sar_sa_on() || size < SAR_BIG_ALIGN || size > SIZE_MAX - (SAR_BIG_ALIGN - 1)) return real(self, size);
    void *b = real(self, size + SAR_BIG_ALIGN - 1);
    if (b) return sar_sa_finish(b, size + SAR_BIG_ALIGN - 1, size, SAR_BIG_ALIGN);
    b = real(self, size);   /* an exactly sized pool may not have room for alignment slack */
    if (!b) return NULL;
    if (!((uintptr_t)b & (SAR_BIG_ALIGN - 1)) && sar_sa_record(b, b, size)) return b;
    fprintf(stderr, "[sar-hle] allocator alignment slack unavailable for a %zu-byte block\n", size);
    return b;
}
static void *sar_sa_alloc_al_body(void *(*real)(void *, size_t, size_t), void *self, size_t size, size_t align) {
    if (!align || (align & (align - 1))) return real(self, size, align);
    size_t want = align > SAR_BIG_ALIGN ? align : SAR_BIG_ALIGN;
    if (!sar_sa_on() || (size < SAR_BIG_ALIGN && align <= SAR_BIG_ALIGN) || size > SIZE_MAX - (want - 1))
        return real(self, size, align);
    void *b = real(self, size + want - 1, want);
    if (b) return sar_sa_finish(b, size + want - 1, size, want);
    b = real(self, size, align);
    if (!b) return NULL;
    if (!((uintptr_t)b & (want - 1)) && sar_sa_record(b, b, size)) return b;
    fprintf(stderr, "[sar-hle] allocator alignment slack unavailable for a %zu-byte block\n", size);
    return b;
}
static void *sar_sa_alloc(void *self, size_t size) {
    static void *(*real)(void *, size_t);
    if (!real && !(real = (void *(*)(void *, size_t))sar_sa_real("_ZN2nn3mem17StandardAllocator8AllocateEm"))) return NULL;
    return sar_sa_alloc_body(real, self, size);
}
static void *sar_sa_alloc_al(void *self, size_t size, size_t align) {
    static void *(*real)(void *, size_t, size_t);
    if (!real && !(real = (void *(*)(void *, size_t, size_t))sar_sa_real("_ZN2nn3mem17StandardAllocator8AllocateEmm"))) return NULL;
    return sar_sa_alloc_al_body(real, self, size, align);
}
static void sar_sa_free(void *self, void *p) {
    static void (*real)(void *, void *);
    if (!real && !(real = (void (*)(void *, void *))sar_sa_real("_ZN2nn3mem17StandardAllocator4FreeEPv"))) return;
    void *rb;
    if (p && sar_sa_take(p, &rb, NULL)) p = rb;
    real(self, p);
}
static void *sar_sa_realloc(void *self, void *p, size_t size) {
    static void *(*real)(void *, void *, size_t);
    static void *(*alloc)(void *, size_t);
    static void (*freer)(void *, void *);
    if (!real && !(real = (void *(*)(void *, void *, size_t))sar_sa_real("_ZN2nn3mem17StandardAllocator10ReallocateEPvm"))) return NULL;
    if (!alloc && !(alloc = (void *(*)(void *, size_t))sar_sa_real("_ZN2nn3mem17StandardAllocator8AllocateEm"))) return NULL;
    if (!freer && !(freer = (void (*)(void *, void *))sar_sa_real("_ZN2nn3mem17StandardAllocator4FreeEPv"))) return NULL;
    void *rb; size_t old;
    if (!p || !sar_sa_take(p, &rb, &old)) return real(self, p, size);
    void *np = sar_sa_alloc_body(alloc, self, size);
    if (np) memcpy(np, p, old < size ? old : size);
    freer(self, rb);
    return np;
}
static const struct { const char *name; void *fn; } g_sar_sa_overrides[] = {
    {"_ZN2nn3mem17StandardAllocator8AllocateEm", (void *)sar_sa_alloc},
    {"_ZN2nn3mem17StandardAllocator8AllocateEmm", (void *)sar_sa_alloc_al},
    {"_ZN2nn3mem17StandardAllocator4FreeEPv", (void *)sar_sa_free},
    {"_ZN2nn3mem17StandardAllocator10ReallocateEPvm", (void *)sar_sa_realloc},
};
#endif /* TOTK_ALLOC_BIG_ALIGN */

/* ksa_movie.c, compiled for SAR too (build_ohos.py GAMES["sar0"]): the movie::Decoder host and the NvOsDrv* safety net.
   Asked before the tables below and before the shared chain, so it wins over movie_host.c's VP9-only entries, which know
   the same method names (as ksa_hle.c does for Kirby). */
void *ksa_movie_override(const char *name);

void *runtime_sar_override(const char *name) {
    static _Atomic int ready;
    if (!atomic_exchange(&ready, 1))
        fprintf(stderr, "[sar-hle] %s %s: minimal verified SDK 11 host answers\n", GAME_NAME, TOTK_GAME_VERSION);
    { void *movie = ksa_movie_override(name); if (movie) return movie; }
    for (size_t i = 0; i < sizeof g_sar_basic / sizeof *g_sar_basic; i++)
        if (!strcmp(name, g_sar_basic[i].name)) return g_sar_basic[i].fn;
#if defined(TOTK_ALLOC_BIG_ALIGN)
    for (size_t i = 0; i < sizeof g_sar_sa_overrides / sizeof *g_sar_sa_overrides; i++)
        if (!strcmp(name, g_sar_sa_overrides[i].name)) return g_sar_sa_overrides[i].fn;
#endif
    return runtime_offline_override(name);   /* nifm / socket / ssl / account / prepo; no GAME_NS2 gate in offline_host.c */
}
#endif /* TOTK_GAME_SAR */
