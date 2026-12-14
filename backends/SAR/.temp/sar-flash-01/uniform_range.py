#!/usr/bin/env python3
"""Which bytes of each uniform buffer does a SPIR-V module actually read?

The opcode and decoration numbers come from the in-repo authoritative header
  backends/totk-android/games/totk/android/third_party/lsfg/third_party/dxbc/
  include/spirv/thirdparty/spirv.hpp
exported to spv-opcodes.txt. The earlier spv_read.py tables were off by one in
several ranges (OpConstant is 43, not 41; DecorationDescriptorSet is 34, not 33),
which made constant values and decoration names unreliable. This module resolves
constants and decorations properly and walks AccessChain -> Load to byte ranges.

Binding numbers match the seed's .vk "b <bnd> ..." lines, and for kind=RB_CBUF(2)
the probe prints reg as "vs uniform <reg>". Verified for ca1e8e4dc8ee46e8:
  b 1 1 6 2 0 ...  -> Binding 1 -> vs uniform 0 (96 bytes) -> vp_c3
  b 2 1 6 2 1 ...  -> Binding 2 -> vs uniform 1 (16 bytes) -> vp_c4

Usage:  python uniform_range.py FILE.spv [FILE2.spv ...]
Import: from uniform_range import analyse; analyse(path) -> dict
"""
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_ops():
    txt = (HERE / 'spv-opcodes.txt').read_text(encoding='utf8').strip()
    ops = {}
    for item in txt.split(','):
        if not item:
            continue
        num, name = item.split('=', 1)
        ops[int(num)] = name
    return ops


OPS = load_ops()
# Decoration enum, verbatim from spirv.hpp
DECOR = {0: 'RelaxedPrecision', 1: 'SpecId', 2: 'Block', 3: 'BufferBlock', 4: 'RowMajor',
         5: 'ColMajor', 6: 'ArrayStride', 7: 'MatrixStride', 8: 'GLSLShared', 9: 'GLSLPacked',
         10: 'CPacked', 11: 'BuiltIn', 13: 'NoPerspective', 14: 'Flat', 15: 'Patch',
         16: 'Centroid', 17: 'Sample', 18: 'Invariant', 19: 'Restrict', 20: 'Aliased',
         21: 'Volatile', 22: 'Constant', 23: 'Coherent', 24: 'NonWritable', 25: 'NonReadable',
         26: 'Uniform', 27: 'UniformId', 28: 'SaturatedConversion', 29: 'Stream',
         30: 'Location', 31: 'Component', 32: 'Index', 33: 'Binding', 34: 'DescriptorSet',
         35: 'Offset', 36: 'XfbBuffer', 37: 'XfbStride', 38: 'FuncParamAttr',
         39: 'FPRoundingMode', 40: 'FPFastMathMode', 41: 'LinkageAttributes',
         42: 'NoContraction', 43: 'InputAttachmentIndex', 44: 'Alignment',
         45: 'MaxByteOffset', 46: 'AlignmentId', 47: 'MaxByteOffsetId'}
STORAGE = {0: 'UniformConstant', 1: 'Input', 2: 'Uniform', 3: 'Output', 4: 'Workgroup',
           5: 'CrossWorkgroup', 6: 'Private', 7: 'Function', 8: 'Generic', 9: 'PushConstant',
           10: 'AtomicCounter', 11: 'Image', 12: 'StorageBuffer', 5349: 'PhysicalStorageBuffer'}


class Module:
    def __init__(self, data):
        magic, ver, gen, bound, schema = struct.unpack_from('<5I', data, 0)
        if magic != 0x07230203:
            raise ValueError('not SPIR-V')
        self.bound = bound
        self.words = struct.unpack_from('<%dI' % ((len(data) - 20) // 4), data, 20)
        self.insts = []
        i = 0
        while i < len(self.words):
            op = self.words[i] & 0xFFFF
            cnt = self.words[i] >> 16
            if cnt == 0:
                break
            self.insts.append((op, self.words[i + 1:i + cnt]))
            i += cnt
        self.name = {}
        self.mname = {}
        self.decor = {}
        self.mdecor = {}
        self.types = {}
        self.const = {}
        self.var = {}
        self.ptr_of = {}      # result id -> (base var id, [index ids]) for access chains
        self.loads = []       # (result id, pointer id)
        for op, a in self.insts:
            if op == 5 and len(a) >= 2:
                self.name[a[0]] = self._str(a[1:])
            elif op == 6 and len(a) >= 3:
                self.mname.setdefault(a[0], {})[a[1]] = self._str(a[2:])
            elif op == 71 and len(a) >= 2:
                self.decor.setdefault(a[0], {})[a[1]] = list(a[2:])
            elif op == 72 and len(a) >= 3:
                self.mdecor.setdefault(a[0], {}).setdefault(a[1], {})[a[2]] = list(a[3:])
            elif op in (19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33):
                self.types[a[0]] = (op, list(a[1:]))
            elif op == 43 and len(a) >= 3:            # OpConstant
                self.const[a[1]] = (a[0], list(a[2:]))
            elif op == 44 and len(a) >= 3:            # OpConstantComposite
                self.const[a[1]] = (a[0], list(a[2:]))
            elif op == 46 and len(a) >= 2:            # OpConstantNull
                self.const[a[1]] = (a[0], [])
            elif op in (41, 42) and len(a) >= 2:      # OpConstantTrue / False
                self.const[a[1]] = (a[0], [1 if op == 41 else 0])
            elif op == 59 and len(a) >= 3:            # OpVariable
                self.var[a[1]] = (a[0], a[2])
                self.ptr_of[a[1]] = (a[1], [])
            elif op in (65, 66, 67, 70) and len(a) >= 3:   # AccessChain family
                self.ptr_of[a[1]] = (a[2], list(a[3:]))
            elif op == 61 and len(a) >= 3:            # OpLoad
                self.loads.append((a[1], a[2]))
            elif op == 81 and len(a) >= 3:            # OpCopyObject
                if a[2] in self.ptr_of:
                    self.ptr_of[a[1]] = self.ptr_of[a[2]]

    @staticmethod
    def _str(words):
        return bytes(struct.pack('<%dI' % len(words), *words)).split(b'\0')[0].decode('utf8', 'replace')

    def cint(self, cid):
        """Constant integer value, or None."""
        if cid not in self.const:
            return None
        t, vals = self.const[cid]
        if not vals:
            return 0
        top, ta = self.types.get(t, (None, None))
        if top == 22:                                  # float
            return struct.unpack('<f', struct.pack('<I', vals[0] & 0xFFFFFFFF))[0]
        if top == 21 and ta and ta[0] == 64:
            return vals[0] | (vals[1] << 32) if len(vals) > 1 else vals[0]
        return vals[0]

    def tsize(self, t):
        """Byte size of a type, or None if not fixed."""
        if t not in self.types:
            return None
        op, a = self.types[t]
        if op == 22:
            return a[0] // 8
        if op == 21:
            return a[0] // 8
        if op == 20:
            return 4
        if op == 23:
            cs = self.tsize(a[0])
            return None if cs is None else cs * a[1]
        if op == 24:
            cs = self.tsize(a[0])
            return None if cs is None else cs * a[1] * a[2]
        if op == 28:                                   # array: length is a constant id
            n = self.cint(a[1])
            es = self.tsize(a[0])
            if n is None or es is None:
                return None
            stride = self.decor.get(t, {}).get(6, [None])[0]
            return (stride if stride else es) * n
        if op == 30:                                   # struct: max(member offset + size)
            end = 0
            for mi, mt in enumerate(a):
                off = self.mdecor.get(t, {}).get(mi, {}).get(35, [None])[0]
                sz = self.tsize(mt)
                if off is None or sz is None:
                    return None
                end = max(end, off + sz)
            return end
        return None

    def elem_stride(self, arr_type):
        op, a = self.types[arr_type]
        if op in (28, 29):
            st = self.decor.get(arr_type, {}).get(6, [None])[0]
            if st:
                return st
            return self.tsize(a[0])
        return None

    def resolve(self, ptr_id):
        """(var id, [constant index values]) or None if any index is not constant."""
        if ptr_id not in self.ptr_of:
            return None
        base, idx = self.ptr_of[ptr_id]
        if base not in self.var:
            return None
        vals = []
        for i in idx:
            v = self.cint(i)
            if v is None or isinstance(v, float):
                return None
            vals.append(v)
        return base, vals

    def byte_range(self, var_id, indices):
        """Byte range touched by an access chain into a Uniform/StorageBuffer variable."""
        pt, sc = self.var[var_id]
        if pt not in self.types or self.types[pt][0] != 32:
            return None
        cur = self.types[pt][1][1]                     # pointee type
        offset = 0
        for depth, ix in enumerate(indices):
            if cur not in self.types:
                return None
            op, a = self.types[cur]
            if op == 30:                               # struct member
                if ix >= len(a):
                    return None
                off = self.mdecor.get(cur, {}).get(ix, {}).get(35, [None])[0]
                if off is None:
                    return None
                offset += off
                cur = a[ix]
            elif op in (28, 29):                       # array element
                st = self.elem_stride(cur)
                if st is None:
                    return None
                offset += st * ix
                cur = a[0]
            elif op == 24:                             # matrix column
                st = self.decor.get(cur, {}).get(7, [None])[0]
                cs = self.tsize(a[0])
                if cs is None:
                    return None
                st = st or cs * a[1]
                offset += st * ix
                cur = a[0]
                # a matrix column is a vector; remaining indices handled below
                op2, a2 = self.types.get(cur, (None, None))
                if op2 == 23:
                    pass
            elif op == 23:                             # vector component
                cs = self.tsize(a[0])
                if cs is None:
                    return None
                offset += cs * ix
                cur = a[0]
            else:
                return None
        sz = self.tsize(cur)
        if sz is None:
            return None
        return offset, offset + sz

    def uniform_reads(self):
        """binding -> {'name','set','reads':[(begin,end)], 'decl_size'} for Uniform vars."""
        out = {}
        for vid, (pt, sc) in self.var.items():
            if sc not in (2, 12):                      # Uniform, StorageBuffer
                continue
            d = self.decor.get(vid, {})
            binding = d.get(33, [None])[0]
            dset = d.get(34, [None])[0]
            reads = []
            for res, ptr in self.loads:
                r = self.resolve(ptr)
                if not r or r[0] != vid:
                    continue
                br = self.byte_range(vid, r[1])
                if br:
                    reads.append(br)
            # also record chains that are never loaded (still a read of the address)
            decl = None
            if pt in self.types and self.types[pt][0] == 32:
                decl = self.tsize(self.types[pt][1][1])
            out[binding] = {'name': self.name.get(vid, 'var%d' % vid), 'set': dset,
                            'storage': STORAGE.get(sc, sc), 'reads': sorted(set(reads)),
                            'decl_size': decl, 'var': vid}
        return out


def analyse(path):
    m = Module(Path(path).read_bytes())
    return m, m.uniform_reads()


def main(argv):
    for p in argv:
        m, u = analyse(p)
        print('== %s  (words=%d bound=%d)' % (Path(p).name, len(m.words), m.bound))
        if not u:
            print('   no Uniform / StorageBuffer variables')
        for binding, info in sorted(u.items(), key=lambda kv: (kv[0] is None, kv[0])):
            reads = info['reads']
            span = (min(r[0] for r in reads), max(r[1] for r in reads)) if reads else None
            print('   Binding=%s set=%s %-10s %-8s decl_size=%s' %
                  (binding, info['set'], info['storage'], info['name'], info['decl_size']))
            if reads:
                print('      consumed bytes %d..%d (exclusive), %d distinct element(s):' %
                      (span[0], span[1], len(reads)))
                print('      ' + ' '.join('[%d,%d)' % r for r in reads))
                merged = []
                for b, e in reads:
                    if merged and b <= merged[-1][1]:
                        merged[-1] = (merged[-1][0], max(merged[-1][1], e))
                    else:
                        merged.append((b, e))
                print('      merged: ' + ' '.join('[%d,%d)' % r for r in merged))
            else:
                print('      no constant-index loads found')
        print()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))