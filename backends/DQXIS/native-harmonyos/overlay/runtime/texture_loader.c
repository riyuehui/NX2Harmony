/* DQXIS texture auto-loader: pak parser + index builder + texture data fill.
   The game never triggers its own texture loading in the title screen (no fs::ReadFile,
   no BufferMap, no TextureInitialize after frame ~115). This module parses pak footers
   and indexes at startup, then when a texture's CPU data is all zero, finds a matching
   file in the pak, reads the compressed data from RomFS, decompresses with the game's
   own LZ5_decompress_safe, and writes the result into the texture's memory pool. */

#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <pthread.h>
#include <stdatomic.h>

/* RomFS access (romfs.c) */
extern unsigned runtime_romfs_open(uint64_t *out, const char *path, int mode);
extern unsigned runtime_romfs_read(uint64_t *out, uint64_t h, int64_t offset, void *buffer, uint64_t size);
extern unsigned runtime_romfs_size(int64_t *out, uint64_t h);
extern void runtime_romfs_close(uint64_t h);

/* Guest LZ5 decompression (dqxis_hle.c:273, main+0x16f5c70) */
extern uint8_t *runtime_module_base(const char *name);
typedef int (*lz5_fn)(const void *src, void *dst, uint32_t compressed_size, uint32_t raw_size);
static lz5_fn g_lz5_fn;
static int g_lz5_ready;

int runtime_lz5_decompress(const void *src, void *dst, uint32_t compressed_size, uint32_t raw_size) {
    if (!g_lz5_ready) {
        uint8_t *base = runtime_module_base("main");
        if (!base) return -1;
        g_lz5_fn = (lz5_fn)(base + 0x16f5c70);
        g_lz5_ready = 1;
    }
    return g_lz5_fn(src, dst, compressed_size, raw_size);
}

/* Pak file format (legacy version 4, UE 4.18):
   Footer (last 0x2d bytes): encrypted_index_flag(u8), magic(u32=0x5A6F12E1), version(u32=4),
     index_offset(u64), index_size(u64), SHA-1(20 bytes).
   Index: mount_point(FString=i32_len+NUL), entry_count(i32), per entry:
     name(FString), FPakEntry{offset(i64), stored_size(i64), raw_size(i64), compression_flags(i32),
     SHA-1(20), block_count(i32), per block{start(i64), end(i64)}, encrypted_flag(u8), block_size(u32)}.
   Compression flags: 1=zlib, 2=gzip, 3=LZ5 2.0 (Lizard), 4=custom.
   LZ5 blocks: each block starts with its level byte (0x2d=45=LIZv1 with Huffman). */

#define PAK_FOOTER_SIZE 0x2d
#define MAX_PAKS 8
#define MAX_FILES 4096   /* first batch: enough for title screen textures */
#define MAX_PATH 512

typedef struct {
    char path[MAX_PATH];      /* RomFS path of this pak file */
    uint64_t pak_size;        /* total pak size in RomFS */
    uint64_t index_offset;    /* offset of index within pak */
    uint64_t index_size;      /* size of index */
    int64_t file_handle;      /* RomFS handle for this pak (-1: not open) */
} PakInfo;

typedef struct {
    char name[MAX_PATH];      /* file name within pak (relative to mount point) */
    uint64_t offset;          /* offset of file data within pak */
    uint64_t stored_size;     /* compressed size */
    uint64_t raw_size;        /* decompressed size */
    int32_t compression_flags;
    int32_t block_count;
} PakEntry;

static PakInfo g_paks[MAX_PAKS];
static int g_npak;
static PakEntry g_files[MAX_FILES];
static int g_nfiles;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static int g_ready;

/* Read n bytes from a pak file (opened via RomFS) at the given offset. */
static int pak_read(PakInfo *p, uint64_t off, void *buf, uint64_t size) {
    uint64_t got;
    if (!p->file_handle) return -1;
    if (runtime_romfs_read(&got, (uint64_t)p->file_handle, (int64_t)off, buf, size) || got != size) return -1;
    return 0;
}

/* Parse a legacy v4 pak footer (last 0x2d bytes) to find index offset/size. */
static int parse_pak_footer(PakInfo *p) {
    uint8_t footer[PAK_FOOTER_SIZE];
    if (pak_read(p, p->pak_size - PAK_FOOTER_SIZE, footer, PAK_FOOTER_SIZE)) return -1;
    /* Footer: encrypted_flag(u8), magic(u32), version(u32), index_offset(u64), index_size(u64), SHA-1(20) */
    uint32_t magic, version;
    memcpy(&magic, footer + 1, 4);
    memcpy(&version, footer + 5, 4);
    if (magic != 0x5A6F12E1 || version != 4) return -1;
    memcpy(&p->index_offset, footer + 9, 8);
    memcpy(&p->index_size, footer + 17, 8);
    fprintf(stderr, "[dqxis-tl] pak %s: enc=%u idx_off=%llu idx_size=%llu\n", p->path, footer[0],
            (unsigned long long)p->index_offset, (unsigned long long)p->index_size);
    return 0;
}

/* Parse a legacy v4 pak index to build the file table. */
static int parse_pak_index(PakInfo *p) {
    fprintf(stderr, "[dqxis-tl] parsing index of %s: off=%llu size=%llu\n", p->path,
            (unsigned long long)p->index_offset, (unsigned long long)p->index_size);
    /* Read only the first 64 KB of the index: enough for hundreds of file entries. */
    uint64_t read_size = p->index_size < 65536 ? p->index_size : 65536;
    uint8_t *idx = malloc((size_t)read_size);
    if (!idx) { fprintf(stderr, "[dqxis-tl] malloc failed\n"); return -1; }
    if (pak_read(p, p->index_offset, idx, read_size)) { fprintf(stderr, "[dqxis-tl] pak_read failed for index\n"); free(idx); return -1; }
    /* Index: mount_point(FString), entry_count(i32), per entry: name(FString) + FPakEntry */
    int32_t pos = 0;
    /* Skip mount point FString: i32 length (with NUL), then length bytes; negative = UTF-16 */
    int32_t mount_len;
    memcpy(&mount_len, idx + pos, 4); pos += 4;
    if (mount_len < 0) mount_len = -mount_len;
    fprintf(stderr, "[dqxis-tl] mount_len=%d entry_count_pos=%d\n", mount_len, pos + mount_len);
    pos += mount_len;  /* skip mount point name (includes NUL) */
    /* Entry count */
    int32_t entry_count;
    memcpy(&entry_count, idx + pos, 4); pos += 4;
    fprintf(stderr, "[dqxis-tl] entry_count=%d\n", entry_count);
    if (entry_count < 0) { free(idx); return -1; }
    int parsed = 0;
    for (int i = 0; i < entry_count && pos < (int32_t)read_size - 4; i++) {
        /* File name FString */
        int32_t name_len;
        memcpy(&name_len, idx + pos, 4); pos += 4;
        if (name_len < 0) name_len = -name_len;
        if (parsed == 0) fprintf(stderr, "[dqxis-tl] first entry name_len=%d pos=%d read_size=%d\n", name_len, pos, (int32_t)read_size);
        if (name_len <= 0 || name_len >= MAX_PATH || pos + name_len > (int32_t)read_size) break;
        PakEntry *e = &g_files[g_nfiles];
        memcpy(e->name, idx + pos, name_len);
        e->name[name_len] = 0;
        pos += name_len;
        if (g_nfiles == 0) fprintf(stderr, "[dqxis-tl] first file: '%s' name_len=%d pos=%d\n", e->name, name_len, pos);
        /* FPakEntry: offset(i64), stored_size(i64), raw_size(i64), compression_flags(i32),
           SHA-1(20), [block_count(i32) + per block{start(i64), end(i64)}] only if compressed,
           encrypted_flag(u8), block_size(u32) */
        if (pos + 8 + 8 + 8 + 4 + 20 > (int32_t)read_size) break;
        memcpy(&e->offset, idx + pos, 8); pos += 8;
        memcpy(&e->stored_size, idx + pos, 8); pos += 8;
        memcpy(&e->raw_size, idx + pos, 8); pos += 8;
        memcpy(&e->compression_flags, idx + pos, 4); pos += 4;
        pos += 20;  /* SHA-1 */
        e->block_count = 0;
        if (e->compression_flags != 0) {   /* compressed: read block count and block entries */
            if (pos + 4 > (int32_t)read_size) break;
            memcpy(&e->block_count, idx + pos, 4); pos += 4;
            pos += e->block_count * 16;  /* per block: start(i64) + end(i64) */
        }
        /* Skip encrypted_flag(u8) + block_size(u32) */
        pos += 1 + 4;
        g_nfiles++;
        parsed++;
        if (g_nfiles >= MAX_FILES) break;
    }
    free(idx);
    return parsed > 0 ? 0 : -1;
}

/* Initialize: open pak files, parse footers and indexes. Called once at startup. */
void texture_loader_init(void) {
    if (g_ready) return;
    pthread_mutex_lock(&g_mu);
    if (g_ready) { pthread_mutex_unlock(&g_mu); return; }
    /* a32: start the input file thread (inject Start button to trigger texture loading) */
    if (!getenv("TOTK_INPUT_FILE")) setenv("TOTK_INPUT_FILE", "/data/storage/el2/base/haps/entry/files/input.txt", 0);
    if (!getenv("TOTK_INPUT_FILE_NEW")) setenv("TOTK_INPUT_FILE_NEW", "1", 0);
    extern void runtime_input_diag_start(void); runtime_input_diag_start();
    /* Pak files in RomFS (from RomFS open trace) */
    const char *pak_paths[] = {
        "rom:/JackGame/Content/Paks/pakchunk0-Switch.pak",
        "rom:/JackGame/Content/Paks/pakchunk0-Switch_0_P.pak",
        "rom:/JackGame/Content/Paks/pakchunk1-Switch.pak",
        "rom:/JackGame/Content/Paks/pakchunk1-Switch_0_P.pak",
    };
    for (int i = 0; i < 4 && g_npak < MAX_PAKS; i++) {
        PakInfo *p = &g_paks[g_npak];
        strncpy(p->path, pak_paths[i], MAX_PATH - 1);
        uint64_t h;
        if (runtime_romfs_open(&h, p->path, 1)) continue;
        int64_t sz;
        runtime_romfs_size(&sz, h);
        if (sz <= PAK_FOOTER_SIZE) { runtime_romfs_close(h); continue; }
        p->pak_size = (uint64_t)sz;
        p->file_handle = (int64_t)h;
        if (parse_pak_footer(p)) { runtime_romfs_close(h); p->file_handle = -1; continue; }
        if (parse_pak_index(p)) { runtime_romfs_close(h); p->file_handle = -1; continue; }
        g_npak++;
    }
    g_ready = 1;
    fprintf(stderr, "[dqxis-tl] pak index: %d paks, %d files\n", g_npak, g_nfiles);
    pthread_mutex_unlock(&g_mu);
}

/* Find a file in the pak index matching the given raw size (texture data size). */
static PakEntry *find_file_by_size(uint64_t raw_size) {
    for (int i = 0; i < g_nfiles; i++) {
        if (g_files[i].raw_size == raw_size) return &g_files[i];
    }
    return NULL;
}

/* Read and decompress a file from the pak index into the given buffer.
   Returns 0 on success, -1 on failure. */
int texture_loader_read(uint64_t raw_size, void *dst) {
    if (!g_ready) texture_loader_init();
    pthread_mutex_lock(&g_mu);
    PakEntry *e = find_file_by_size(raw_size);
    if (!e) { pthread_mutex_unlock(&g_mu); return -1; }
    /* Find which pak contains this file */
    PakInfo *p = NULL;
    for (int i = 0; i < g_npak; i++) {
        if (g_paks[i].file_handle >= 0) { p = &g_paks[i]; break; }
    }
    if (!p) { pthread_mutex_unlock(&g_mu); return -1; }
    /* Read compressed data from pak (file data starts at offset + 53, the FPakEntry header is repeated in front) */
    uint64_t data_off = e->offset + 53;
    uint8_t *compressed = malloc((size_t)e->stored_size);
    if (!compressed) { pthread_mutex_unlock(&g_mu); return -1; }
    if (pak_read(p, data_off, compressed, e->stored_size)) {
        free(compressed); pthread_mutex_unlock(&g_mu); return -1;
    }
    pthread_mutex_unlock(&g_mu);
    /* Decompress with the game's LZ5_decompress_safe */
    int ret = runtime_lz5_decompress(compressed, dst, (uint32_t)e->stored_size, (uint32_t)e->raw_size);
    free(compressed);
    return ret == 0 ? 0 : -1;
}
