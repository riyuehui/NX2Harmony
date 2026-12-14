#!/usr/bin/env python3
"""Bind the native loader to the verified images: <game-data>/runtime-tables.bin (stays local, never committed).

DRAGON QUEST XI S 1.0.4 (v262144, NintendoSDK 7.3.2, Unreal Engine 4.18.3 / JackGame) copy of Kirby Star Allies'
(ksa/prepare_runtime_ksa.py, itself mkw/prepare_runtime_mkw.py, oot/prepare_runtime_oot.py and totk-android
games/totk/scripts/prepare_runtime.py at e3c915f): three modules, main, subsdk0 (NintendoSDK_movie, the WebM cutscenes)
and sdk, in runtime/loader.c's default names[NM] order under TOTK_GAME_DQXIS (nmodule 3, the order Horizon loads them);
the report is dqxis/rewrite_dqxis.py's (status pass, rom_version v262144, equiv passed on every module, no pointer
authentication); the tables are marked dqxis262 (runtime/game_version.h TOTK_GAME_DIR "dqxis262144"; the header has 8
bytes for it and the loader compares those 8, "dqxis262"). Each symbol's visibility (st_other & 3) goes into the record's
reserved byte, as in the MKW / KSA copy: the loader binds default-visibility global definitions in load order, as
Horizon's rtld does (nxnative dm/host/loader.c:411-416), so sdk's references to operator new / delete and the shared
nn::sf RTTI reach main's copies.

Checked offline on the card's update ExeFS (2026-12-11, decompressed NSOs): every module has DT_INIT in the first form
(sub / stp / stp / add, then the flag's adrp x19 at +16 and its ldr w8 at +20; SDK 7.3.2 on the Switch 1 has no pacibsp
in front, so the Switch 2 forms with adrp at +20 cannot occur). The other three forms are kept as the compiler's
alternatives. Relocation kinds 257 / 1025 / 1026 / 1027 in DT_RELA and DT_JMPREL, no RELR; DT_HASH and DT_GNU_HASH both,
and DT_HASH's nchain equals the NSO header's dynsym extent (checked again here for every module: main 22683, subsdk0
11520, sdk 25091); main has one GetSystemTick PLT stub of the adrp x16 / ldr x17 / add / br x17 form near the end of its
text (the original stub at main+0x4abe470, slot 0x77f8fb8).

The loader reads the file at start (runtime/loader.c load_tables), so the program itself holds nothing of the game.

usage (host Python or nativegames-tools:1; the card's update exefs, read only):
  python -B prepare_runtime_dqxis.py --rewritten <rewrite>/rewritten --report <rewrite>/rewritten/phase12-validation.json
                                     --out <game-data> --exefs prepared/dqxis/update/exefs"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'oot' / 'd2r'))   # the d2r copy dqxis/rewrite_dqxis.py rewrote with
from relr import decode_relr
MODULES = ['main', 'subsdk0', 'sdk']     # runtime/loader.c names[NM], TOTK_GAME_DQXIS (the default three)
TOTK_GAME_DIR = 'dqxis262144'            # runtime/game_version.h, TOTK_GAME_DQXIS
EXPECTED = ROOT.parent / 'assets' / 'expected-dqxis-v262144.json'
# The DT_INIT state load forms the NintendoSDK compiler emits for a Switch 1 module. SDK 7.3.2 (all three modules here,
# checked 2026-12-11) is the first: no pacibsp, the flag's adrp x19 at +16 and its ldr w8 at +20. The other three are the
# compiler's alternatives (rewrite_dqxis.py step 6 guarantees the Switch 1 code has no pointer authentication, so an
# adrp at +20 behind a pacibsp cannot occur).
DT_INIT_FORMS = ((16, 19, 20), (16, 20, 24), (20, 19, 24), (20, 20, 28))
parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--version', choices=(TOTK_GAME_DIR,), default=TOTK_GAME_DIR)
parser.add_argument('--rewritten', required=True, help='folder of the rewritten modules (rewrite_dqxis.py <out>/rewritten)')
parser.add_argument('--report', required=True, help="rewrite_dqxis.py's phase12-validation.json naming their hashes")
parser.add_argument('--out', required=True, help='game-data folder for runtime-tables.bin')
parser.add_argument('--exefs', required=True, help="folder of the original modules (the card's update exefs: the NSO header's dynsym extent)")
args = parser.parse_args()
version = args.version
MARK = version.encode()[:8]   # the header's 8 bytes; loader.c compares them with TOTK_GAME_DIR's first 8
assert MARK == b'dqxis262'
OUT = Path(args.out)
OUT.mkdir(parents=True, exist_ok=True)
REWRITTEN = Path(args.rewritten).resolve()
REPORT = Path(args.report)
EXEFS = Path(args.exefs)
report = json.loads(REPORT.read_text(encoding='utf-8'))
assert report['status'] == 'pass' and report['rom_version'] == 'v262144', f'{REPORT}: not a passing v262144 report'
assert sorted(report.get('equiv', {})) == sorted(MODULES) and all(report['equiv'][n].get('ok') for n in MODULES), \
    'the report has no passing equiv for every module (rewrite_dqxis.py step 7)'
# rewrite_dqxis.py --skip-equiv: no equiv run here for a module whose Darwin image is the recorded one (checked below with
# the others: the same image equiv passed on when it was recorded); every other module's own run must have passed
SKIPPED = [n for n in MODULES if report['equiv'][n].get('skipped') == 'recorded-image']
assert all(not report['equiv'][n]['divergent_sites'] and not report['equiv'][n]['mutations_missed']
           for n in MODULES if n not in SKIPPED)
assert not any({k: v for k, v in (report.get('pointer_authentication_removed', {}).get(n) or {}).items() if k != 'hint'}
               for n in MODULES), \
    'pointer authentication in a Switch 1 module (rewrite_dqxis.py step 6)'   # only PAC hints, if any, are NOPed
# The Darwin images the HarmonyOS ones were compared with are the ones recorded in assets (rewrite_dqxis.py --record).
expected = json.loads(EXPECTED.read_text(encoding='utf-8'))
assert expected['modules'] == MODULES and expected['version'] == 'v262144', f'{EXPECTED}: not this game version'
for name in MODULES:
    assert report['darwin_image_sha256'][name] == expected['rewritten_sha256'][f'{name}.patched.bin'], \
        f'{name}: the report\'s Darwin image is not the one recorded in {EXPECTED.name}'
    if name in SKIPPED:
        assert report['equiv'][name]['image_sha256'] == expected['rewritten_sha256'][f'{name}.patched.bin'], \
            f'{name}: equiv skipped for an image that is not the recorded one'
    assert report['module_file_sha256'][f'exefs/{name}'] == expected['exefs_sha256'][name], f'{name}: another ExeFS'
# The report names files relative to the folder that made them: the folder holding the report's folder.
BASES = [ROOT, *REPORT.resolve().parents]
def report_key(path):
    path = path.resolve()
    for base in BASES:
        for key in report['module_file_sha256']:
            if (base / key).resolve() == path:
                return base, key
    raise AssertionError(f'{path} is not named by {REPORT}')
modules = []
for name in MODULES:
    path = REWRITTEN / f'{name}.patched.bin'
    image = path.read_bytes()
    digest = hashlib.sha256(image).hexdigest()
    work, key = report_key(path)
    assert digest == report['module_file_sha256'][key], 'Unverified rewrite'
    layout = {}
    for line in (REWRITTEN / f'{name}.fixups.tsv').read_text().splitlines():
        _, key, value = line.split()
        layout[key] = int(value, 0)
    mod0 = struct.unpack_from('<I', image, 4)[0]
    assert image[mod0:mod0 + 4] == b'MOD0'
    dyn = mod0 + struct.unpack_from('<i', image, mod0 + 4)[0]
    tags = {}
    for offset in range(dyn, dyn + 4096 * 16, 16):
        tag, value = struct.unpack_from('<qQ', image, offset)
        if tag == 0: break
        tags[tag] = value
    else: raise ValueError('Unterminated dynamic table')
    # NintendoSDK 7.3.2 writes DT_HASH (and DT_GNU_HASH) in every module: its nchain is the count. The NSO's verified
    # dynsym extent must say the same (the GNU-hash-only path of the MKW copy, kept as a cross-check).
    raw = (EXEFS / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == report['module_file_sha256'][f'exefs/{name}'], \
        f'{name}: --exefs holds another module than the report'
    _, _, symbol_offset, symbol_size = struct.unpack_from('<IIII', raw, 0x90)
    assert layout['RO_OFF'] + symbol_offset == tags[6] and symbol_size % 24 == 0
    assert 0 < symbol_size <= layout['DATA_OFF'] - tags[6]
    nsym = symbol_size // 24
    if 4 in tags:
        assert struct.unpack_from('<I', image, tags[4] + 4)[0] == nsym, f'{name}: DT_HASH nchain differs from the NSO dynsym'
    assert tags[11] == 24 and tags[9] == 24 and tags[20] == 7
    symbols = []
    for i in range(nsym):
        no, info, other, section, value, size = struct.unpack_from('<IBBHQQ', image, tags[6] + 24 * i)
        end = image.index(0, tags[5] + no, tags[5] + tags[10])
        symbols.append(dict(name=image[tags[5] + no:end].decode(), value=value, size=size,
                            defined=bool(section), binding=info >> 4, type=info & 15, visibility=other & 3))
    relocs = [dict(where=where, kind=1027, symbol=0, addend=addend)
              for where, addend in decode_relr(image, tags, layout['DATA_OFF'], layout['KEY_PAGE_OFF'])]   # none in SDK 7.3.2
    relocated = {reloc['where'] for reloc in relocs}
    for address, size in [(tags[7], tags[8]), (tags[23], tags[2])]:
        assert size % 24 == 0
        for offset in range(address, address + size, 24):
            where, info, addend = struct.unpack_from('<QQq', image, offset)
            kind, si = info & 0xffffffff, info >> 32
            assert kind in [257, 1025, 1026, 1027] and si < nsym
            assert layout['DATA_OFF'] <= where <= layout['KEY_PAGE_OFF'] - 8
            assert kind != 1027 or 0 <= addend < layout['KEY_PAGE_OFF']
            assert where not in relocated, 'Duplicate RELR/RELA relocation'
            relocated.add(where)
            relocs.append(dict(where=where, kind=kind, symbol=si, addend=addend))
    gates = []
    for line in (REWRITTEN / f'{name}.gates.tsv').read_text().splitlines():
        ret, kind, arg, original = line.split()
        assert kind in ['cntpct', 'cntvct', 'svc']
        gates.append(dict(ret=int(ret, 0), timer=kind != 'svc', arg=int(arg), original=int(original, 0)))
    gates.sort(key=lambda g: g['ret'])   # runtime_dispatch uses binary search
    assert len({g['ret'] for g in gates}) == len(gates), 'duplicate gate return address'
    # Match the compiler's actual DT_INIT state load before decoding it: NintendoSDK 7.3.2 on the Switch 1 (all three
    # modules here) is (+16, x19, +20), the first of DT_INIT_FORMS; the others are the compiler's alternatives.
    for adrp_offset, flag_reg, load_offset in DT_INIT_FORMS:
        a, w = struct.unpack_from('<I', image, tags[12]+adrp_offset)[0], struct.unpack_from('<I', image, tags[12]+load_offset)[0]
        if a & 0x9f00001f == 0x90000000 | flag_reg and w & 0xffc003ff == 0xb9400008 | (flag_reg << 5): break
    assert a & 0x9f00001f == 0x90000000 | flag_reg and w & 0xffc003ff == 0xb9400008 | (flag_reg << 5), f'{name}: DT_INIT form'
    imm = ((a >> 29) & 3) | (((a >> 5) & 0x7ffff) << 2)
    imm = (imm ^ (1 << 20)) - (1 << 20)
    ctor_flag = ((tags[12]+adrp_offset) & ~4095) + (imm << 12) + ((w >> 10) & 0xfff)*4
    assert layout['DATA_OFF'] <= ctor_flag < layout['KEY_PAGE_OFF']
    modules.append(dict(name=name, sha256=digest, size=len(image), ctor_flag=ctor_flag, layout=layout, tags=tags,
                        symbols=symbols, relocs=relocs, gates=gates, dt_init_form=[adrp_offset, flag_reg, load_offset]))

# Find main's ORIGINAL PLT stub addressing the relocated GetSystemTick slot.
main = modules[0]
target = '_ZN2nn2os13GetSystemTickEv'
slot = next(r['where'] for r in main['relocs'] if main['symbols'][r['symbol']]['name'] == target and r['kind'] == 1026)
image = (REWRITTEN / 'main.patched.bin').read_bytes()
plt = []
for address in range(main['layout']['TEXT_END'] - 0x10000, main['layout']['TEXT_END'] - 12, 4):
    a, b, c, d = struct.unpack_from('<IIII', image, address)
    if a & 0x9f00001f != 0x90000010 or b & 0xffc003ff != 0xf9400211 or d != 0xd61f0220: continue
    imm = ((a >> 29) & 3) | (((a >> 5) & 0x7ffff) << 2)
    imm = (imm ^ (1 << 20)) - (1 << 20)
    referenced = (address & ~4095) + (imm << 12) + ((b >> 10) & 0xfff) * 8
    if referenced == slot: plt.append(address)
assert len(plt) == 1, f'PLT matches {plt}'
main['probe_plt'] = plt[0]
main['probe_slot'] = slot

# runtime-tables.bin in the layouts of runtime/loader.c load_tables: a 64-byte header, one 224-byte record per module, each
# module's symbols, relocations and gates (24 bytes each, 8-byte aligned), then the symbol names. Format 2: the record
# gained image_size and file_image_len for the FAR layout (patch area before the module base).
HEADER, RECORD = 64, 224
strings, arrays, records = bytearray(), bytearray(), []
def place(blob):
    arrays.extend(bytes(-len(arrays) % 8))
    arrays.extend(blob)
    return HEADER + RECORD * len(modules) + len(arrays) - len(blob)
for m in modules:
    names = []
    for s in m['symbols']:
        names.append(len(strings))
        strings.extend(s['name'].encode() + b'\0')
    # the reserved byte holds the visibility (st_other & 3): runtime/loader.c binds default-visibility global
    # definitions in load order, as Horizon's rtld does (DQXI's main and sdk both define operator new / delete)
    symbols = b''.join(struct.pack('<QQIBBBB', s['value'], s['size'], n, int(s['defined']), s['binding'], s['type'], s['visibility'])
                       for s, n in zip(m['symbols'], names))
    relocs = b''.join(struct.pack('<QIIq', r['where'], r['kind'], r['symbol'], r['addend']) for r in m['relocs'])
    gates = b''.join(struct.pack('<QQII', g['ret'], g['original'], int(g['timer']), g['arg']) for g in m['gates'])
    l, t = m['layout'], m['tags']
    # FAR (patch_nso.py): the patch area precedes the base, so PATCH_OFF is negative; the record carries the whole image
    # extent (IMAGE_SIZE) and the file's image part (FILE_IMAGE_LEN), from which the loader derives the patch length.
    # NEAR keeps the old arithmetic: image_size = the key page end, file_image_len = PATCH_OFF (the patch area's file offset).
    far = l['PATCH_OFF'] < 0
    image_size = l['IMAGE_SIZE'] if far else l['KEY_PAGE_OFF'] + 0x4000
    file_image_len = l['FILE_IMAGE_LEN'] if far else l['PATCH_OFF']
    records.append(struct.pack('<16s72s15Q4I', m['name'].encode(), m['sha256'].encode(), m['size'], image_size, file_image_len,
                               l['TEXT_END'], l['RO_OFF'], l['DATA_OFF'], l['PATCH_OFF'] % 2**64, l['KEY_PAGE_OFF'],
                               t.get(12, 0), m['ctor_flag'], t.get(25, 0), t.get(27, 0), place(symbols), place(relocs),
                               place(gates), len(m['symbols']), len(m['relocs']), len(m['gates']), 0))
arrays.extend(bytes(-len(arrays) % 8))
strings_offset = HEADER + RECORD * len(modules) + len(arrays)
size = strings_offset + len(strings)
assert len(modules) == 3
header = struct.pack('<8s8sIIQQQQQ', b'TOTKTAB1', MARK, len(modules), 2, main['probe_plt'], slot, strings_offset,
                     len(strings), size)
assert len(header) == HEADER and all(len(r) == RECORD for r in records)
tables = OUT / 'runtime-tables.bin'
tables.with_suffix('.partial').write_bytes(header + b''.join(records) + arrays + strings)
tables.with_suffix('.partial').replace(tables)
# Details are evidence, not additional source code.
(OUT / 'runtime-layout.json').write_text(json.dumps(modules, indent=2) + '\n')
kinds = {}
for m in modules:
    for r in m['relocs']:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
print(json.dumps(dict(version=version, mark=MARK.decode(), modules=[m['name'] for m in modules],
                      relocations=sum(len(m['relocs']) for m in modules), relocation_kinds=dict(sorted(kinds.items())),
                      symbols={m['name']: len(m['symbols']) for m in modules},
                      non_default_visibility={m['name']: sum(1 for s in m['symbols'] if s['visibility']) for m in modules},
                      gates={m['name']: len(m['gates']) for m in modules},
                      dt_init_form={m['name']: m['dt_init_form'] for m in modules},
                      original_main_plt=hex(plt[0]), original_main_slot=hex(slot),
                      sha256=hashlib.sha256(tables.read_bytes()).hexdigest())))