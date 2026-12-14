"""Readable, correctly-numbered SPIR-V trace + uniform consumption, for comparing variants.

Reuses uniform_range.Module, whose opcode/decoration numbers come from the in-repo
spirv.hpp. Adds OpExtInstImport resolution and the GLSL.std.450 instruction names so an
OpExtInst can be read as Fma/Mix/etc. instead of an opaque number.

Usage: python fs_diff.py FILE.spv [FILE2.spv ...]
"""
import struct
import sys
from pathlib import Path

from uniform_range import Module, OPS, DECOR, STORAGE

GLSL = {1: 'Round', 2: 'RoundEven', 3: 'Trunc', 4: 'FAbs', 5: 'SAbs', 6: 'FSign', 7: 'SSign',
        8: 'Floor', 9: 'Ceil', 10: 'Fract', 11: 'Radians', 12: 'Degrees', 13: 'Sin', 14: 'Cos',
        15: 'Tan', 16: 'Asin', 17: 'Acos', 18: 'Atan', 19: 'Sinh', 20: 'Cosh', 21: 'Tanh',
        22: 'Asinh', 23: 'Acosh', 24: 'Atanh', 25: 'Atan2', 26: 'Pow', 27: 'Exp', 28: 'Log',
        29: 'Exp2', 30: 'Log2', 31: 'Sqrt', 32: 'InverseSqrt', 33: 'Determinant',
        34: 'MatrixInverse', 35: 'Modf', 36: 'ModfStruct', 37: 'FMin', 38: 'UMin', 39: 'SMin',
        40: 'FMax', 41: 'UMax', 42: 'SMax', 43: 'FClamp', 44: 'UClamp', 45: 'SClamp',
        46: 'FMix', 47: 'IMix', 48: 'Step', 49: 'SmoothStep', 50: 'Fma', 51: 'Frexp',
        52: 'FrexpStruct', 53: 'Ldexp', 54: 'PackSnorm4x8', 55: 'PackUnorm4x8',
        56: 'PackSnorm2x16', 57: 'PackUnorm2x16', 58: 'PackHalf2x16', 59: 'PackDouble2x32',
        60: 'UnpackSnorm2x16', 61: 'UnpackUnorm2x16', 62: 'UnpackHalf2x16',
        63: 'UnpackSnorm4x8', 64: 'UnpackUnorm4x8', 65: 'UnpackDouble2x32', 66: 'Length',
        67: 'Distance', 68: 'Cross', 69: 'Normalize', 70: 'FaceForward', 71: 'Reflect',
        72: 'Refract', 73: 'FindILsb', 74: 'FindSMsb', 75: 'FindUMsb', 76: 'InterpolateAtCentroid',
        77: 'InterpolateAtSample', 78: 'InterpolateAtOffset', 79: 'NMin', 80: 'NMax', 81: 'NClamp'}

# ops with no result id (operand 0 is not a type)
NO_RESULT = {62, 249, 250, 251, 252, 253, 254, 255, 232, 233, 246, 247, 257, 258,
             15, 16, 56, 63, 74, 75, 100, 11, 10, 14, 17, 5, 6, 7, 8, 71, 72, 73, 248}


class Trace:
    def __init__(self, m):
        self.m = m
        self.imports = {}
        for op, a in m.insts:
            if op == 11 and len(a) >= 2:
                self.imports[a[0]] = m._str(a[1:])

    def label(self, x):
        m = self.m
        if x in m.name:
            return m.name[x]
        if x in m.const:
            t, vals = m.const[x]
            top, ta = m.types.get(t, (None, None))
            if top == 22 and vals:
                return '%g' % struct.unpack('<f', struct.pack('<I', vals[0] & 0xFFFFFFFF))[0]
            if top == 21 and vals:
                return str(vals[0])
            if not vals:
                return 'null'
            return 'const(%s)' % ','.join(str(v) for v in vals)
        if x in m.var:
            pt, sc = m.var[x]
            d = m.decor.get(x, {})
            ds = ','.join('%s=%s' % (DECOR.get(k, k), v) for k, v in sorted(d.items()))
            tn = self.tname(pt)
            return '%s[%s]%s' % (STORAGE.get(sc, sc), tn, ('{' + ds + '}') if ds else '')
        if x in self.imports:
            return 'import<%s>' % self.imports[x]
        return '%%%d' % x

    def tname(self, t):
        m = self.m
        if t not in m.types:
            return '?'
        op, a = m.types[t]
        if op == 19:
            return 'void'
        if op == 20:
            return 'bool'
        if op == 21:
            return '%sint%d' % ('s' if a[1] else 'u', a[0])
        if op == 22:
            return 'float%d' % a[0]
        if op == 23:
            return 'vec%d<%s>' % (a[1], self.tname(a[0]))
        if op == 24:
            return 'mat%dx%d' % (a[2], a[1])
        if op == 28:
            return 'array[%s x %s]' % (self.tname(a[0]), self.label(a[1]))
        if op == 29:
            return 'runtimearray[%s]' % self.tname(a[0])
        if op == 30:
            return 'struct{%s}' % ','.join(self.tname(x) for x in a)
        if op == 32:
            return '%s*%s' % (STORAGE.get(a[0], a[0]), self.tname(a[1]))
        if op == 25:
            return 'image'
        if op == 27:
            return 'sampledImage'
        if op == 26:
            return 'sampler'
        return OPS.get(op, 'op%d' % op)

    def run(self):
        m = self.m
        print('  words=%d bound=%d' % (len(m.words), m.bound))
        print('  -- variables --')
        for vid, (pt, sc) in m.var.items():
            d = m.decor.get(vid, {})
            ds = ','.join('%s=%s' % (DECOR.get(k, k), v) for k, v in sorted(d.items()))
            print('    %%%-4d %-16s %-34s %s %s' % (vid, STORAGE.get(sc, sc), self.tname(pt),
                                                    ds, m.name.get(vid, '')))
            if pt in m.types and m.types[pt][0] == 32:
                ptt = m.types[pt][1][1]
                if ptt in m.types and m.types[ptt][0] == 30:
                    for mi, mt in enumerate(m.types[ptt][1]):
                        md = m.mdecor.get(ptt, {}).get(mi, {})
                        s = ','.join('%s=%s' % (DECOR.get(k, k), v) for k, v in sorted(md.items()))
                        print('         member %d: %-24s %s %s' % (mi, self.tname(mt), s,
                                                                   m.mname.get(ptt, {}).get(mi, '')))
        print('  -- uniform consumption --')
        for b, info in sorted(m.uniform_reads().items(), key=lambda kv: (kv[0] is None, kv[0])):
            rs = info['reads']
            merged = []
            for s, e in rs:
                if merged and s <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], e))
                else:
                    merged.append((s, e))
            print('    Binding=%s set=%s %s: %s' % (b, info['set'], info['name'],
                  ' '.join('[%d,%d)' % r for r in merged) or '(none)'))
        print('  -- trace --')
        for op, a in m.insts:
            nm = OPS.get(op, 'Op%d' % op)
            if op in (5, 6, 7, 8, 10, 14, 17, 71, 72, 73, 74, 75, 19, 20, 21, 22, 23, 24,
                      25, 26, 27, 28, 29, 30, 31, 32, 33, 41, 42, 43, 44, 46, 3, 16, 11, 59):
                continue
            if op == 54:
                print('    FUNCTION %%%d' % a[1])
                continue
            if op == 248:
                print('    label %%%d:' % a[0])
                continue
            if op == 15:
                print('    EntryPoint %s %%%d %s' % (a[0], a[1], self.label(a[2]) if len(a) > 2 else ''))
                continue
            if op == 12:
                setid, inst = a[2], a[3]
                g = GLSL.get(inst, str(inst)) if self.imports.get(setid, '').startswith('GLSL') else str(inst)
                ops = ' '.join(self.label(x) for x in a[4:])
                print('      %%%d = ExtInst %s %s' % (a[1], g, ops))
                continue
            if op in (65, 66, 67, 70):
                print('      %%%d = %s %s' % (a[1], nm, ' / '.join(self.label(x) for x in a[2:])))
                continue
            if op == 61:
                print('      %%%d = Load %s' % (a[1], self.label(a[2])))
                continue
            if op == 62:
                print('      Store %s <- %s' % (self.label(a[0]), self.label(a[1])))
                continue
            if not a:
                print('      %s' % nm)
                continue
            if op in NO_RESULT:
                print('      %s %s' % (nm, ' '.join(self.label(x) for x in a)))
                continue
            rid = a[1] if len(a) > 1 else a[0]
            print('      %%%d = %s(op%d) %s' % (rid, nm, op, ' '.join(self.label(x) for x in a[2:])))


def main(argv):
    for p in argv:
        m = Module(Path(p).read_bytes())
        print('== %s' % Path(p).name)
        Trace(m).run()
        print()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))