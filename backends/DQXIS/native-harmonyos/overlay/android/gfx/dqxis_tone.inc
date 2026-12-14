/* DQXIS fragment tone mapper. Binding 3 is the full-resolution HDR scene.
   Map its linear RGB directly into the UNORM output before AA and UI.
   Only accept the known single-entry sample and four scalar stores.
   Alpha carries luma for the subsequent FXAA pass. Compute it from the
   same display RGB. Preserve coordinates, viewport and descriptor layout. */
static int dq_tone_key(const char *key) {
    return !strncmp(key,"9056490463e3bfd6",16) || !strncmp(key,"91fd1812b7c7e3c4",16);
}
static int dq_scene_tone(char **bytes, size_t *size) {
    const uint32_t *w=(const uint32_t *)*bytes;
    size_t n=*size/4, fn=0, sample=0, store[4]={0};
    if (*size%4 || n<5 || n>(1u<<22) || w[0]!=0x07230203 || !w[3] || w[3]>(1u<<20)) return 0;
    uint32_t glsl=0, f=0, v=0, tex=0, load=0, output=0, location=0;
    uint32_t entry=0, block=0, count=0;
    size_t *def=calloc(w[3],sizeof(*def));
    if (!def) return 0;
    for (size_t i=5,k;i<n;i+=k) {
        const uint32_t *p=w+i;
        k=p[0]>>16;
        if (!k || k>n-i) goto fail;
        unsigned op=p[0]&65535;
        if (op==11 && k==6 && !memcmp(p+2,"GLSL.std.450",13)) glsl=p[1];
        if (op==22 && k==3 && p[2]==32) f=p[1];
        if (op==23 && k==4 && p[2]==f && p[3]==4) v=p[1];
        if (op==71 && k==4 && p[2]==33 && p[3]==3) {
            if (tex) goto fail;
            tex=p[1];
        }
        if (op==71 && k==4 && p[2]==30 && p[3]==0 && p[1]<w[3]) def[p[1]]=i;
        if (op==59 && k>=4 && p[3]==3 && p[2]<w[3] && def[p[2]]) {
            if (output) goto fail;
            output=p[2];
        }
        if (op==54) {
            if (fn) goto fail;
            fn=i;
        }
        if (op==248 && k==2) { block=p[1]; if (!entry) entry=block; }
        if (op==61 && k>=4 && p[3]==tex) {
            if (load) goto fail;
            load=p[2];
        }
        if (op==87 && k>=5 && p[3]==load) {
            if (sample || p[1]!=v || !load || !entry || block!=entry) goto fail;
            sample=i;
        }
        if (((op==43 && k==4) || (op==65 && k==5)) && p[2]<w[3]) def[p[2]]=i;
        if (op==62) {
            if (k!=3 || !output || !sample || count==4 || p[1]>=w[3] || !def[p[1]]) goto fail;
            const uint32_t *chain=w+def[p[1]];
            if (chain[0]!=((5u<<16)|65) || chain[3]!=output || chain[4]>=w[3] || !def[chain[4]]) goto fail;
            const uint32_t *idx=w+def[chain[4]];
            if (idx[0]!=((4u<<16)|43) || idx[3]!=count || (count && location!=block)) goto fail;
            location=block;
            store[count++]=i;
        }
    }
    if (!glsl || !f || !v || !tex || !fn || fn>=sample || count!=4) goto fail;
    /* Six scalar constants, three RGB expressions and five luma ops. */
    const size_t extra=6*4+3*(4*5+7)+5*5;
    uint32_t *out=malloc((n+extra)*4);
    if (!out) goto fail;
    free(def);
    uint32_t id=w[3], one=id++, factor=id++, gamma=id++, rgb[3], weight[3];
    for (unsigned c=0;c<3;c++) weight[c]=id++;
    size_t j=fn;
    memcpy(out,w,fn*4);
#define TONE(op, ...) do { const uint32_t a[]={0,__VA_ARGS__}; size_t len=sizeof a/4; \
    memcpy(out+j,a,sizeof a); out[j]=((uint32_t)len<<16)|(op); j+=len; } while (0)
    TONE(43,f,one,0x3f800000);
    TONE(43,f,factor,0x3fc00000);
    TONE(43,f,gamma,0x3ee8ba2f);
    TONE(43,f,weight[0],0x3e991687);
    TONE(43,f,weight[1],0x3f1645a2);
    TONE(43,f,weight[2],0x3de978d5);
    /* The scene uses nonnegative B10G11R11_UFLOAT. Reinhard with a
       1.5 multiplier followed by display gamma (1/2.2). */
    size_t end=sample+(w[sample]>>16);
    memcpy(out+j,w+fn,(end-fn)*4);
    j+=end-fn;
    for (unsigned c=0;c<3;c++) {
        uint32_t raw=id++, x=id++, den=id++, mapped=id++;
        rgb[c]=id++;
        TONE(81,f,raw,w[sample+2],c);
        TONE(133,f,x,raw,factor);
        TONE(129,f,den,one,x);
        TONE(136,f,mapped,x,den);
        TONE(12,f,rgb[c],glsl,26,mapped,gamma);
    }
    /* FXAA compares the centre alpha with eight adjacent samples.
       The original alpha was derived from the broken colour LUT. */
    uint32_t y[3], rg=id++, luma=id++;
    for (unsigned c=0;c<3;c++) {
        y[c]=id++;
        TONE(133,f,y[c],rgb[c],weight[c]);
    }
    TONE(129,f,rg,y[0],y[1]);
    TONE(129,f,luma,rg,y[2]);
#undef TONE
    if (j!=end+extra) { free(out); return 0; }
    memcpy(out+j,w+end,(n-end)*4);
    for (unsigned c=0;c<3;c++) out[j+store[c]-end+2]=rgb[c];
    out[j+store[3]-end+2]=luma;
    out[3]=id;
    free(*bytes);
    *bytes=(char *)out;
    *size=(j+n-end)*4;
    return 1;
fail:
    free(def);
    return 0;
}
