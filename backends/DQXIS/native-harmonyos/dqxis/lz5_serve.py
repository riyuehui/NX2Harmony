"""DRAGON QUEST XI S: the game's own LZ5 decoder in tool mode, as uepak.py's decode callback.

Unreal Engine 4.18 keeps every shader inline in the cooked packages (zlib streams inflating to LSLG
records), in legacy version 4 paks whose blocks are LZ5-compressed (compression flags 3 = LZ5 2.0 /
Lizard, level byte 0x2d = LIZv1 with Huffman). nxnative has no LZ5 decoder: on the Mac the game's own
LZ5_decompress_safe runs in the host's tool mode (dm/host/hle_oodle.c, DM_OODLE_SERVE) and uepak.Pak.read
takes it as a decode function. This is that tool mode for the HarmonyOS port, on the PC under unicorn:
no boot and no device, the original NSO image with its relocations applied at IB is enough.

Two things the decoder needs that a bare image does not have:
  - malloc / free go through UE4's GMalloc, a global pointer only set up at boot; with it null the
    wrapper returns NULL and LZ5_decompress_safe answers -1. The harness serves its own bump heap.
  - the libc imports the decoder reaches (memcpy / memmove / memset) are unresolved GOT entries; the
    harness serves them at their PLT stubs. Any other import stops the call with its name.

The paks are read straight out of the merged romfs.bin through RomFSFile (a range of it as a file
object), so nothing is extracted: the index and the blocks of the one file wanted are the only reads.

usage (in nativegames-tools:1, which has unicorn and lz4):
  python3 lz5_serve.py --nso <main NSO> --d2r <oot/d2r> --romfs <romfs.bin> --index <index.json>
                       [--pak pakchunk0-Switch.pak] [--file Engine/GlobalShaderCache-GLSL_SWITCH.bin]
  --list lists the pak's files instead of decoding one.
As a library: Lz5Serve(nso, d2r) is callable as decode(block bytes, raw length) -> bytes.
"""
import argparse
import json
import struct
import sys

IB = 0x100000000
SCR = 0x200000000
SRC, DST, HEAP, STK = SCR, SCR + 0x1000000, SCR + 0x2000000, SCR + 0x6000000
HEAP_SZ, SENT = 0x4000000, SCR + 0x7F00000
MAX_BLOCK = 0x1000000


def up(n):
    return (n + 0xFFF) & ~0xFFF


class RomFSFile:
    """One file of the merged RomFS image as a read-only file object (seek / read / tell, and `with`:
    uepak.inline_shaders opens its path in a with statement, Pak does not)."""

    def __init__(self, romfs, off, size):
        self.f = open(romfs, 'rb')
        self.off, self.size, self.pos = off, size, 0

    def seek(self, o, whence=0):
        p = o if whence == 0 else (self.pos + o if whence == 1 else self.size + o)
        if p < 0:
            raise ValueError('negative seek')
        self.pos = p
        return p

    def tell(self):
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, max(0, self.size - self.pos))
        self.f.seek(self.off + self.pos)
        b = self.f.read(n)
        self.pos += len(b)
        return b

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class romfs_open:
    """uepak.open bound to a range of romfs.bin for a block, so every uepak entry point that opens a
    path (Pak, inline_shaders, footer) reads that range instead of an extracted file. Pak keeps the
    handle it opened, so its blocks are read after the block too; inline_shaders opens on each call
    and needs the binding while it runs."""

    def __init__(self, uepak, romfs, off, size):
        self.uepak, self.romfs, self.off, self.size = uepak, romfs, off, size

    def __enter__(self):
        self.had = 'open' in vars(self.uepak)
        self.saved = vars(self.uepak).get('open')
        self.uepak.open = lambda p, mode='rb': RomFSFile(self.romfs, self.off, self.size)
        return self

    def __exit__(self, *a):
        if self.had:
            self.uepak.open = self.saved
        else:
            del self.uepak.open


def rom_pak(uepak, romfs, off, size, key=None):
    """uepak.Pak over a range of romfs.bin: the index and the blocks of the one file wanted are the
    only reads, nothing is extracted."""
    with romfs_open(uepak, romfs, off, size):
        return uepak.Pak('romfs+%d' % off, key)


class Lz5Serve:
    def __init__(self, nso, d2r, verbose=True):
        from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
        from unicorn.arm64_const import (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3,
                                         UC_ARM64_REG_SP, UC_ARM64_REG_LR, UC_ARM64_REG_PC)
        self.UC_ARM64_REG_X0, self.UC_ARM64_REG_X1, self.UC_ARM64_REG_X2 = UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2
        self.UC_ARM64_REG_X3 = UC_ARM64_REG_X3
        self.REG_SP, self.REG_LR, self.REG_PC = UC_ARM64_REG_SP, UC_ARM64_REG_LR, UC_ARM64_REG_PC
        self.HOOK_CODE, self.HOOK_UNMAPPED = UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
        sys.path.insert(0, d2r)
        import nsoimg
        self.verbose = verbose
        img = bytearray(nsoimg.load(nso))
        nh = open(nso, 'rb').read(0x100)
        segs = [struct.unpack_from('<III', nh, 0x10 + i * 0x10) for i in range(3)]
        text_end = segs[0][1] + segs[0][2]
        self.text_end = text_end
        m0 = nsoimg.mod0(img)
        dyn = m0 + struct.unpack_from('<i', img, m0 + 4)[0]
        d = {}
        o = dyn
        while True:
            t, v = struct.unpack_from('<qQ', img, o)
            o += 16
            if t == 0:
                break
            d[t] = v
        nchain = struct.unpack_from('<I', img, d[4] + 4)[0]

        def cstr(p):
            e = img.index(b'\0', p)
            return img[p:e].decode('latin1')

        syms = {}
        for i in range(nchain):
            nm, info, other, shn, val, size = struct.unpack_from('<IBBHQQ', img, d[6] + 24 * i)
            if shn:
                syms[cstr(d[5] + nm)] = val
        self.lz5 = syms['LZ5_decompress_safe']
        self.malloc, self.free = syms.get('malloc'), syms.get('free')
        if not self.malloc or not self.free:
            raise RuntimeError('main exports no malloc / free: another game or version')

        got = {}
        for off, typ, name, val, add in nsoimg.relocs(bytes(img)):
            if typ == 1027:
                struct.pack_into('<Q', img, off, IB + add)
            elif val is not None:
                struct.pack_into('<Q', img, off, IB + val + add)
            elif name:
                got[off] = name
        self.stub = {}
        for a in range(max(0, text_end - 0x200000), text_end - 8, 4):
            w = struct.unpack_from('<I', img, a)[0]
            if w & 0x9F00001F != 0x90000010:      # adrp x16, #page
                continue
            imm = ((w >> 29) & 3) | (((w >> 5) & 0x7FFFF) << 2)
            if imm & (1 << 20):
                imm -= 1 << 21
            page = (a & ~0xFFF) + (imm << 12)
            w2 = struct.unpack_from('<I', img, a + 4)[0]
            if w2 & 0xFFC003FF != 0xF9400211:    # ldr x17, [x16, #imm]
                continue
            g = page + ((w2 >> 10) & 0xFFF) * 8
            if g in got:
                self.stub[a] = got[g]
        if verbose:
            print('[lz5] LZ5_decompress_safe %#x malloc %#x free %#x; %d plt stubs' %
                  (self.lz5, self.malloc, self.free, len(self.stub)), flush=True)

        self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.mu.mem_map(IB, up(len(img)))
        self.mu.mem_write(IB, bytes(img))
        self.mu.mem_map(SCR, 0x8000000)
        self.mu.mem_write(SENT, b'\x00\x00\x20\xd4')   # brk #0 as a backstop
        self.bump = HEAP
        self.calls = {}
        self._stop = None
        # One hook over the PLT window, not one per stub: unicorn tests every code hook against every
        # instruction, so 638 single-address hooks cost 638 range tests per instruction and ran the
        # decoder at 0.015 MB/s (201 h for the paks' LZ5 blocks). Three hooks give the same dispatch
        # and the same stop on an import that is not served.
        if self.stub:
            lo, hi = min(self.stub), max(self.stub) + 4
            self.mu.hook_add(UC_HOOK_CODE, self._hook, begin=IB + lo, end=IB + hi)
        for a in (self.malloc, self.free):
            self.mu.hook_add(UC_HOOK_CODE, self._hook, begin=IB + a, end=IB + a + 4)
        self.mu.hook_add(UC_HOOK_MEM_UNMAPPED, self._fault)

    def _ret(self):
        self.mu.reg_write(self.REG_PC, self.mu.reg_read(self.REG_LR))

    def _hook(self, mu, addr, size, user):
        a = addr - IB
        if a == self.malloc:
            n = mu.reg_read(self.UC_ARM64_REG_X0)
            p = self.bump
            self.bump = (p + n + 15) & ~15
            if self.bump >= HEAP + HEAP_SZ:
                self._stop = 'lz5 heap exhausted'
                mu.emu_stop()
                return
            mu.reg_write(self.UC_ARM64_REG_X0, p)
            self._ret()
            return
        if a == self.free:
            self._ret()
            return
        name = self.stub.get(a)
        if name is None:
            return          # the PLT window holds more than stub entries: let those instructions run
        self.calls[name] = self.calls.get(name, 0) + 1
        x0, x1, x2 = (mu.reg_read(r) for r in (self.UC_ARM64_REG_X0, self.UC_ARM64_REG_X1, self.UC_ARM64_REG_X2))
        if name in ('memcpy', 'memmove'):
            if x2:
                mu.mem_write(x0, bytes(mu.mem_read(x1, x2)))
            mu.reg_write(self.UC_ARM64_REG_X0, x0)
            self._ret()
            return
        if name == 'memset':
            if x2:
                mu.mem_write(x0, bytes([x1 & 0xFF]) * x2)
            mu.reg_write(self.UC_ARM64_REG_X0, x0)
            self._ret()
            return
        self._stop = 'import %s at %#x is not served' % (name, a)
        mu.emu_stop()

    def _fault(self, mu, access, addr, size, value, user):
        self._stop = 'unmapped access %#x (pc %#x)' % (addr, mu.reg_read(self.REG_PC))
        return False

    def __call__(self, comp, n):
        """decode(block bytes, raw length) -> bytes, as uepak.Pak.read wants it."""
        if len(comp) > MAX_BLOCK or n > MAX_BLOCK:
            raise ValueError('block of %d -> %d bytes is past the probe arena' % (len(comp), n))
        self.bump = HEAP
        self._stop = None
        mu = self.mu
        mu.mem_write(SRC, comp)
        for r, v in ((self.UC_ARM64_REG_X0, SRC), (self.UC_ARM64_REG_X1, DST),
                     (self.UC_ARM64_REG_X2, len(comp)), (self.UC_ARM64_REG_X3, n),
                     (self.REG_SP, STK + 0x100000), (self.REG_LR, SENT)):
            mu.reg_write(r, v)
        mu.emu_start(IB + self.lz5, SENT, count=2000000000)
        if self._stop:
            raise RuntimeError(self._stop)
        r = mu.reg_read(self.UC_ARM64_REG_X0)
        if r >= (1 << 31):
            r -= 1 << 32
        if r != n:
            raise RuntimeError('LZ5_decompress_safe returned %d, expected %d' % (r, n))
        return bytes(mu.mem_read(DST, n))

    def read_file(self, pak, name):
        """A whole file of the pak, block by block through the game's decoder (uepak.Pak.read)."""
        return pak.read(name, decode=self)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--nso', required=True)
    ap.add_argument('--d2r', required=True)
    ap.add_argument('--romfs', required=True)
    ap.add_argument('--index', required=True, help="the merged RomFS index.json")
    ap.add_argument('--tools', required=True, help="nxnative dm/gfx/tools (uepak.py)")
    ap.add_argument('--pak', default='pakchunk0-Switch.pak')
    ap.add_argument('--file', default='Engine/GlobalShaderCache-GLSL_SWITCH.bin')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    sys.path.insert(0, a.tools)
    import uepak
    idx = json.loads(open(a.index, encoding='utf-8').read())
    ent = next((f for f in idx['files'] if f['path'].endswith('/' + a.pak)), None)
    if ent is None:
        sys.exit('no %s in the RomFS index' % a.pak)
    pak = rom_pak(uepak, a.romfs, ent['offset'], ent['size'])
    print('[pak] %s version %d methods %s mount %r files %d' %
          (a.pak, pak.version, pak.methods, pak.mount, pak.count), flush=True)
    if a.list:
        for n, e in sorted(pak.files.items()):
            print('  %-70s %-6s raw %10d size %10d blocks %d' %
                  (n, e['method'], e['raw'], e['size'], len(e['blocks'])), flush=True)
        return
    if a.file not in pak.files:
        cands = [n for n in pak.files if a.file.split('/')[-1] in n]
        sys.exit('no %s in the pak; near: %s' % (a.file, cands[:8]))
    s = Lz5Serve(a.nso, a.d2r)
    data = s.read_file(pak, a.file)
    e = pak.files[a.file]
    print('[file] %s decoded %d expected %d %s' %
          (a.file, len(data), e['raw'], 'OK' if len(data) == e['raw'] else 'MISMATCH'), flush=True)
    print('[imports] %s' % s.calls, flush=True)
    if a.out:
        open(a.out, 'wb').write(data)
        print('[out] %s' % a.out, flush=True)
    return 0 if len(data) == e['raw'] else 1


if __name__ == '__main__':
    sys.exit(main())