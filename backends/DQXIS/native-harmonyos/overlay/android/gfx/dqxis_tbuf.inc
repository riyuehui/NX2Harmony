/* UE buffer fetches in the generic 2D shader seed. Two bits per descriptor
   binding: 0 unchanged, 1 float, 2 uint, 3 sint. Only the direct
   Load -> Image -> ImageFetch(ivec2, Lod 0) pattern is eligible.
   Preserve the original result bits when the bound view is integer. */
#include "dqxis_light.inc"
static unsigned dq_light_loops(const char *key, int stage) {
    if (stage==5 && !strncmp(key,"75ce37340dc04b55",16)) return 2;
    if (stage==5 && !strncmp(key,"3e59a0da5337a2c7",16)) return 4;
    if (stage==1 && !strncmp(key,"7a907e37a9d9b612",16)) return 2;
    if (stage==1 && !strncmp(key,"fbb8ff552ecb57e9",16)) return 1;
    return 0;
}
static int dq_tbuf_patch(char **bytes, size_t *size, uint64_t mask, unsigned light_loops) {
    const uint32_t *w = (const uint32_t *)*bytes;
    size_t n = *size / 4;
    if (!mask || *size % 4 || n < 5 || n > (1u << 22) || w[0] != 0x07230203 ||
        !w[3] || w[3] > (1u << 20)) return 0;
    uint32_t bound = w[3], next = bound;
    typedef struct { uint32_t binding, var, x, type, a, b, coord; } Info;
    Info *id = calloc(bound, sizeof *id);
    uint32_t *out = malloc((n * 6 + 256) * sizeof *out);
    if (!id || !out) goto fail;
    uint32_t scalar[4] = {0}, vec[4] = {0}, image[4] = {0}, ptr[4] = {0};
    uint32_t vars[32] = {0}, types[32] = {0}, used = 0, fetched = 0;
    uint32_t requested = 0;
    for (unsigned b=0;b<32;b++) if ((mask >> (2*b)) & 3) requested |= 1u << b;
    uint32_t boolean=0, zero[4]={0}, coord_types=0;
    int cap = 0, query = 0;
    size_t functions = 0;
    for (size_t i = 5, k; i < n; i += k) {
        const uint32_t *p = w + i;
        k = p[0] >> 16;
        if (!k || k > n - i) goto fail;
        unsigned op = p[0] & 65535;
        if (op == 17 && k == 2 && p[1] == 46) cap = 1; /* SampledBuffer */
        if (op == 17 && k==2 && p[1]==50) query=1;
        if (op == 20 && k==2) boolean=p[1];
        if (op == 246 && !light_loops) goto fail;
        if (op == 54 && !functions) functions = i;
        if (op == 71 && k == 4 && p[2] == 33 && p[3] < 32 && p[1] < bound &&
            ((mask >> (2*p[3])) & 3)) id[p[1]].binding = p[3]+1;
        if (op == 21 && k == 4 && p[1] < bound && p[2] == 32) scalar[p[3] ? 3 : 2] = p[1];
        if (op == 22 && k == 3 && p[1] < bound && p[2] == 32) scalar[1] = p[1];
        if (op == 23 && k == 4 && p[1] < bound) {
            id[p[1]].a = p[2]; id[p[1]].b = p[3];
            for (int c=1;c<=3;c++) if (scalar[c]==p[2] && p[3]==4) vec[c]=p[1];
        }
        if (op == 43 && k == 4 && p[2] < bound && !p[3]) id[p[2]].type = 43;
        if (op == 80 && k == 5 && p[1] < bound && p[2] < bound && id[p[1]].b == 2 &&
            (id[p[1]].a == scalar[2] || id[p[1]].a == scalar[3])) {
            id[p[2]].x = p[3];
            id[p[2]].coord = id[p[1]].a == scalar[2] ? 2 : 3;
        }
        if (op == 59 && k >= 4 && p[2] < bound && id[p[2]].binding) {
            unsigned b = id[p[2]].binding-1;
            if (k != 4 || p[3] || vars[b]) goto fail;
            vars[b] = p[2]; types[b] = (mask >> (2*b)) & 3;
            id[p[2]].var = p[2]; used |= 1u << b;
        }
        if ((op == 61 || op == 100) && k >= 4 && p[3] < bound && id[p[3]].var) {
            if (k != 4 || p[2] >= bound || (op == 61 && id[p[3]].var != p[3]) ||
                (op == 100 && id[p[3]].type != 61)) goto fail;
            id[p[2]].var = id[p[3]].var;
            id[p[2]].type = op;
        }
        if (op >= 86 && op <= 107 && op != 100 && k >= 4 && p[3] < bound && id[p[3]].var) {
            if (op != 95 || k != 7 || p[5] != 2 || p[6] >= bound || id[p[6]].type != 43 ||
                p[4] >= bound || !id[p[4]].x || id[p[3]].type != 100 || p[1] != vec[1]) goto fail;
            coord_types |= 1u << id[p[4]].coord;
            fetched |= 1u << (id[id[p[3]].var].binding-1);
        }
    }
    if (!functions || used != requested || used != fetched) goto fail;
    size_t j = 5;
    memcpy(out,w,20);
#define DQ_EMIT(...) do { const uint32_t a[] = {__VA_ARGS__}; memcpy(out+j,a,sizeof a); j += sizeof a/4; } while(0)
    if (!query) DQ_EMIT((2u<<16)|17,50);
    if (!cap) DQ_EMIT((2u<<16)|17,46);
    for (size_t i=5,k; i<n; i+=k) {
        const uint32_t *p=w+i;
        k=p[0]>>16;
        unsigned op=p[0]&65535;
        if (i == functions) {
            if (!boolean) { boolean=next++; DQ_EMIT((2u<<16)|20,boolean); }
            for (int c=2;c<=3;c++) if (coord_types & (1u<<c)) {
                zero[c]=next++; DQ_EMIT((4u<<16)|43,scalar[c],zero[c],0);
            }
            for (unsigned b=0;b<32;b++) if (vars[b]) {
                uint32_t c=types[b];
                if (!image[c]) {
                    /* OpTypeInt and OpTypeVector may already exist. Reuse them
                       to avoid duplicate non-aggregate type declarations. */
                    if (!scalar[c]) { scalar[c]=next++; DQ_EMIT((4u<<16)|21,scalar[c],32,c==3); }
                    if (!vec[c]) { vec[c]=next++; DQ_EMIT((4u<<16)|23,vec[c],scalar[c],4); }
                    image[c]=next++; ptr[c]=next++;
                    DQ_EMIT((9u<<16)|25,image[c],scalar[c],5,0,0,0,1,0);
                    DQ_EMIT((4u<<16)|32,ptr[c],0,image[c]);
                }
                DQ_EMIT((4u<<16)|59,ptr[c],vars[b],0);
            }
        }
        if (op==59 && k>=4 && p[2]<bound && id[p[2]].binding) continue;
        if ((op==61 || op==100 || op==95) && k>=4 && p[3]<bound && id[p[3]].var) {
            uint32_t var=id[p[3]].var, c=types[id[var].binding-1];
            if (op==95) {
                uint32_t result=c==1 ? p[2] : next++;
                /* Query the actual Vulkan view length, including any device
                   limit. Treat a negative index as out of range as well.
                   For invalid vertices use the first element of this view. */
                uint32_t t=id[p[4]].coord, x=id[p[4]].x;
                uint32_t limit=next++, valid=next++, safe=next++;
                DQ_EMIT((4u<<16)|104,scalar[t],limit,p[3]);
                DQ_EMIT((5u<<16)|176,boolean,valid,x,limit);
                DQ_EMIT((6u<<16)|169,scalar[t],safe,valid,x,zero[t]);
                DQ_EMIT((5u<<16)|95,vec[c],result,p[3],safe);
                if (c!=1) DQ_EMIT((4u<<16)|124,p[1],p[2],result);
            } else DQ_EMIT((4u<<16)|61,image[c],p[2],var);
            continue;
        }
        memcpy(out+j,p,k*4); j+=k;
    }
#undef DQ_EMIT
    out[3]=next;
    char *module=(char *)out;
    size_t len=j*4;
    if (light_loops && !dq_bound_light_loops(&module,&len,light_loops)) goto fail;
    free(id); free(*bytes); *bytes=module; *size=len;
    return 1;
fail:
    free(id); free(out); return 0;
}
