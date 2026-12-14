/* WebM Vorbis from the SDK extractor. Ogg framing and block timing adapted
   from SW5 sw5_movie_be.c (MIT), with the same fixed stb_vorbis decoder. */
#define STB_VORBIS_NO_STDIO
#define STB_VORBIS_NO_PULLDATA_API
#define STB_VORBIS_NO_INTEGER_CONVERSION
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Weverything"
#elif defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-variable"
#pragma GCC diagnostic ignored "-Wunused-but-set-variable"
#pragma GCC diagnostic ignored "-Wunused-value"
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wsign-compare"
#pragma GCC diagnostic ignored "-Wimplicit-fallthrough"
#pragma GCC diagnostic ignored "-Wmisleading-indentation"
#pragma GCC diagnostic ignored "-Wmaybe-uninitialized"
#pragma GCC diagnostic ignored "-Wtype-limits"
#pragma GCC diagnostic ignored "-Wshift-negative-value"
#endif
#include "../third_party/stb_vorbis/stb_vorbis.c"
#if defined(__clang__)
#pragma clang diagnostic pop
#elif defined(__GNUC__)
#pragma GCC diagnostic pop
#endif
/* stb_vorbis' short macro names, not needed past its own code */
#undef L
#undef C
#undef R
#undef CHECK
#undef TRUE
#undef FALSE
#undef NO_CODE
#undef EOP
#undef INVALID_BITS
#undef DECODE
#undef DECODE_RAW
#undef LINE_OP
typedef struct {
    stb_vorbis *vb;
    uint32_t ogg_seq;
    int64_t ogg_gran;
    uint8_t *headers, *page;
    int length, prev, capacity, held;
    int16_t *hold;
} DqAudio;

static bool (*dq_find_buf)(const void *, const char *, void **);
static void *(*dq_data)(const void *);
static size_t (*dq_size)(const void *);
/* The demuxer hands over raw Vorbis packets (WebM blocks); stb_vorbis reads Ogg pages, so each packet goes in as one page
   of its own. The page CRC is filled in: stb_vorbis checks it while it resynchronises after an error (hle_movie.c:307-321).
   out needs n + 27 + 255 bytes; n < 65025. */
static uint32_t g_dq_crc[256];
static void dq_crc_init(void) {
    for (uint32_t i = 0; i < 256; i++) { uint32_t r = i << 24; for (int k = 0; k < 8; k++) r = r & 0x80000000u ? r << 1 ^ 0x04c11db7u : r << 1; g_dq_crc[i] = r; }
}
static uint32_t dq_ogg_crc(const uint8_t *p, size_t n) {
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    pthread_once(&once, dq_crc_init);
    uint32_t c = 0; for (size_t i = 0; i < n; i++) c = c << 8 ^ g_dq_crc[(c >> 24 ^ p[i]) & 0xff]; return c;
}
static size_t dq_ogg_page(DqAudio *b, uint8_t *out, const uint8_t *pkt, int n, int bos) {
    int seg = n / 255 + 1; uint8_t *h = out;
    memcpy(h, "OggS", 4); h[4] = 0; h[5] = bos ? 2 : 0;
    int64_t g = b->ogg_gran; memcpy(h + 6, &g, 8); uint32_t sn = 0x444d5642u; memcpy(h + 14, &sn, 4);   /* granule; serial "BVMD" */
    uint32_t q = b->ogg_seq++; memcpy(h + 18, &q, 4); memset(h + 22, 0, 4); h[26] = (uint8_t)seg;
    for (int i = 0; i < seg - 1; i++) h[27 + i] = 255;
    h[27 + seg - 1] = (uint8_t)(n % 255);
    memcpy(h + 27 + seg, pkt, (size_t)n);
    size_t len = 27 + (size_t)seg + (size_t)n; uint32_t c = dq_ogg_crc(out, len); memcpy(h + 22, &c, 4);
    return len;
}
static void dq_audio_reset(DqAudio *a) {
    if (a->vb) stb_vorbis_close(a->vb);
    a->vb = NULL; a->prev = a->held = 0;
    a->ogg_seq = 3; a->ogg_gran = 0;
}
static void dq_audio_close(DqAudio *a) {
    dq_audio_reset(a);
    free(a->headers); free(a->page); free(a->hold);
    *a = (DqAudio){0};
}
static int dq_audio_open(DqAudio *a, int ch, int rate) {
    int used, err;
    if (!a->headers) return 0;
    /* stb initializes a shared CRC table on open. Serialize the two tracks. */
    static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
    pthread_mutex_lock(&lock);
    a->vb = stb_vorbis_open_pushdata(a->headers, a->length, &used, &err, NULL);
    pthread_mutex_unlock(&lock);
    if (!a->vb) return 0;
    stb_vorbis_info info = stb_vorbis_get_info(a->vb);
    if (info.channels != ch || info.sample_rate != (unsigned)rate) {
        dq_audio_reset(a); return 0;
    }
    return 1;
}
static int dq_audio_configure(DqAudio *a, void *format, int ch, int rate) {
    if (!dq_find_buf || !dq_data || !dq_size) return 0;
    static const uint8_t comment[16] = {3,'v','o','r','b','i','s',[15]=1};
    uint8_t *csd[2]; size_t n[2];
    for (int i = 0; i < 2; i++) {
        void *b = NULL;
        if (!dq_find_buf(format, i ? "csd-1" : "csd-0", &b) || !b ||
            !(csd[i] = dq_data(b)) || (n[i] = dq_size(b)) < 7 || n[i] >= 65025 ||
            csd[i][0] != (i ? 5 : 1) || memcmp(csd[i]+1,"vorbis",6)) return 0;
    }
    uint8_t *h = a->headers = malloc(n[0]+n[1]+sizeof comment+3*282);
    if (!h) runtime_fail("Vorbis header allocation");
    size_t len = dq_ogg_page(a,h,csd[0],(int)n[0],1);
    len += dq_ogg_page(a,h+len,comment,sizeof comment,0);
    len += dq_ogg_page(a,h+len,csd[1],(int)n[1],0);
    a->length = (int)len;
    if (!dq_audio_open(a,ch,rate)) { dq_audio_close(a); return 0; }
    return 1;
}
/* A packet's duration is the distance between window centres. Keep any
   surplus for the next packet across small/large block transitions. */
static int dq_audio_packet(DqAudio *a, const uint8_t *p, int n, int ch, int rate, uint8_t *out) {
    if (!a->vb && !dq_audio_open(a,ch,rate)) return -1;
    if (n <= 0 || n >= 65025 || (p[0] & 1)) return -1;
    int mode = (p[0] >> 1) & ((1 << ilog(a->vb->mode_count-1))-1);
    if (mode >= a->vb->mode_count) return -1;
    int cur = a->vb->blocksize[a->vb->mode_config[mode].blockflag], prev = a->prev;
    a->prev = cur;
    if (!a->page && !(a->page = malloc(65025+282))) runtime_fail("Vorbis packet allocation");
    int len = (int)dq_ogg_page(a,a->page,p,n,0), channels=0, samples=0;
    float **pcm = NULL;
    stb_vorbis_decode_frame_pushdata(a->vb,a->page,len,&channels,&pcm,&samples);
    if (a->vb->page_crc_tests >= 0) return -1;
    if (!samples) return 0;
    if (!pcm || channels != ch || samples < 0 || samples > 8192 || a->held > 8192*ch) return -1;
    a->ogg_gran += samples;
    int total = a->held + samples*ch;
    if (total > a->capacity) {
        int16_t *tmp = realloc(a->hold,total*sizeof *tmp);
        if (!tmp) runtime_fail("Vorbis PCM allocation");
        a->hold = tmp; a->capacity = total;
    }
    for (int i=0; i<samples; i++) for (int c=0; c<ch; c++) {
        float v = pcm[c][i]*32767.f;
        a->hold[a->held++] = (int16_t)(v != v ? 0 : v > 32767 ? 32767 : v < -32768 ? -32768 : v);
    }
    int give = prev ? (prev+cur)/4*ch : 0;
    if (give > a->held) give = a->held;
    if (give > 4096*ch) return -1;
    memcpy(out,a->hold,give*2);
    a->held -= give;
    memmove(a->hold,a->hold+give,a->held*2);
    return give*2;
}
