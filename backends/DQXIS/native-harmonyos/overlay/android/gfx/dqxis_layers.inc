/* DQXIS only: use otherwise idle probe slots to compare the SAME part of
   the rendered viewport across material, normal, initial HDR and direct
   light. Never sample the unused margin of a dynamic-resolution target.
   The walker reads a slot four presents later only if its fence is done. */
enum { DQL_W=64, DQL_H=36, DQL_N=4, DQL_TILES=DQL_W/8, DQL_ROWS=DQL_H*DQL_TILES*DQL_N };
_Static_assert(DQL_ROWS <= PROBE_SLOTS*8, "layer samples must fit in a probe slot");
typedef struct { uint64_t frame, fence, target; unsigned mask,w,h; } dq_layer_ticket;
static dq_layer_ticket dq_ticket[PROBE_FRAMES];
static int dq_frames = -1;
static float half_f(uint16_t h);

static void dq_layer_sample(VkCommandBuffer cb, dq_layer_ticket *t, unsigned plane, unsigned att) {
    if (att >= R.ncolor || !R.ctex[att] || R.clevel[att] || R.clayer[att]) return;
    vk_tex *x=R.ctex[att];
    if (vk_tex_is3d(x) || vk_tex_width(x,0)<t->w || vk_tex_height(x,0)<t->h ||
        vk_tex_samples(x)>1 || !(vk_tex_aspect(x)&VK_IMAGE_ASPECT_COLOR_BIT)) return;
    VkFormat f=vk_tex_format(x);
    if (f!=VK_FORMAT_B8G8R8A8_SRGB && f!=VK_FORMAT_B8G8R8A8_UNORM &&
        f!=VK_FORMAT_R8G8B8A8_UNORM && f!=VK_FORMAT_R16G16B16A16_SFLOAT &&
        f!=VK_FORMAT_A2B10G10R10_UNORM_PACK32 && f!=VK_FORMAT_B10G11R11_UFLOAT_PACK32) return;
    VkFormatProperties fp;
    V.get_format_props(V.pd,f,&fp);
    if (!(fp.optimalTilingFeatures&VK_FORMAT_FEATURE_BLIT_SRC_BIT)) return;
    VkImageBlit r[DQL_TILES];
    uint32_t fr=t->frame%PROBE_FRAMES;
    for (int i=0;i<DQL_TILES;i++) {
        int y=(plane*DQL_TILES+i)*DQL_H;
        r[i]=(VkImageBlit){.srcSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},
            .srcOffsets={{(int)(i*t->w/DQL_TILES),0,0},{(int)((i+1)*t->w/DQL_TILES),(int)t->h,1}},
            .dstSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,fr,1},.dstOffsets={{0,y,0},{8,y+DQL_H,1}}};
    }
    vkCmdBlitImage(cb,vk_tex_image(x),VK_IMAGE_LAYOUT_GENERAL,g_probe_img,VK_IMAGE_LAYOUT_GENERAL,
                   DQL_TILES,r,VK_FILTER_NEAREST);
    t->mask|=1u<<plane;
}
static void dq_layer_pass(VkCommandBuffer cb) {
    if (dq_frames<=0 || !R.ctex[0] || R.c0_fmt!=0x3f || R.w<1000 || R.samples>1 ||
        probe_periodic_on() || !probe_init()) return;
    unsigned fr=g_probe_frame%PROBE_FRAMES;
    dq_layer_ticket *t=&dq_ticket[fr];
    if (R.ncolor>=4 && R.ctex[3] && g_stat_draws-R.draws0>=50 && S.has_vp &&
        S.vp[0][0]==0 && S.vp[0][1]==0 && t->frame!=g_probe_frame) {
        float w=fabsf(S.vp[0][2]), h=fabsf(S.vp[0][3]);
        if (!(w>=DQL_W && w<=R.w && h>=DQL_H && h<=R.h)) return;
        atomic_store(&g_probe[fr].frame,0);
        *t=(dq_layer_ticket){.frame=g_probe_frame,.target=R.c0_serial,.w=(unsigned)w,.h=(unsigned)h};
        dq_layer_sample(cb,t,0,3);
        dq_layer_sample(cb,t,1,1);
        dq_layer_sample(cb,t,2,0);
        vk_barrier_all(cb);
    } else if (t->frame==g_probe_frame && t->target==R.c0_serial && !(t->mask&8) &&
               !strncmp(g_pkey,"ede44d334b976bb1",16)) {
        dq_layer_sample(cb,t,3,0);
        vk_barrier_all(cb);
        if (t->mask!=15) return;
        VkBufferImageCopy c={.bufferOffset=(VkDeviceSize)fr*PROBE_SLOTS*64*8,
            .imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,fr,1},.imageExtent={8,DQL_ROWS,1}};
        vkCmdCopyImageToBuffer(cb,g_probe_img,VK_IMAGE_LAYOUT_GENERAL,g_probe_buf,1,&c);
        vk_barrier_all(cb);
        t->fence=mtl_last_fence()+1;
    }
}
typedef struct { float rgb[DQL_N][9][16][3]; } dq_grid;
static void dq_layer_report(const dq_layer_ticket *t,const uint16_t *data) {
    static dq_grid grid[3];
    static uint64_t prev;
    static unsigned streak,reports;
    if (prev+1!=t->frame) streak=0;
    prev=t->frame;
    dq_grid *a=&grid[(prev+1)%3], *b=&grid[(prev+2)%3], *c=&grid[prev%3];
    memset(c,0,sizeof *c);
    for (unsigned p=0;p<DQL_N;p++) for (unsigned y=0;y<DQL_H;y++) for (unsigned x=0;x<DQL_W;x++) {
        unsigned i=((p*DQL_TILES+x/8)*DQL_H+y)*8+x%8;
        for (int k=0;k<3;k++) {
            float v=half_f(data[4*i+k]);
            if (!isfinite(v) || v<0) v=0;
            if (p>=2) v=1.5f*v/(1.f+1.5f*v);
            if (p!=1) v=sqrtf(v);
            c->rgb[p][y/4][x/4][k]+=v*(255.f/16);
        }
    }
    if (++streak<3 || reports>=160) return;
    /* Prefer the middle of the path, away from the map and overlay. */
    float best=15, signal[4]={0}; int cx=0,cy=0;
    for (int y=4;y<9;y++) for (int x=3;x<13;x++) {
        float jump[4]={0}, back=0;
        for (int p=0;p<4;p++) for (int k=0;k<3;k++) {
            float l=a->rgb[p][y][x][k], m=b->rgb[p][y][x][k], r=c->rgb[p][y][x][k];
            jump[p]+=fabsf(m-0.5f*(l+r))/3;
            if (p==3) back+=fabsf(l-r)/3;
        }
        if (jump[3]>best && back<10) { best=jump[3]; cx=x; cy=y; memcpy(signal,jump,sizeof jump); }
    }
    if (cx) {
        reports++;
        LOGV("[dqxis-layer] frame %llu cell %d,%d base %.1f normal %.1f initial %.1f lit %.1f",
             (unsigned long long)(prev-1),cx,cy,signal[0],signal[1],signal[2],signal[3]);
    }
}
static void dq_layer_end(uint64_t frame) {
    if (dq_frames<0) {
        dq_frames=unlink("dqxis-layers.once")==0 ? 720 : 0;
        LOGV("[dqxis-layer] budget %d",dq_frames);
    }
    dq_layer_ticket *now=&dq_ticket[frame%PROBE_FRAMES];
    if (now->frame==frame && dq_frames>0) {
        if (dq_frames==720 || dq_frames%120==1)
            LOGV("[dqxis-layer] frame %llu viewport %ux%u mask %#x remaining %d",
                 (unsigned long long)frame,now->w,now->h,now->mask,dq_frames-1);
        dq_frames--;
    }
    if (frame<=4) return;
    unsigned fr=(frame-4)%PROBE_FRAMES;
    dq_layer_ticket *t=&dq_ticket[fr];
    if (t->frame+4!=frame || t->mask!=15 || !t->fence || !mtl_wait(t->fence,0)) return;
    if (!g_probe_coherent) {
        VkMappedMemoryRange r={VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE,.memory=g_probe_bmem,
            .offset=(VkDeviceSize)fr*PROBE_SLOTS*64*8,.size=PROBE_SLOTS*64*8};
        if (vkInvalidateMappedMemoryRanges(V.dev,1,&r)) return;
    }
    dq_layer_report(t,g_probe_ptr+(size_t)fr*PROBE_SLOTS*64*4);
}
