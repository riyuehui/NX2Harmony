/* The shipped integer variant uses a uvec4 at location 11. Some DQXIS
   draws bind SINT here. Change only the vertex input and its four scalar
   loads. Reinterpret the expanded components as uint for the original
   consumers so sub-32-bit inputs get Vulkan's sign extension. */
#define DQ_ATTR_KEY "5c0c4a89358214755acf16b1d8c80c1311654a27853555f0758f1f2b3e7add8b"
#define DQ_ATTR_UINT DQ_ATTR_KEY "-f7b34d7432b9"
#define DQ_ATTR_SINT DQ_ATTR_KEY "-signed11"
static int dq_signed_input(char **bytes, size_t *size) {
    const uint32_t *w=(const uint32_t *)*bytes;
    size_t n=*size/4;
    if (*size%4 || n<5 || n>(1u<<22) || w[0]!=0x07230203 || !w[3] || w[3]>(1u<<20)) return 0;
    uint32_t s=0,u=0,uv=0,up=0,var=0,candidate=0,chain[4]={0};
    unsigned chains=0, loads=0;
    uint32_t *out=malloc((n+32)*4);
    if (!out) return 0;
    memcpy(out,w,20);
    size_t j=5;
    uint32_t id=w[3], sv=id++, sp=id++, scalar=id++;
    for (size_t i=5,k;i<n;i+=k) {
        const uint32_t *p=w+i;
        k=p[0]>>16;
        if (!k || k>n-i) goto fail;
        unsigned op=p[0]&65535;
        if (op==71 && k==4 && p[2]==30 && p[3]==11) candidate=p[1];
        if (op==21 && k==4 && p[2]==32) { if (p[3]) s=p[1]; else u=p[1]; }
        if (op==23 && k==4 && p[2]==u && p[3]==4) uv=p[1];
        if (op==32 && k==4 && p[2]==1 && p[3]==uv) up=p[1];
        if (op==59 && k>=4 && p[3]==1 && p[2]==candidate) {
            if (var || !s || !u || !uv || !up || p[1]!=up) goto fail;
            var=p[2];
            const uint32_t types[]={4u<<16|23,sv,s,4, 4u<<16|32,sp,1,sv, 4u<<16|32,scalar,1,s};
            memcpy(out+j,types,sizeof types); j+=12;
            memcpy(out+j,p,k*4); out[j+1]=sp; j+=k;
            continue;
        }
        memcpy(out+j,p,k*4);
        if (var && op==65 && k>=4 && p[3]==var) {
            if (chains==4 || k!=5) goto fail;
            chain[chains++]=p[2]; out[j+1]=scalar;
        }
        if (op==61 && k>=4) {
            if (var && p[3]==var) goto fail;
            for (unsigned b=0;b<chains;b++) if (p[3]==chain[b]) {
                if (p[1]!=u || (loads & (1u<<b))) goto fail;
                loads|=1u<<b;
                out[j+1]=s; out[j+2]=id;
                out[j+k]=4u<<16|124; out[j+k+1]=u; out[j+k+2]=p[2]; out[j+k+3]=id++;
                j+=4;
                break;
            }
        }
        j+=k;
    }
    if (loads!=15 || j!=n+28) goto fail;
    out[3]=id;
    free(*bytes); *bytes=(char *)out; *size=j*4;
    return 1;
fail:
    free(out); return 0;
}
