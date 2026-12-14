/* Constrain only the known DQXIS light-list walks. Each loop has one
   preheader, one back edge and a conditional branch back to the header
   or out to the merge block. Preserve the original stop condition.
   Never accept an unrecognized loop structure. */
static int dq_bound_light_loops(char **bytes, size_t *size, unsigned expected) {
    const uint32_t *w = (const uint32_t *)*bytes;
    size_t n = *size / 4;
    if (n < 5 || n > (1u << 22) || *size % 4 || !expected || expected > 4) return 0;
    typedef struct {
        uint32_t head, merge, back, pre, iter, inc, cmp, guard;
        size_t header, check, branch;
        int again;
    } Loop;
    Loop loops[4] = {0};
    unsigned count=0;
    uint32_t boolean=0, u32=0, label=0;
    size_t functions=0, start=0;
    for (size_t i=5,k;i<n;i+=k) {
        const uint32_t *p=w+i;
        k=p[0]>>16;
        if (!k || k>n-i) return 0;
        unsigned op=p[0]&65535;
        if (op==20 && k==2) boolean=p[1];
        if (op==21 && k==4 && p[2]==32 && !p[3]) u32=p[1];
        if (op==54 && !functions) functions=i;
        if (op==248 && k==2) { label=p[1]; start=i; }
        if (op==246) {
            if (count==expected || k<4 || !start) return 0;
            loops[count++]=(Loop){.head=label,.merge=p[1],.back=p[2],.header=start,.check=i};
        }
    }
    if (count!=expected || !boolean || !u32 || !functions) return 0;
    uint32_t next=w[3], zero=next++, one=next++, limit=next++;
    for (unsigned q=0;q<count;q++) {
        Loop *l=&loops[q];
        l->iter=next++; l->inc=next++; l->cmp=next++; l->guard=next++;
        label=0;
        for (size_t i=functions,k;i<n;i+=k) {
            const uint32_t *p=w+i;
            k=p[0]>>16;
            unsigned op=p[0]&65535;
            if (op==248 && k==2) label=p[1];
            if (op==249 && k==2 && p[1]==l->head) {
                if (l->pre || label==l->back) return 0;
                l->pre=label;
            }
            if (op==250 && k>=4 && (p[2]==l->head || p[3]==l->head)) {
                if (l->branch || label!=l->back || (p[2]!=l->merge && p[3]!=l->merge)) return 0;
                l->branch=i;
                l->again=p[2]==l->head;
                if (l->back!=l->head) l->check=i;
            }
        }
        if (!l->branch || !l->pre) return 0;
    }
    uint32_t *out=malloc((n+12+count*22)*4);
    if (!out) return 0;
    size_t j=5;
    memcpy(out,w,20);
#define DQ_WRITE(...) do { const uint32_t a[]={__VA_ARGS__}; memcpy(out+j,a,sizeof a); j+=sizeof a/4; } while(0)
    for (size_t i=5,k;i<n;i+=k) {
        const uint32_t *p=w+i;
        k=p[0]>>16;
        if (i==functions) {
            DQ_WRITE((4u<<16)|43,u32,zero,0);
            DQ_WRITE((4u<<16)|43,u32,one,1);
            DQ_WRITE((4u<<16)|43,u32,limit,64);
        }
        for (unsigned q=0;q<count;q++) {
            Loop *l=&loops[q];
            if (i==l->check) {
                DQ_WRITE((5u<<16)|128,u32,l->inc,l->iter,one);
                DQ_WRITE((5u<<16)|(l->again?176:174),boolean,l->cmp,l->inc,limit);
                DQ_WRITE((5u<<16)|(l->again?167:166),boolean,l->guard,w[l->branch+1],l->cmp);
            }
        }
        memcpy(out+j,p,k*4);
        for (unsigned q=0;q<count;q++) if (i==loops[q].branch) out[j+1]=loops[q].guard;
        j+=k;
        for (unsigned q=0;q<count;q++) {
            Loop *l=&loops[q];
            if (i==l->header) DQ_WRITE((7u<<16)|245,u32,l->iter,zero,l->pre,l->inc,l->back);
        }
    }
#undef DQ_WRITE
    out[3]=next;
    free(*bytes); *bytes=(char *)out; *size=j*4;
    return 1;
}
