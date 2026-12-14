#!/usr/bin/env python3
"""Seed assets/expected-botw-v917504.json from the card image's ExeFS (the first build of a game records its own; later
builds compare against it). Reads prepared/botw/{base,update}/exefs (inspect_xci_botw.py's products): every module's
SHA-256, build ID, NSO0 flags and segment layout, the update's npdm facts, and the base card's own ExeFS hashes. The
RomFS block is left for merge_botw.sh, the rewritten images for rewrite_botw.py --record.

usage: python -B seed_expected_botw.py --exefs prepared/botw/update/exefs --base-exefs prepared/botw/base/exefs
              --out assets/expected-botw-v917504.json [--romfs prepared/botw/romfs/index.json]
"""
import argparse, hashlib, json, struct, sys
from pathlib import Path

MODULES = ('main', 'subsdk0', 'sdk')   # nxnative's profile of the game (dm/games/01007EF00011E000/game.tsv)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def module_facts(exefs, name):
    raw = (exefs / name).read_bytes()
    assert raw[:4] == b'NSO0', f'{name}: not an NSO'
    flags = int.from_bytes(raw[0xc:0x10], 'little')
    assert flags == 0x3F, f'{name}: flags {flags:#x}, not three LZ4 segments'
    u32 = lambda o: int.from_bytes(raw[o:o + 4], 'little')
    seg = [(u32(0x10 + 16 * i + 4), u32(0x10 + 16 * i + 8)) for i in range(3)]   # text, rodata, data
    bss = u32(0x3c)
    return dict(sha256=sha256(exefs / name), build_id=raw[0x40:0x50].hex(),
                image=dict(text=seg[0][1], rodata=seg[1][1], data=seg[2][1], bss=bss,
                          size=seg[2][0] + seg[2][1] + bss))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--exefs', type=Path, required=True, help='the update Program NCAs ExeFS (prepared/botw/update/exefs)')
    ap.add_argument('--base-exefs', type=Path, help='the base Program NCAs ExeFS (prepared/botw/base/exefs)')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--romfs', type=Path, help='merge_botw.sh index.json: fills the romfs block when given')
    a = ap.parse_args()
    exefs_sha256, build_id, image = {}, {}, {}
    for name in MODULES:
        f = module_facts(a.exefs, name)
        exefs_sha256[name] = f['sha256']
        if (a.exefs / f'{name}.npdm').is_file():   # only main carries an npdm in the ExeFS
            exefs_sha256[f'{name}.npdm'] = sha256(a.exefs / f'{name}.npdm')
        build_id[name] = f['build_id']
        image[name] = f['image']
        print(f'  {name}: build {f["build_id"]}, {f["image"]["size"]:,} B')
    for extra in ('rtld',):
        if (a.exefs / extra).is_file():
            exefs_sha256[extra] = sha256(a.exefs / extra)
            build_id[extra] = (a.exefs / extra).read_bytes()[0x40:0x50].hex()
    # npdm facts: the header's plain fields (nso_facts_botw.py's offsets)
    raw = (a.exefs / 'main.npdm').read_bytes()
    flags = struct.unpack_from('<I', raw, 0x18)[0]
    facts = dict(address_space={0: '32-bit', 1: '64-bit old (36-bit)', 2: '32-bit without reserved', 3: '39-bit'}
                 .get((flags >> 1) & 7, '?'),
                 system_resource_size=struct.unpack_from('<I', raw, 0x14)[0],
                 main_thread_priority=raw[0xE], main_thread_core=raw[0xF],
                 main_thread_stack_size=struct.unpack_from('<I', raw, 0x1C)[0],
                 program_id='01007EF00011E000')
    out = dict(title='01007EF00011E000', name='The Legend of Zelda: Breath of the Wild', version='v917504',
               display_version='1.8.2', sdk='20.5.22',
               note='Recorded from the card image 1G+1U+2D (base + 1.8.2 update) by seed_expected_botw.py; the code is'
                    ' this card\'s own build, checked by rewrite_botw.py and merge_botw.sh against itself.',
               program_nca={}, exefs_sha256=exefs_sha256, build_id=build_id, npdm=facts, romfs={},
               rewritten_sha256={}, modules=list(MODULES), image=image)
    if a.base_exefs:
        base = {}
        for p in sorted(a.base_exefs.iterdir()):
            if p.is_file():
                base[p.name] = sha256(p)
        out['base_exefs_sha256'] = base
        print('  base exefs recorded:', ', '.join(base))
    if a.romfs and a.romfs.is_file():
        idx = json.loads(a.romfs.read_text(encoding='utf-8'))
        out['romfs'] = dict(romfs_size=idx.get('romfs_size'), romfs_sha256=idx.get('romfs_sha256'),
                            files=len(idx.get('files') or []))
        print('  romfs recorded from the merge')
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
    print('wrote', a.out)


if __name__ == '__main__':
    main()
