/* UE uploads linear BC blocks through CopyBufferToTexture. On GPUs without BC
   support the destination uses the same fallback formats as upload_inner.
   As in SW5, convert each source slice before issuing the transfer. */
int dqxis_bc_stage(vk_tex *x, uint64_t addr, size_t row, size_t img,
                   uint32_t w, uint32_t h, uint32_t nz, VkBuffer *b, VkDeviceSize *off) {
    int fmt = x->t.d.format, bpp, bw, bh;
    uint32_t pf;
    int block = nvn_fmt_bpb(fmt, &bw, &bh);
    if (!w || !h || !nz || w > 65536 || h > 65536 || !addr ||
        !nvn_bc_unpacked(fmt, &pf, &bpp) || block <= 0 || bw != 4 || bh != 4 ||
        row < (size_t)((w + 3) / 4) * block || row % block || row > img / ((h + 3) / 4) ||
        img > (UINT64_MAX - addr) / nz) return -1;
    int etc = vk_fmt_bc_etc(fmt), e5 = x->im->fmt == VK_FORMAT_E5B9G9R9_UFLOAT_PACK32;
    if (e5) bpp = 4;
    size_t slice = etc >= 0 ? (size_t)((w + 3) / 4) * ((h + 3) / 4) * (etc ? 16 : 8)
                            : (size_t)w * h * bpp;
    if (!slice || slice > SIZE_MAX / nz) return -1;
    /* Copy the resolved CPU source once, including any pending buffer updates.
       Do not read guest memory from the parallel ETC encoder workers. */
    uint8_t *src = malloc(img);
    if (!src) return -1;
    uint8_t *dst = vk_transient(slice * nz, 16, b, off);
    if (!dst) { free(src); return -1; }
    for (uint32_t z = 0; z < nz; ++z) {
        vk_ub_read(addr + z * img, src, img);
        uint8_t *out = dst + z * slice;
        int bad = etc >= 0 ? bc_to_etc(fmt, etc, src, row, w, h, out)
                : e5 ? bc6_to_e5(fmt, src, row, w, h, out)
                     : nvn_bc_decode(fmt, src, row, w, h, out, (size_t)w * bpp);
        if (bad) { free(src); return -1; }
    }
    free(src);
    static _Atomic unsigned count[16];
    unsigned n = atomic_fetch_add(&count[fmt - 0x41], 1) + 1;
    if (n == 1 || !(n % 512))
        LOGV("[dqxis-bc] fmt=%#x copies=%u %ux%ux%u path=%s bytes=%zu", fmt, n, w, h, nz,
             etc >= 0 ? "ETC2" : e5 ? "RGB9E5" : "decoded", slice * nz);
    return 0;
}
