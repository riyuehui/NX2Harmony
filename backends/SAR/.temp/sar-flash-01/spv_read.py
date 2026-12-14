"""Minimal SPIR-V reader for the small fragment shaders we already extracted locally.

No spirv-dis / glslang on this machine, and the shader must not leave the device, so parse
the binary directly. Enough to answer one question: which uniform rows does this fragment
shader read, and what does it do with them? That tells us whether the row4.x / row5
difference seen in the bright frames is a colour scale, a light term, or something else.
"""
import struct
import sys
from pathlib import Path

OPS = {
    1: "OpUndef", 2: "OpSourceContinued", 3: "OpSource", 4: "OpSourceExtension",
    5: "OpName", 6: "OpMemberName", 7: "OpString", 8: "OpLine",
    10: "OpExtension", 11: "OpExtInstImport", 12: "OpExtInst",
    14: "OpMemoryModel", 15: "OpEntryPoint", 16: "OpExecutionMode",
    17: "OpCapability", 19: "OpTypeVoid", 20: "OpTypeBool", 21: "OpTypeInt",
    22: "OpTypeFloat", 23: "OpTypeVector", 24: "OpTypeMatrix", 25: "OpTypeImage",
    26: "OpTypeSampler", 27: "OpTypeSampledImage", 28: "OpTypeArray",
    29: "OpTypeRuntimeArray", 30: "OpTypeStruct", 31: "OpTypeOpaque",
    32: "OpTypePointer", 33: "OpTypeFunction",
    39: "OpConstantTrue", 40: "OpConstantFalse", 41: "OpConstant",
    42: "OpConstantComposite", 43: "OpConstantSampler", 44: "OpConstantNull",
    48: "OpSpecConstantTrue", 49: "OpSpecConstantFalse", 50: "OpSpecConstant",
    51: "OpSpecConstantComposite", 52: "OpSpecConstantOp",
    54: "OpFunction", 55: "OpFunctionParameter", 56: "OpFunctionEnd",
    57: "OpFunctionCall",
    59: "OpVariable", 60: "OpImageTexelPointer", 61: "OpLoad", 62: "OpStore",
    63: "OpCopyMemory", 65: "OpAccessChain", 66: "OpInBoundsAccessChain",
    68: "OpArrayLength", 69: "OpGenericPtrMemSemantics", 70: "OpInBoundsPtrAccessChain",
    71: "OpDecorate", 72: "OpMemberDecorate", 73: "OpDecorationGroup",
    74: "OpGroupDecorate", 75: "OpGroupMemberDecorate",
    77: "OpVectorShuffle", 78: "OpCompositeConstruct", 79: "OpCompositeExtract",
    80: "OpCompositeInsert", 81: "OpCopyObject", 82: "OpTranspose",
    84: "OpSampledImage", 85: "OpImageSampleImplicitLod", 86: "OpImageSampleExplicitLod",
    87: "OpImageSampleDrefImplicitLod", 88: "OpImageSampleDrefExplicitLod",
    90: "OpImageSampleProjImplicitLod", 91: "OpImageSampleProjExplicitLod",
    96: "OpImageFetch", 99: "OpImageRead", 100: "OpImageWrite",
    124: "OpConvertFToU", 125: "OpConvertFToS", 126: "OpConvertSToF",
    127: "OpConvertUToF", 128: "OpUConvert", 129: "OpSConvert", 130: "OpFConvert",
    131: "OpQuantizeToF16", 132: "OpConvertPtrToU", 133: "OpSatConvertSToU",
    134: "OpSatConvertUToS", 135: "OpConvertUToPtr", 136: "OpPtrCastToGeneric",
    137: "OpGenericCastToPtr", 138: "OpGenericCastToPtrExplicit", 139: "OpBitcast",
    141: "OpSNegate", 142: "OpFNegate", 143: "OpIAdd", 144: "OpFAdd",
    145: "OpISub", 146: "OpFSub", 147: "OpIMul", 148: "OpFMul",
    149: "OpUDiv", 150: "OpSDiv", 151: "OpFDiv", 152: "OpUMod", 153: "OpSRem",
    154: "OpSMod", 155: "OpFRem", 156: "OpFMod", 157: "OpVectorTimesScalar",
    158: "OpMatrixTimesScalar", 159: "OpVectorTimesMatrix", 160: "OpMatrixTimesVector",
    161: "OpMatrixTimesMatrix", 162: "OpOuterProduct", 163: "OpDot",
    164: "OpIAddCarry", 165: "OpISubBorrow", 166: "OpUMulExtended",
    167: "OpSMulExtended", 168: "OpAny", 169: "OpAll", 170: "OpIsNan",
    171: "OpIsInf", 172: "OpIsFinite", 173: "OpIsNormal", 174: "OpSignBitSet",
    175: "OpLessOrGreater", 176: "OpOrdered", 177: "OpUnordered",
    178: "OpLogicalEqual", 179: "OpLogicalNotEqual", 180: "OpLogicalOr",
    181: "OpLogicalAnd", 182: "OpLogicalNot", 183: "OpSelect",
    184: "OpIEqual", 185: "OpINotEqual", 186: "OpUGreaterThan",
    187: "OpSGreaterThan", 188: "OpUGreaterThanEqual", 189: "OpSGreaterThanEqual",
    190: "OpULessThan", 191: "OpSLessThan", 192: "OpULessThanEqual",
    193: "OpSLessThanEqual", 194: "OpFOrdEqual", 195: "OpFUnordEqual",
    196: "OpFOrdNotEqual", 197: "OpFUnordNotEqual", 198: "OpFOrdLessThan",
    199: "OpFUnordLessThan", 200: "OpFOrdGreaterThan", 201: "OpFUnordGreaterThan",
    202: "OpFOrdLessThanEqual", 203: "OpFUnordLessThanEqual",
    204: "OpFOrdGreaterThanEqual", 205: "OpFUnordGreaterThanEqual",
    207: "OpShiftRightLogical", 208: "OpShiftRightArithmetic", 209: "OpShiftLeftLogical",
    210: "OpBitwiseOr", 211: "OpBitwiseXor", 212: "OpBitwiseAnd", 213: "OpNot",
    214: "OpBitFieldInsert", 215: "OpBitFieldSExtract", 216: "OpBitFieldUExtract",
    217: "OpBitReverse", 218: "OpBitCount", 219: "OpDPdx", 220: "OpDPdy",
    221: "OpFwidth", 222: "OpDPdxFine", 223: "OpDPdyFine", 224: "OpFwidthFine",
    225: "OpDPdxCoarse", 226: "OpDPdyCoarse", 227: "OpFwidthCoarse",
    232: "OpControlBarrier", 233: "OpMemoryBarrier", 234: "OpAtomicLoad",
    235: "OpAtomicStore", 236: "OpAtomicExchange", 237: "OpAtomicCompareExchange",
    245: "OpPhi", 246: "OpLoopMerge", 247: "OpSelectionMerge", 248: "OpLabel",
    249: "OpBranch", 250: "OpBranchConditional", 251: "OpSwitch", 252: "OpKill",
    253: "OpReturn", 254: "OpReturnValue", 255: "OpUnreachable",
    257: "OpLifetimeStart", 258: "OpLifetimeStop",
}
DECOR = {0: "RelaxedPrecision", 1: "SpecId", 2: "Block", 3: "BufferBlock",
         4: "RowMajor", 5: "ColMajor", 6: "ArrayStride", 7: "MatrixStride",
         8: "GLSLShared", 9: "GLSLPacked", 10: "CPacked", 11: "BuiltIn",
         13: "NoPerspective", 14: "Flat", 15: "Patch", 16: "Centroid",
         17: "Sample", 18: "Invariant", 19: "Restrict", 20: "Aliased",
         21: "Volatile", 22: "Constant", 23: "Coherent", 24: "NonWritable",
         25: "NonReadable", 26: "Uniform", 29: "Location", 30: "Component",
         31: "Index", 32: "Binding", 33: "DescriptorSet", 34: "Offset",
         35: "XfbBuffer", 36: "XfbStride", 37: "FuncParamAttr", 38: "FPRoundingMode",
         39: "FPFastMathMode", 40: "LinkageAttributes", 41: "NoContraction",
         42: "InputAttachmentIndex", 43: "Alignment"}
STORAGE = {0: "UniformConstant", 1: "Input", 2: "Uniform", 3: "Output",
           4: "Workgroup", 5: "CrossWorkgroup", 6: "Private", 7: "Function",
           8: "Generic", 9: "PushConstant", 10: "AtomicCounter", 11: "Image",
           12: "StorageBuffer", 5349: "PhysicalStorageBuffer"}

path = Path(sys.argv[1])
data = path.read_bytes()
magic, ver, gen, bound, schema = struct.unpack_from("<5I", data, 0)
assert magic == 0x07230203, "not SPIR-V"
words = struct.unpack_from("<%dI" % ((len(data) - 20) // 4), data, 20)
print("file=%s  words=%d bound=%d" % (path.name, len(words), bound))

insts = []
i = 0
while i < len(words):
    op = words[i] & 0xFFFF
    cnt = words[i] >> 16
    if cnt == 0:
        break
    insts.append((op, words[i + 1:i + cnt]))
    i += cnt

names, mnames, decor, types, consts, vars_, inst_by_id = {}, {}, {}, {}, {}, {}, {}
for op, a in insts:
    if op == 5 and len(a) >= 2:
        names[a[0]] = bytes(struct.pack("<%dI" % (len(a) - 1), *a[1:])).split(b"\0")[0].decode("utf8", "replace")
    elif op == 6 and len(a) >= 3:
        mnames.setdefault(a[0], {})[a[1]] = bytes(struct.pack("<%dI" % (len(a) - 2), *a[2:])).split(b"\0")[0].decode("utf8", "replace")
    elif op == 71 and len(a) >= 2:
        decor.setdefault(a[0], []).append((a[1], list(a[2:])))
    elif op == 72 and len(a) >= 3:
        decor.setdefault((a[0], a[1]), []).append((a[2], list(a[3:])))
    elif op in (19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 32, 33):
        types[a[0]] = (op, list(a[1:]))
        inst_by_id[a[0]] = (op, list(a[1:]))
    elif op in (41, 42, 44, 39, 40):
        consts[a[0]] = (op, list(a[1:]))
        inst_by_id[a[0]] = (op, list(a[1:]))
    elif op == 59:
        vars_[a[1]] = (a[0], a[2], a[3] if len(a) > 3 else None)
        inst_by_id[a[1]] = (op, list(a[1:]))
    elif op == 54:
        inst_by_id[a[1]] = (op, list(a[1:]))
    elif op == 248:
        inst_by_id[a[0]] = (op, list(a[1:]))
    elif op in (15, 16):
        inst_by_id.setdefault(("entry", len(inst_by_id)), (op, list(a)))


def tname(t):
    if t not in types:
        return "?"
    op, a = types[t]
    if op == 19:
        return "void"
    if op == 20:
        return "bool"
    if op == 21:
        return "%sint%d" % ("s" if a[1] else "u", a[0])
    if op == 22:
        return "float%d" % a[0]
    if op == 23:
        return "vec%d<%s>" % (a[1], tname(a[0]))
    if op == 24:
        return "mat%dx%d" % (a[2], a[1])
    if op == 28:
        return "array[%s]" % tname(a[0])
    if op == 30:
        return "struct{%s}" % ",".join(tname(x) for x in a)
    if op == 32:
        return "%s*%s" % (STORAGE.get(a[0], a[0]), tname(a[1]))
    if op == 25:
        return "image"
    if op == 27:
        return "sampledImage"
    return "op%d" % op


def cval(c):
    if c not in consts:
        return None
    op, a = consts[c]
    if op == 41:
        t = a[0]
        if t in types and types[t][0] == 22:
            return struct.unpack("<f", struct.pack("<I", a[1]))[0]
        return a[1]
    if op == 44:
        return 0
    return None


def label(x):
    if x in names:
        return names[x]
    if x in consts:
        v = cval(x)
        if v is not None:
            return str(v)
    if x in vars_:
        t, sc, _ = vars_[x]
        ds = [d for d in decor.get(x, [])]
        dss = ",".join("%s=%s" % (DECOR.get(k, k), v) for k, v in ds)
        return "var%d:%s[%s]%s" % (x, STORAGE.get(sc, sc), tname(t), ("{" + dss + "}") if dss else "")
    return "%%%d" % x


print("\n== variables ==")
for vid, (t, sc, init) in vars_.items():
    ds = ",".join("%s=%s" % (DECOR.get(k, k), v) for k, v in decor.get(vid, []))
    print("  %%%d %-14s %-28s %s %s" % (vid, STORAGE.get(sc, sc), tname(t), ds,
                                        names.get(vid, "")))
    if t in types and types[t][0] == 32:
        pt = types[t][1][1]   # OpTypePointer operands: storage class, pointee type
        if pt in types and types[pt][0] == 30:
            for mi, mt in enumerate(types[pt][1]):
                md = ",".join("%s=%s" % (DECOR.get(k, k), v) for k, v in decor.get((pt, mi), []))
                print("        member %d: %-20s %s %s" % (mi, tname(mt), md,
                                                          mnames.get(pt, {}).get(mi, "")))

print("\n== instruction trace ==")
for op, a in insts:
    nm = OPS.get(op, "Op%d" % op)
    if op in (5, 6, 7, 8, 10, 11, 14, 17, 71, 72, 73, 74, 75, 19, 20, 21, 22, 23,
              24, 25, 26, 27, 28, 29, 30, 32, 33, 41, 42, 44, 3, 16):
        continue
    if op == 54:
        print("  FUNCTION %%%d" % a[1])
        continue
    if op == 248:
        print("  label %%%d:" % a[0])
        continue
    if op in (65, 66):
        chain = [label(x) for x in a[2:]]
        print("    %%%d = %s %s -> %s" % (a[1], nm, label(a[2]), " / ".join(chain)))
        continue
    if op == 61:
        print("    %%%d = Load %s" % (a[1], label(a[2])))
        continue
    if op == 59:
        continue
    if not a:
        print("    %s" % nm)
        continue
    # ops with a result id put the type first, then the id; show the raw opcode too so a
    # mislabelled name in the table above cannot be read as fact
    has_res = op not in (62, 249, 250, 251, 252, 253, 254, 255, 232, 233, 246, 247,
                         257, 258, 15, 16, 56, 63, 74, 75, 100)
    rid = a[1] if (has_res and len(a) > 1) else a[0]
    args = " ".join(label(x) for x in (a[2:] if has_res else a[1:]))
    print("    %%%d = %s(op%d) %s" % (rid, nm, op, args))