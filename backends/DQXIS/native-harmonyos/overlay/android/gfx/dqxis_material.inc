/* DQXIS, walker only. Keep the original samplers intact for non-scene
   draws and for reversing the filtering experiment without a reload. */
extern VkSampler dqxis_trilinear(int sid, VkSampler original);
static int dq_filter;
static unsigned dq_filtered, dq_surface_draws, dq_uv_reads, dq_uv_changes, dq_uv_invalid;
static VkSampler dq_filter_surface(int stage, vk_tex *x, int sid, VkSampler original) {
    if (!dq_filter || !original || !x || stage!=1 || !R.open || R.ncolor<4 ||
        !R.ctex[3] || R.c0_fmt!=0x3f || R.w<1000 || vk_tex_levels(x)<2 || vk_tex_is3d(x)) return original;
    int fmt=vk_tex_nvn_format(x);
    if (fmt<0x41 || fmt>0x4e) return original;
    VkSampler s=dqxis_trilinear(sid,original);
    if (s!=original) dq_filtered++;
    return s;
}

/* Both candidate layered materials use Location 3.xy for all 13 2D
   textures and FP constant slot 3 for the UV multipliers. Compare only
   these coefficients for the same tuple of texture handles on consecutive
   frames. Do not confuse a new material with a change in its uniforms. */
typedef struct {
    uint64_t tex[13],frame;
    float scales[12];
    unsigned type;
} dq_uv_state;
static dq_uv_state dq_uv[64];
static void dq_surface_note(const vk_shader *vs,const vk_shader *fs,uint64_t frame) {
    if (!dq_filter || !fs || !vs) return;
    unsigned type=!strncmp(fs->key,"4229f650606a8670",16)?1:
                  !strncmp(fs->key,"bd2fe025ad76108a",16)?2:0;
    if (!type) return;
    dq_surface_draws++;
    const p_bind_buf *u=&S.ubo[1][3];
    VkBuffer vb; uint64_t off,available;
    size_t bytes=type==1 ? 176 : 256;
    if (!u->addr || u->size<bytes || !vk_resolve_span(u->addr,&vb,&off,&available) || available<bytes) {
        dq_uv_invalid++;
        return;
    }
    static const uint8_t indices[2][12]={{12,15,18,21,24,25,28,30,37,39,41,43},{44,46,49,58,60}};
    unsigned n=type==1?12:5;
    float material[64], values[12]={0};
    vk_ub_read(u->addr,material,bytes);
    for (unsigned i=0;i<n;i++) {
        values[i]=material[indices[type-1][i]];
        if (!isfinite(values[i])) { dq_uv_invalid++; return; }
    }
    dq_uv_reads++;
    uint64_t key[13],h=type;
    for (int i=0;i<13;i++) {
        key[i]=S.tex[1][i];
        h=(h^key[i])*UINT64_C(1099511628211);
    }
    dq_uv_state *p=&dq_uv[(h^(h>>32))%64];
    int known=p->type==type && !memcmp(key,p->tex,sizeof key);
    if (known && p->frame==frame) return;
    int changed=known && p->frame+1==frame && memcmp(values,p->scales,sizeof values);
    if (changed) dq_uv_changes++;
    static unsigned reports;
    if ((!known || changed) && reports<24) {
        reports++;
        char attrs[256]={0}; size_t pos=0;
        for (int i=0;i<16 && pos<sizeof attrs;i++) if ((vs->vin_mask>>i)&1) {
            unsigned st=S.attr[i].stream & 15;
            int written=snprintf(attrs+pos,sizeof attrs-pos," %d=%x:%u/%u",i,
                (unsigned)S.attr[i].fmt,(unsigned)S.attr[i].offset,(unsigned)S.stream[st].stride);
            if (written<0) break;
            pos+=(size_t)written;
        }
        LOGV("[dqxis-uv] frame %llu vs %.16s fs %.16s changed %d scales %.5g %.5g %.5g %.5g %.5g attrs%s",
             (unsigned long long)frame,vs->key,fs->key,changed,values[0],values[1],values[2],values[3],values[4],attrs);
    }
    memcpy(p->tex,key,sizeof key);
    memcpy(p->scales,values,sizeof values);
    p->frame=frame; p->type=type;
}
static void dq_filter_end(uint64_t n) {
    if (n!=1 && n%30) return;
    int old=dq_filter;
    if (!unlink("dqxis-filter.on")) dq_filter=1;
    if (!unlink("dqxis-filter.off")) dq_filter=0;
    if (old!=dq_filter || n==1 || (old && n%300==0)) {
        LOGV("[dqxis-filter] frame %llu next %d bindings %u layered %u reads %u changed %u invalid %u",
             (unsigned long long)n,dq_filter,dq_filtered,dq_surface_draws,dq_uv_reads,dq_uv_changes,dq_uv_invalid);
        dq_filtered=dq_surface_draws=dq_uv_reads=dq_uv_changes=dq_uv_invalid=0;
    }
}
