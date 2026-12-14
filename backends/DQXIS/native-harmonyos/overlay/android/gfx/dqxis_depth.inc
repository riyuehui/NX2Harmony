/* The initial DQXIS seed was generated with depth_minus_w=true. The game
 * selects NEAR_IS_ZERO before rendering. Only suppress the translator's
 * final Position.z = fma(Position.z, .5, Position.w * .5) write. Keep
 * earlier guest math, references, debug info and helper functions intact. */
static int dq_depth_zero(uint32_t *w, size_t n) {
    if (n < 5 || w[0] != 0x07230203u) return 0;
    uint32_t entry=0, glsl=0, block=0, ptr=0, out=0, f32=0, i32=0;
    uint32_t fn=0;
    size_t tail=0, returns=0, start=0;
    for (size_t i=5; i<n;) {
        const uint32_t *p=w+i;
        size_t k=p[0]>>16;
        if (!k || k>n-i) return 0;
        switch (p[0]&65535u) {
        case 11: if (k==6 && !memcmp(p+2,"GLSL.std.450",13)) glsl=p[1]; break;
        case 15: if (k<5 || p[1]!=0 || entry) return 0;
                 entry=p[2]; break;
        case 72: if (k==5 && !p[2] && p[3]==11 && !p[4]) block=p[1]; break;
        case 32: if (k==4 && p[2]==3 && p[3]==block) ptr=p[1]; break;
        case 59: if (k==4 && p[1]==ptr && p[3]==3) out=p[2]; break;
        case 21: if (k==4 && p[2]==32 && p[3]==1) i32=p[1]; break;
        case 22: if (k==3 && p[2]==32) f32=p[1]; break;
        case 54: if (k!=5) return 0;
                 fn=p[2]; if (fn==entry) start=i; break;
        case 56: fn=0; break;
        case 253: if (fn && fn==entry) {
                      if (++returns!=1 || i-start<47 || k!=1 || i+1>=n || w[i+1]!=0x10038u) return 0;
                      tail=i-42;
                  } break;
        }
        i+=k;
    }
    if (!entry || !tail || !out || !ptr || !block || !glsl || !i32 || !f32) return 0;
    uint32_t *z=w+tail, *lz=z+6, *v=lz+4, *lv=v+6, *mul=lv+4;
    uint32_t *fma=mul+5, *dst=fma+8, *st=dst+6;
    if (z[0]!=0x60041 || v[0]!=z[0] || dst[0]!=z[0] ||
        z[1]!=v[1] || z[1]!=dst[1] || z[3]!=out || v[3]!=out ||
        z[4]!=v[4] || memcmp(z+3,dst+3,3*sizeof(uint32_t)) ||
        lz[0]!=0x4003d || lv[0]!=lz[0] || lz[1]!=f32 || lv[1]!=f32 ||
        lz[3]!=z[2] || lv[3]!=v[2] ||
        mul[0]!=0x50085 || mul[1]!=f32 || mul[3]!=lv[2] ||
        fma[0]!=0x8000c || fma[1]!=f32 || fma[3]!=glsl || fma[4]!=50 ||
        fma[5]!=lz[2] || fma[6]!=mul[4] || fma[7]!=mul[2] ||
        st[0]!=0x3003e || st[1]!=dst[2] || st[2]!=fma[2]) return 0;
    unsigned constants=0;
    size_t i=5;
    for (; i<tail; i+=w[i]>>16) {
        if (w[i]!=0x4002b) continue;
        if (w[i+1]==i32) {
            if (w[i+2]==z[4] && w[i+3]==0) constants|=1;
            if (w[i+2]==z[5] && w[i+3]==2) constants|=2;
            if (w[i+2]==v[5] && w[i+3]==3) constants|=4;
        }
        if (w[i+1]==f32 && w[i+2]==mul[4] && w[i+3]==0x3f000000u) constants|=8;
    }
    if (i!=tail || constants!=15) return 0;
    st[0]=st[1]=st[2]=0x10000u; /* three OpNops in place of OpStore */
    return 1;
}
