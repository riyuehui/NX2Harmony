"""S1 in the container: this game's shader inventory over the merged RomFS's four legacy Unreal paks.

The host has no unicorn and no capstone, so the walk runs here (nativegames-tools:1). Nothing upstream is modified and
nothing is extracted:

  * the Paks are ranges of romfs.bin opened by lz5_serve.rom_pak and put in shader_split._PAKS, which ue_legacy_shaders
    prefers over opening the path itself;
  * the deduped view and the job split mirror ue_legacy_jobs (patch paks last so they replace the base pak's files, jobs
    of about equal raw size);
  * oodle_ask is answered by Lz5Serve, the game's own LZ5_decompress_safe under unicorn. A stream the decoder refuses is
    (None, False) as upstream expects; a harness fault (heap, unmapped, an import not served) is raised, never hidden.

Each worker builds its own Paks and its own unicorn instance after the fork and dies after one job (maxtasksperchild=1):
RomFSFile holds a real fd whose offset a fork would share, and a unicorn instance keeps about 220 MB that must not
accumulate across jobs.

The keys written are the RUNTIME's 64-hex keys (vk_shader.c: sha256(control[:ctl_key_len] + code[:control+0x704])), not
nxnative's 16-hex skey: the seed's folders are named by what the device asks for. The census checks the two agree.

After the walk the global shader cache is read on its own as gate 2's independent witness, and the control census (gate
5's key rules, gate 6's stage word and headers, gate 8's version) is taken over every unique key.

Writes <out>/shaders.pkl ({key64: (stage, control, code, source)}) and <out>/raw.json (the counts, the refusals, the
witness, the census, the pak facts). dqxis_seed.py reads both and runs the nine gates over them.
"""
import argparse
import collections
import hashlib
import json
import multiprocessing as mp
import os
import pickle
import struct
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument('--prep', default='/prep')
ap.add_argument('--nx', default='/nx')
ap.add_argument('--mn', default='/mn')
ap.add_argument('--out', default='/out')
ap.add_argument('--title', default='01006C300E9F0000')
ap.add_argument('--parts', type=int, default=64)
ap.add_argument('--workers', type=int, default=6)
ap.add_argument('--jobs', type=int, default=0, help='run only the first N jobs (0 = all): a partial run is not a match')
ap.add_argument('--no-witness', action='store_true')
ap.add_argument('--reuse', action='store_true',
                help='re-take the census / facts / witness over the shaders.pkl already in --out, carrying the walk\'s '
                     'counts forward: re-check a corrected gate rule without repeating the walk')
A = ap.parse_args()

sys.path.insert(0, A.mn + '/dqxis')
sys.path.insert(0, A.nx + '/dm/gfx/tools')
os.environ['DM_GAME'] = A.title

ROMFS = A.prep + '/romfs/romfs.bin'
INDEX = A.prep + '/romfs/index.json'
NSO = A.prep + '/update/exefs/main'
D2R = A.mn + '/oot/d2r'
PROFILE = A.nx + '/dm/games/' + A.title
STAGE_WORD = {0: 'vs', 1: 'ps', 2: 'gs', 5: 'cs'}
LONG = {'vs': 'vertex', 'ps': 'pixel', 'gs': 'geometry', 'cs': 'compute', 'hs': 'hull', 'ds': 'domain'}


def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def ctl_key_len(ctl):
    """vk_shader.c ctl_key_len (the runtime's): [0x7cc, 0x880) -> the control's own length, else 0x880"""
    n = u32(ctl, 0x20)
    return n if 0x7cc <= n < 0x880 else 0x880


def runtime_key(ctl, code):
    return hashlib.sha256(ctl[:ctl_key_len(ctl)] + code[:u32(ctl, 0x704)]).hexdigest()


def build_view():
    """The deduped view and the pak ranges, mirroring ue_legacy_jobs. Also the four footers' facts for gate 1."""
    import uepak
    from lz5_serve import rom_pak
    idx = json.loads(open(INDEX, encoding='utf-8').read())
    ents = [f for f in idx['files'] if f['path'].endswith('.pak')]
    ents.sort(key=lambda f: (os.path.basename(f['path']).endswith('_P.pak'), os.path.basename(f['path'])))
    ranges, view, facts = {}, {}, []
    for ent in ents:
        base = os.path.basename(ent['path'])
        vp = '/romfs/' + base                      # the virtual path the Pak is cached under
        ranges[vp] = (ent['offset'], ent['size'])
        pk = rom_pak(uepak, ROMFS, ent['offset'], ent['size'])
        facts.append(dict(pak=base, path=ent['path'], offset=ent['offset'], size=ent['size'], version=pk.version,
                          methods=sorted(pk.methods), mount=pk.mount, files=pk.count,
                          gsc=[n for n in pk.files if 'GlobalShaderCache' in n][:4]))
        print('[pak] %-28s v%d methods=%s mount=%r files=%d'
              % (base, pk.version, sorted(pk.methods), pk.mount, pk.count), flush=True)
        for name in pk.files:
            view[os.path.normpath(pk.mount + name)] = (vp, base, name, pk.entry(name)['raw'])
        pk.f.close()
    return ranges, view, facts


def split_jobs(view, parts):
    step = sum(v[3] for v in view.values()) / parts
    jobs, cur, size = [], collections.defaultdict(list), 0
    for p, r, name, raw in sorted(view.values(), key=lambda x: (x[1], x[2])):
        cur[(p, r)].append(name)
        size += raw
        if size >= step:
            jobs += [(p_, r_, tuple(ns)) for (p_, r_), ns in cur.items()]
            cur, size = collections.defaultdict(list), 0
    jobs += [(p_, r_, tuple(ns)) for (p_, r_), ns in cur.items()]
    return jobs


_SS = None
_SERVE = None
_REFUSED = None


def worker_init(ranges):
    """Per process: its own Paks, its own unicorn decoder, the oodle seam bound to it."""
    global _SS, _SERVE, _REFUSED
    import uepak
    import shader_split as SS
    from lz5_serve import Lz5Serve, rom_pak
    _SS = SS
    for vp, (off, size) in ranges.items():
        SS._PAKS[vp] = rom_pak(uepak, ROMFS, off, size)
    _SERVE = Lz5Serve(NSO, D2R, verbose=False)
    _REFUSED = [0]

    def ask(comp, n):
        try:
            return _SERVE(bytes(comp), n), False
        except RuntimeError as e:
            if str(e).startswith('LZ5_decompress_safe returned'):
                _REFUSED[0] += 1
                return None, False        # the decoder refused this stream; the host goes on
            raise                          # a harness fault says nothing about the stream: red
    SS.oodle_ask = ask


def work(job):
    p, r, names = job
    t = time.time()
    found = []
    lost = _SS.ue_legacy_shaders(p, r, names, found)
    uniq = _SS.uniq_keys(found)            # {skey16: (where, stage, control, code)}; same_shader checked inside
    full = {}
    for k16, (where, st, ctl, code) in uniq.items():
        ctl, code = bytes(ctl), bytes(code)
        full[runtime_key(ctl, code)] = (st, ctl, code, where)
    stages = collections.Counter(st for _, st, _, _ in found)
    return dict(rel=r, pak=p, files=len(names), records=len(found), stages=dict(stages), keys=full,
                lost=lost, refused=_REFUSED[0], s=round(time.time() - t, 1))


def witness():
    """Gate 2: the global shader cache read on its own, decoded with the same decoder, scanned by the same reader."""
    import uepak
    import shader_split as SS
    from lz5_serve import Lz5Serve, rom_pak
    idx = json.loads(open(INDEX, encoding='utf-8').read())
    ents = [f for f in idx['files'] if f['path'].endswith('.pak')]
    ents.sort(key=lambda f: (os.path.basename(f['path']).endswith('_P.pak'), os.path.basename(f['path'])))
    target = None
    for ent in ents:
        pk = rom_pak(uepak, ROMFS, ent['offset'], ent['size'])
        hits = [n for n in pk.files if 'GlobalShaderCache' in n]
        if hits and target is None:
            target = (pk, hits[0], os.path.basename(ent['path']))
        else:
            pk.f.close()
    if target is None:
        return dict(found=False)
    pk, name, base = target
    ent = pk.entry(name)
    serve = Lz5Serve(NSO, D2R, verbose=False)
    refused = []

    def ask(comp, n):
        try:
            return serve(bytes(comp), n), False
        except RuntimeError as e:
            if str(e).startswith('LZ5_decompress_safe returned'):
                refused.append((len(comp), n))
                return None, False
            raise
    SS.oodle_ask = ask
    data = serve.read_file(pk, name)       # a refusal here raises: a real block, not a blind probe
    out = []
    SS.ue_inline_shaders(data, name, out)
    uniq = {}
    for lab, st, ctl, code in out:
        uniq.setdefault(runtime_key(bytes(ctl), bytes(code)), st)
    head = struct.unpack_from('<4sIII', data, 0) if len(data) >= 16 else (b'', 0, 0, 0)
    pk.f.close()
    return dict(found=True, pak=base, name=name, stored=ent['size'], raw=ent['raw'], decoded=len(data),
                size_ok=len(data) == ent['raw'], method=ent['method'], blocks=len(ent['blocks']),
                head=data[:16].hex(), header_magic=head[0].decode('latin1'), header_count=head[1],
                records=len(out), stages=dict(sorted(collections.Counter(r[1] for r in out).items())),
                unique_keys=len(uniq), keys=sorted(uniq), key_stages=uniq, refused=len(refused))


def census(shaders):
    """Gates 5/6/8 over every unique key: the runtime key vs nxnative's skey, the forbidden control-length band, the
    stage word, the code header, the control's NVN version, the code span the request will use."""
    band, kdiff, sdiff, badspan, nomagic, csmagic = [], [], [], [], [], []
    ver, magic, len20, ownlen = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    for k, (st, ctl, code, _src) in shaders.items():
        n = u32(ctl, 0x20)
        len20['%s %#x' % (st, n)] += 1
        ownlen['%s %d' % (st, len(ctl))] += 1
        if 0x760 <= n < 0x7cc:
            band.append(k)
        # nxnative shader_split.ctl_len takes [0x760, 0x880): its skey is the first 16 of this hash
        ln = n if 0x760 <= n < 0x880 else 0x880
        if hashlib.sha256(ctl[:ln] + code).hexdigest()[:16] != k[:16]:
            kdiff.append(k)
        w = STAGE_WORD.get(u32(ctl, 0x714), str(u32(ctl, 0x714)))
        if w != st:
            sdiff.append([k, st, w])
        ver['%d.%d' % (u32(ctl, 4), u32(ctl, 8))] += 1
        magic[code[:4].hex()] += 1
        if st == 'cs':
            if code[:4] in (bytes.fromhex('78563412'), bytes.fromhex('79563412')):
                csmagic.append(k)
        elif code[:4] != bytes.fromhex('78563412'):
            nomagic.append(k)
        c1, ln2 = u32(ctl, 0x700), u32(ctl, 0x704)
        if not (0 <= c1 <= ln2 <= len(code)) or (st != 'cs' and ln2 < 0x30):
            badspan.append([k, st, c1, ln2, len(code)])
    return dict(band=band, skey_differs=kdiff, stage_differs=sdiff, bad_span=badspan,
                graphics_without_header=nomagic, compute_with_header=csmagic,
                versions=dict(sorted(ver.items())), code_magic=dict(sorted(magic.items())),
                ctl20=dict(sorted(len20.items())), ctl_len=dict(sorted(ownlen.items())))


def facts_coverage(shaders):
    """Gate 6's compute part: shader_facts.tsv must cover exactly the compute keys, and its local sizes must be the
    control's (+0x748). Returns the coverage and any disagreement."""
    p = PROFILE + '/shader_facts.tsv'
    if not os.path.isfile(p):
        return dict(present=False)
    rows, local_diff, shared = {}, [], {}
    for line in open(p, encoding='utf-8', errors='replace'):
        if line.startswith('#') or not line.strip():
            continue
        f = line.rstrip('\n').split('\t')
        # two columns: key <TAB> fact JSON ({"local":[x,y,z],"shared":n}); no stage column
        if len(f) < 2 or len(f[0]) != 16:
            continue
        try:
            j = json.loads(f[1])
        except ValueError:
            continue
        rows[f[0]] = j
    cs = {k[:16]: v for k, v in shaders.items() if v[0] == 'cs'}
    missing = sorted(set(cs) - set(rows))
    extra = sorted(set(rows) - set(cs))
    for k16, v in cs.items():
        j = rows.get(k16)
        if not j:
            continue
        ctl = v[1]
        loc = list(struct.unpack_from('<III', ctl, 0x748))
        if j.get('local') and list(j['local']) != loc:
            local_diff.append([k16, j['local'], loc])
        sh = j.get('shared_bytes', j.get('shared'))
        if isinstance(sh, int):
            shared[sh] = shared.get(sh, 0) + 1
    return dict(present=True, rows=len(rows), compute_keys=len(cs), missing=missing, extra=extra,
                local_differs=local_diff, shared_bytes=dict(sorted(shared.items())))


def main():
    t0 = time.time()
    os.makedirs(A.out, exist_ok=True)
    if A.reuse:
        # re-take the census / facts / witness over the walk already on disk: the walk's own counts are carried forward
        # unchanged (they are evidence of that walk, not of this one). Used after a gate's rule is corrected, so an
        # 18-minute walk is not repeated to re-check a parse
        with open(A.out + '/shaders.pkl', 'rb') as f:
            shaders = pickle.load(f)
        old = json.loads(open(A.out + '/raw.json', encoding='utf-8').read())
        records, refused = old['records'], old['refused']
        conflicts, lost = old['conflicts'], old['unreadable']
        stages = collections.Counter(old['records_by_stage'])
        per_job, pakfacts = old['per_job'], old['paks']
        njobs, nf, nview, walk_s, was_full = old['jobs'], old['files'], old['view_paths'], old['seconds'], old['full']
        print('[inv] reuse: %d keys from %s/shaders.pkl (the walk of %d records, %.0f s, %d jobs)'
              % (len(shaders), A.out, records, walk_s, njobs), flush=True)
    else:
        ranges, view, pakfacts = build_view()
        jobs = split_jobs(view, A.parts)
        if A.jobs:
            jobs = jobs[:A.jobs]
        nf = sum(len(j[2]) for j in jobs)
        nview, njobs = len(view), len(jobs)
        print('[inv] view %d paths, %d jobs, %d files this run, %d workers'
              % (len(view), len(jobs), nf, A.workers), flush=True)
        ctx = mp.get_context('fork')
        shaders, conflicts, lost = {}, [], []
        records = refused = 0
        stages = collections.Counter()
        per_job = []
        with ctx.Pool(A.workers, initializer=worker_init, initargs=(ranges,), maxtasksperchild=1) as pool:
            for i, r in enumerate(pool.imap_unordered(work, jobs), 1):
                records += r['records']
                refused += r['refused']
                stages.update(r['stages'])
                if r['lost']:
                    lost.append([r['rel'], r['lost']])
                for k, v in r['keys'].items():
                    if k in shaders:
                        old_e = shaders[k]
                        # `source` is only the first place this job saw the key: not part of the shader's identity
                        if (old_e[0], hashlib.sha256(old_e[1]).digest(), hashlib.sha256(old_e[2]).digest()) != \
                           (v[0], hashlib.sha256(v[1]).digest(), hashlib.sha256(v[2]).digest()):
                            conflicts.append([k, old_e[0], v[0], old_e[3], v[3]])
                    else:
                        shaders[k] = v
                per_job.append({k: r[k] for k in ('rel', 'pak', 'files', 'records', 'stages', 'refused', 's')})
                print('  [%d/%d] %-26s files=%-6d records=%-6d keys=%-6d refused=%-4d %.1f s%s'
                      % (i, len(jobs), r['pak'], r['files'], r['records'], len(r['keys']), r['refused'], r['s'],
                         '  LOST=%s' % (r['lost'],) if r['lost'] else ''), flush=True)
        walk_s, was_full = time.time() - t0, A.jobs == 0
    key_stages = collections.Counter(v[0] for v in shaders.values())
    el = time.time() - t0
    print('\n[inv] records=%d unique_keys=%d refused_streams=%d conflicts=%d unreadable=%d'
          % (records, len(shaders), refused, len(conflicts), len(lost)), flush=True)
    print('[inv] records by stage: %s' % dict(sorted(stages.items())), flush=True)
    print('[inv] keys by stage:    %s' % dict(sorted(key_stages.items())), flush=True)
    print('[inv] %.1f s' % el, flush=True)

    cen = census(shaders)
    print('[ctl] forbidden band %d, skey differs %d, stage differs %d, bad span %d'
          % (len(cen['band']), len(cen['skey_differs']), len(cen['stage_differs']), len(cen['bad_span'])), flush=True)
    print('[ctl] versions %s' % cen['versions'], flush=True)
    print('[ctl] code headers %s' % cen['code_magic'], flush=True)
    cov = facts_coverage(shaders)
    print('[facts] %s' % {k: v for k, v in cov.items() if k not in ('missing', 'extra', 'local_differs')}, flush=True)
    if cov.get('missing') or cov.get('extra') or cov.get('local_differs'):
        print('[facts] missing=%d extra=%d local_differs=%d %s'
              % (len(cov.get('missing') or []), len(cov.get('extra') or []), len(cov.get('local_differs') or []),
                 (cov.get('local_differs') or [])[:4]), flush=True)

    wit = {} if A.no_witness else witness()
    if wit.get('found'):
        inset = sorted(set(wit['keys']) - set(shaders))
        wdiff = sorted(k for k in wit['keys'] if k in shaders and shaders[k][0] != wit['key_stages'][k])
        wit['not_in_inventory'] = inset
        wit['stage_differs'] = wdiff
        print('[gsc] %s records=%d unique=%d header_count=%d size_ok=%s not_in_inventory=%d stage_differs=%d'
              % (wit['name'], wit['records'], wit['unique_keys'], wit['header_count'], wit['size_ok'],
                 len(inset), len(wdiff)), flush=True)

    with open(A.out + '/shaders.pkl', 'wb') as f:
        pickle.dump(shaders, f, protocol=4)
    raw = dict(records=records, unique_keys=len(shaders), refused=refused, conflicts=conflicts[:40],
               conflict_total=len(conflicts), unreadable=lost[:40], unreadable_total=len(lost),
               records_by_stage=dict(sorted(stages.items())), keys_by_stage=dict(sorted(key_stages.items())),
               sorted_keys_sha256=hashlib.sha256(''.join(k + '\n' for k in sorted(shaders)).encode()).hexdigest(),
               control_bytes=sum(len(v[1]) for v in shaders.values()),
               code_bytes=sum(len(v[2]) for v in shaders.values()),
               seconds=round(walk_s, 1), regate_seconds=round(el, 1), jobs=njobs, parts=A.parts, files=nf,
               workers=A.workers, full=was_full, paks=pakfacts, view_paths=nview, census=cen, facts=cov, witness=wit,
               per_job=per_job)
    with open(A.out + '/raw.json', 'w', encoding='utf-8') as f:
        json.dump(raw, f, indent=1)
    print('[out] %s/shaders.pkl (%d keys), %s/raw.json' % (A.out, len(shaders), A.out), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())