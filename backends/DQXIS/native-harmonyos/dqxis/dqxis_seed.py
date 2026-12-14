"""DRAGON QUEST XI S, Switch 1 release 1.0.4 (NVN1, Unreal Engine, title 01006C300E9F0000, v262144): the full shader seed
for the HarmonyOS port, translated on the PC for the default bind state. Forked from UO's native-harmonyos/uo/uo_seed.py
(which follows SW5's sw5_seed.py and Kirby's ksa_seed.py): S3-S9 are that machinery unchanged, S1/S2 are this game's.

The difference that decides S1: this game's shaders are NOT GLSLC outputs in main. They are NVN1 control/code pairs inline
in the files of four legacy Unreal paks inside the merged RomFS (nxnative dm/games/01006C300E9F0000/shader_map.tsv:
38,892 rows, column 5 `UE:<pak>:<file>`). 237,445 records collapse to 38,892 unique shaders -- 4,654 vertex, 33,981 pixel,
234 compute, 23 geometry. The paks' LZ5 streams are decoded by the game's own LZ5_decompress_safe, served on the PC under
unicorn (dqxis/lz5_serve.py) as nxnative shader_split's oodle seam; nothing upstream is modified and nothing is extracted.

  S1/S2 --plan    the inventory over prepared/dqxis/romfs/romfs.bin, run in nativegames-tools:1 (unicorn + capstone are
                  not on the host): the four paks are opened as ranges of romfs.bin by lz5_serve.rom_pak and put in
                  shader_split._PAKS, which ue_legacy_shaders prefers over opening the path itself; the deduped view and
                  the job split mirror ue_legacy_jobs (patch paks last so they replace the base pak's files, jobs of about
                  equal raw size). Each worker builds its own Paks and its own unicorn instance after the fork and dies
                  after one job (maxtasksperchild=1): RomFSFile holds a real fd whose offset a fork would share, and a
                  unicorn instance keeps about 220 MB that must not accumulate. 412,668 view paths, 67 jobs, 6 workers,
                  about 18 minutes. Nine gates, any failure stops the plan:
                    1 main's NSO inflates and its sha256 is recorded (the LZ5 decoder is taken from it), and the merged
                      RomFS's sha256 / index sha256 / file count are recorded (and equal expected-dqxis-v262144.json's
                      romfs block, when that file has one)
                    2 an independent witness: Engine/GlobalShaderCache-GLSL_SWITCH.bin is read on its own (its BMSG header
                      count = its record count), every key it holds is in the inventory, and no stage differs. UO's gate 2
                      compared two readers of one main; here the second reader is a different container of the same keys
                    3 38,892 distinct keys, by stage 4,654 vs / 33,981 ps / 234 cs / 23 gs, 237,445 records, and the sorted
                      keys' sha256 recorded (and equal to the expected file's shaders block, when there): the counts
                      nxnative's shader_map.tsv of the same RomFS records
                    4 decode completeness: no unreadable file, no key whose copies disagree (shader_split.same_shader),
                      and every refused stream is one the blind scan supposed and the decoder then refused -- a real
                      block that failed to decode would have been counted unreadable, so unreadable=0 proves the refusals
                      are all blind-scan guesses
                    5 the key rules: nxnative's skey = the runtime key's first 16 hex digits (the inventory's keys ARE the
                      runtime keys, so this is checked per key), no two keys share a 16-digit prefix, and no control's
                      +0x20 length in [0x760, 0x7cc) (nxnative's PC ctl_len and vk_shader.c's ctl_key_len differ there)
                    6 the stage word (+0x714) = the scanner's stage for every key; a graphics code area starts with the
                      0x12345678 header and a compute one carries no header; shader_facts.tsv covers exactly the compute
                      keys. UO's "no geometry shader" clause is REMOVED: this game has 23 geometry and 234 compute keys
                    7 no reader problems, no refused stream that was not a blind-scan guess, unreadable = 0
                    8 the control sections' NVN version census (all 1.15 here, <= the translator's 1.16): UO compared a
                      GLSLC header against the control, which does not exist in this game
                    9 nxnative's shader_map.tsv: its 38,892 rows' 16-digit keys and stages = ours, its ten packages'
                      indices are exactly 0..n-1 with the stage prefix agreeing. shader_facts.tsv has 234 rows = the
                      compute keys. shader_pairs.tsv is DEGENERATE for this game (all 4,654 vertex rows point at one pixel
                      key) and is not used as an oracle: S7 computes the pairing from the seed itself
                  Then one default request per key, as the runtime writes it (vk_shader.c request_miss: c1 and the code's
                  end at +0x700 / +0x704, graphics code from +0x30, compute code from 0, early fragment tests only for a
                  0x880 control's +0x718 -- none in this game; depth_minus_w true provisionally: the nxnative profile
                  records no depth_mode, so the Mac default near = -w stands until a device run says otherwise), cut into
                  chunks -> <build>/inventory/{inventory.json, keys.tsv, shaders.pkl}, <build>/plan/{plan.json,
                  chunk-NNNN.jsonl}
                  The 23 geometry keys are inventoried and gated but NOT planned: the shared translation chain refuses
                  them (totk-android games/totk/tools/totk_xlate/Service.cs:409 accepts vs/ps/cs only). Supporting them
                  means changing a component UO/SAR/KSA share, which is a separate decision; whether the game ever binds
                  one is a question for device evidence.
  S3 --translate  a fresh volume (dqxis-seed-work); python:3.14 containers each take chunks and run /tools/
                  fill_xlate_nvn1_in_container.py (Kirby's NVN1 fill, unchanged) on <services> shards, one translator each
                  (artifacts/xlate-ohos/totk_xlate, DQXIS_XLATE), with XLATE_ENV -> <build>/main-translate.json, failures.json
                  XLATE_ENV is Kirby's NVN1 one (TOTK_XLATE_SB_ALIGN=256, TOTK_VK_DEPS=queried, TOTK_XLATE_DRAW_PARAMS=1).
                  SW5's two switches (TOTK_XLATE_COMBINED_TEX, TOTK_XLATE_REG_OFFSET) are NOT set: they change what the
                  translator writes for SW5's combined handles, so a seed built with them is not this game's
                  (seed_check_dqxis.py, not written yet, would refuse one).
  S4 --check      capfix, spirv-val in parallel (invalid modules set aside, their rows pruned), the SSA pass, the audits
                  (the capability census against the device's Vulkan profile, ...), as Kirby's -> check.json, audit.json
  S5 --classify   every failed translation and every module spirv-val set aside, by error, into
                  native-harmonyos/dqxis/dqxis262144-xlate-failures.tsv (variant, stage, class, where, the error and its place);
                  a failure no rule classifies fails the step, and so does one only a fallback class matches unless
                  native-harmonyos/dqxis/dqxis262144-xlate-signoff.tsv signs it off (the classes name a failure, they do not pass
                  it)
  S6b --attrint   integer vertex inputs (Kirby's a1f755d): every default vertex module's inputs whose bits it uses as an
                  integer (all locations) -> <build>/attrint-locations.tsv; each such key gets one variant with all those
                  inputs uint -> native-harmonyos/dqxis/dqxis262144-variants.tsv. (SW5's --texbuf has no counterpart here: it is
                  KTGL's combined-handle buffer-texture slots 16-21, not Unreal's; the variants list starts
                  empty, its header explains what a later rule or a device fill adds.)
     --variants TSV  the listed variants through the same workers, spirv-val and SSA, the runtime's choice checked offline
  S7 --pairs      the single-stage pairing count: each default pixel shader's input locations against the output locations
                  of the default vertex shaders -> <build>/pairs.json
  S9 --pack [--export]  pack_shader_seed.py from the volume -> <build>/shaders/dqxis262144/{seed.vkpack, sb-align.txt},
                  <build>/seed-report.json; --export also <build>/loose-dqxis262144.tar
  --fork BUILD    (before E3) BUILD's seed, its volume and its pack copied to a new --volume and this DQXIS_SEED_BUILD
  E3 --fill DIR   the device's shader requests into the volume's seed (Kirby's, journaled, rolled back on failure), refused
                  unless the volume, translator, XLATE_ENV and fill script are the seed's, and for a request whose
                  depth_minus_w is not the seed's (this game's is true: near = -w)

Heavy stages wait first while KSA_YIELD_FILE exists (ksa/heavy_gate.ps1), and look again before each later stage.

Parallelism (never fixed): as Kirby's (a probe container's CPUs, MemAvailable, load; docker stats of the containers not ours;
the PC's own load), then only DQXIS_SEED_SHARE of it (default 0.5: the machine is shared with other work): busy =
max(ceil(load1), others' CPUs, ceil(cpus * PC load)); free = max(4, min(cpus - busy, cpus * share)); budget =
min(MemAvailable - 2048 MiB, MemAvailable * share); translators T = max(4, min(free, budget // 300)); containers = max(1, T // 4)
with 4 translators each; spirv-val / SSA / audit processes = max(2, min(free, budget // 200)). S1 is not allocated this
way: it is one container of DQXIS_INV_WORKERS workers (default 6) over DQXIS_INV_PARTS jobs (default 64), capped at
DQXIS_INV_MIB (default 12288), because a unicorn instance keeps about 220 MB and each worker dies after one job.
--containers / --services / --jobs (or DQXIS_SEED_CONTAINERS / _SERVICES / _JOBS) replace the probe for S3-S9.

usage (from the DQXIS backend root, the host's Python 3.12; -B: nothing may write __pycache__ into the totk-android
checkout or nxnative). S1 needs no host lz4/unicorn/capstone: it runs in nativegames-tools:1.
  python -B native-harmonyos/dqxis/dqxis_seed.py --all [--clean]     (S1-S9: attrint variants, the export)
  python -B native-harmonyos/dqxis/dqxis_seed.py --plan | --translate | --collect | --check | --audit | --classify | --attrint |
                                             --variants TSV | --pairs | --pack [--export]
  python -B native-harmonyos/dqxis/dqxis_seed.py --restore
  python -B native-harmonyos/dqxis/dqxis_seed.py --fork <built seed's build> --volume dqxis-seed-<new> [--fill DIR]
  options: --sample N (N shaders of each stage: a trial), --no-export (--all without the loose tar), --volume NAME (default
           DQXIS_SEED_VOLUME, else the one <build>/seed-report.json names for --fill / --restore, else dqxis-seed-work), --clean,
           --resume, --dry-run, --containers/--services/--jobs N, --inv-jobs N (walk only the first N jobs: a partial
           inventory, gate 3 then fails on the counts -- a smoke test of the machinery, not a match)
  DQXIS_PREP (default prepared/dqxis of this tree), DQXIS_MAIN (default <prep>/update/exefs/main: the LZ5 decoder's image),
  DQXIS_ROMFS / DQXIS_ROMFS_INDEX (default <prep>/romfs/romfs.bin and index.json), DQXIS_SEED_BUILD (default
  <prep>/seed-build), DQXIS_SPLIT (default the nxnative game profile: its shader_map.tsv's 38,892 keys/stages),
  DQXIS_INV_PARTS / DQXIS_INV_WORKERS / DQXIS_INV_MIB (64 / 6 / 12288), DQXIS_EXPECTED (default
  assets/expected-dqxis-v262144.json; gates that need it skip it while it is missing), NXNATIVE (default nxnative beside this
  project), DQXIS_XLATE (default artifacts/xlate-ohos/totk_xlate), DQXIS_XLATE_SHA256 (pin the translator when one is chosen:
  without it the report records the sha256 and seed_check_dqxis.py only reports it), DQXIS_SPIRV_CROSS (default
  <build>/spirv-cross/spirv-cross), DQXIS_VK_PROFILE (the device's Vulkan profile for the capability census; default
  artifacts/runs/vk-profile.json, the device part of the census skipped when missing), DQXIS_DEPTH_MINUS_W (default 1: near =
  -w), DQXIS_SEED_SHARE (0.5), DQXIS_DOCKER_STAGE (optional, a fallback for when Docker Desktop stops sharing a drive: the
  containers' read-only folders are copied to a folder on a drive it still shares and mounted from there; the build must be
  on that drive), DQXIS_VARIANTS, DQXIS_FAILURES_TSV, DQXIS_SIGNOFF (other copies of the three lists: the variants list S6b /
  --all rewrite and translate and --fill adds to, the failures list S5 writes, and the sign-off list S5 reads; a build that
  must leave the project as it is gives copies, as NX2Harmony does; seed_check_dqxis.py reads the same variant and failure
  names).
Everything it writes is game-derived and stays under prepared/ and the Docker volume (ignored by git), except the two lists
this file writes in this folder (dqxis262144-variants.tsv, dqxis262144-xlate-failures.tsv: keys, answers, error classes and
places) and the sign-off list it reads (dqxis262144-xlate-signoff.tsv)."""
import sys
sys.dont_write_bytecode = True   # nxnative is imported from its own checkout (read-only for this project)
import argparse, hashlib, json, math, os, pickle, re, shutil, struct, subprocess, threading, time   # noqa: E402
from collections import Counter, defaultdict   # noqa: E402
from pathlib import Path   # noqa: E402

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[1]
MN = HERE.parent
sys.path.insert(0, str(MN))
from ohos_env import UPSTREAM, docker_path   # noqa: E402  (also loads local.ohos.ps1: KSA_YIELD_FILE)
sys.path.insert(0, str(UPSTREAM / 'games' / 'totk' / 'scripts'))
import prepare_shader_seed as pss   # noqa: E402  (suffix, the runtime's default variant)

VERSION = 'dqxis262144'          # also the runtime's shader seed folder (totk_napi.c GAME_DIR)
GAME_DIR = 'dqxis262144'
TITLE = '01006C300E9F0000'
PREP = Path(os.environ['DQXIS_PREP']) if os.environ.get('DQXIS_PREP') else PORT / 'prepared' / 'dqxis'
# the 1.0.4 update ExeFS main: not a shader container here (this game's shaders are in the RomFS paks) but the image the
# PC-side LZ5 decoder is taken from -- lz5_serve.py hooks its LZ5_decompress_safe and runs it under unicorn
MAIN_NSO = Path(os.environ['DQXIS_MAIN']) if os.environ.get('DQXIS_MAIN') else PREP / 'update' / 'exefs' / 'main'
# the merged RomFS the four legacy Unreal paks are ranges of, and the index merge_xci_dqxis.py wrote beside it
ROMFS = Path(os.environ['DQXIS_ROMFS']) if os.environ.get('DQXIS_ROMFS') else PREP / 'romfs' / 'romfs.bin'
ROMFS_INDEX = Path(os.environ['DQXIS_ROMFS_INDEX']) if os.environ.get('DQXIS_ROMFS_INDEX') else PREP / 'romfs' / 'index.json'
NXNATIVE = Path(os.environ.get('NXNATIVE') or PORT.parent / 'nxnative')   # NX2Harmony sets it; else nxnative beside this project
PROFILE = NXNATIVE / 'dm' / 'games' / TITLE
# nxnative's tables of the same RomFS (shader_map.tsv: 38,892 rows; shader_facts.tsv: 234 compute rows). They live in the
# game profile, not in a prepared split: this game has no GLSLC split to make
SPLIT = Path(os.environ['DQXIS_SPLIT']).resolve() if os.environ.get('DQXIS_SPLIT') else PROFILE
BUILD = Path(os.environ['DQXIS_SEED_BUILD']).resolve() if os.environ.get('DQXIS_SEED_BUILD') else PREP / 'seed-build'
EXPECTED = Path(os.environ['DQXIS_EXPECTED']) if os.environ.get('DQXIS_EXPECTED') else PORT / 'assets' / 'expected-dqxis-v262144.json'
# Kirby's/Z-A's NVN1 translator build (artifacts/xlate-ohos/totk_xlate): DQXIS_XLATE_SHA256 pins one when it is chosen; with
# the environment setting the translator the pin is not checked (a trial build)
XLATE = Path(os.environ['DQXIS_XLATE']) if os.environ.get('DQXIS_XLATE') else PORT / 'artifacts' / 'xlate-ohos' / 'totk_xlate'
XLATE_SHA256 = os.environ.get('DQXIS_XLATE_SHA256') or ''
SPIRV_CROSS = Path(os.environ['DQXIS_SPIRV_CROSS']) if os.environ.get('DQXIS_SPIRV_CROSS') else BUILD / 'spirv-cross' / 'spirv-cross'
# the device's Vulkan profile (a vk-profile-<time>.json the port's device runs wrote); without one the census's device part
# is skipped (audit: census_skipped), the capabilities it does not know still fail it
VK_PROFILE = Path(os.environ.get('DQXIS_VK_PROFILE') or PORT / 'artifacts' / 'runs' / 'vk-profile.json')
# nvnDeviceSetDepthMode: the nxnative profile records no depth_mode key, so the Mac default stands: NEAR_IS_ZERO false, near
# = -w. The seed is translated with depth_minus_w true; E3 refuses a request that says otherwise (the whole seed would have
# to be translated again with DQXIS_DEPTH_MINUS_W=0)
DEPTH_MINUS_W = os.environ.get('DQXIS_DEPTH_MINUS_W', '1') != '0'
ANSWERS = dict(attr={}, fout={}, img={}, tex={})
SUFFIX = pss.suffix(ANSWERS)   # b7530f698e76, the runtime's default variant
IMAGE, TOOLS = 'python:3.14', 'nativegames-tools:1'   # TOOLS: spirv-val, spirv-opt
VSEED = f'/work/seed/{VERSION}'
CHUNK_UNITS = 8
SERVICE_MIB, TOOL_MIB, RESERVE_MIB = 300, 200, 2048
SHARE = float(os.environ.get('DQXIS_SEED_SHARE') or 0.5)
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', PYTHONDONTWRITEBYTECODE='1')
# Kirby's NVN1 fill (native-harmonyos/tools, mounted at /tools): the SW5 copy added a count of the translator's notes for
# SW5's combined-handle gate; this game needs no such count, so the NVN1 fill runs unchanged
FILL = 'fill_xlate_nvn1_in_container.py'
FILL_PATH = MN / 'tools' / FILL
# Kirby's XLATE_ENV for NVN1 (design 7.4): the storage-buffer alignment (sb-align.txt), texture dependencies only the
# queried slots, the draw parameters. No SW5 switches and no NVN2 pools.
XLATE_ENV = dict(TOTK_XLATE_SB_ALIGN='256', TOTK_VK_DEPS='queried', TOTK_XLATE_DRAW_PARAMS='1')
# the tracked lists, or copies (DQXIS_VARIANTS, DQXIS_FAILURES_TSV) that --all / --attrint / --classify / --fill write instead
FILL_VARIANTS = Path(os.environ['DQXIS_VARIANTS']).resolve() if os.environ.get('DQXIS_VARIANTS') else HERE / f'{VERSION}-variants.tsv'
FAILURES_TSV = (Path(os.environ['DQXIS_FAILURES_TSV']).resolve() if os.environ.get('DQXIS_FAILURES_TSV')
                else HERE / f'{VERSION}-xlate-failures.tsv')
SIGNOFF_TSV = Path(os.environ['DQXIS_SIGNOFF']).resolve() if os.environ.get('DQXIS_SIGNOFF') else HERE / f'{VERSION}-xlate-signoff.tsv'
# the inventory's expected shape: nxnative's shader_map.tsv of the same merged RomFS (38,892 keys, 237,445 records).
# The 23 geometry keys are counted and gated but not planned: the shared chain refuses them (Service.cs:409)
EXPECTED_KEYS, EXPECTED_BY_STAGE, EXPECTED_OUTPUTS = 38892, dict(vs=4654, ps=33981, cs=234, gs=23), 237445
PLANNED_STAGES = ('vs', 'ps', 'cs')
GPU_CODE_MAX = (1, 16)
# S1 runs in a container (the host has no unicorn/capstone): the pak walk, its job count and its workers. Each worker dies
# after one job so a unicorn instance's ~220 MB cannot accumulate; 6 workers peaked at 3.93 GiB of the 12 GiB limit
INV_PARTS = int(os.environ.get('DQXIS_INV_PARTS') or 64)
INV_WORKERS = int(os.environ.get('DQXIS_INV_WORKERS') or 6)
INV_MIB = int(os.environ.get('DQXIS_INV_MIB') or 12288)


def say(*a):
    print(time.strftime('[%H:%M:%S]'), *a, flush=True)


def sha256(p):
    if not Path(p).is_file():
        return None
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def u32(d, o):
    return struct.unpack_from('<I', d, o)[0]


def wait_heavy(what):
    flag = os.environ.get('KSA_YIELD_FILE')
    if not flag:
        return
    t0, said = time.monotonic(), False
    while Path(flag).exists():
        if not said:
            say(f'{what}: waiting, the other project is benchmarking ({flag} exists)'); said = True
        time.sleep(15)
    if said:
        log_event('yield', dict(stage=what, seconds=round(time.monotonic() - t0)))


def below_normal():
    if os.name == 'nt':
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
        except (OSError, AttributeError):
            pass


# ---------------------------------------------------------------- S1: shared definitions

CTL_MAGIC, GFX_MAGIC, CS_MAGIC = bytes.fromhex('34127698'), bytes.fromhex('78563412'), bytes.fromhex('79563412')
STAGE_WORD = {0: 'vs', 1: 'ps', 2: 'gs', 5: 'cs'}   # the control section's stage (+0x714), vk_shader.c ctl_nvn_stage
MAP_STAGE = {'vertex': 'vs', 'pixel': 'ps', 'compute': 'cs', 'hull': 'hs', 'domain': 'ds', 'geometry': 'gs'}


def ctl_key_len(ctl):
    """vk_shader.c ctl_key_len: the control's own length (+0x20) when it is in [0x7cc, 0x880), else 0x880. nxnative's
    shader_split.ctl_len takes [0x760, 0x880): the two differ in [0x760, 0x7cc) and gate 5 refuses a control there"""
    n = u32(ctl, 0x20)
    return n if 0x7cc <= n < 0x880 else 0x880


def runtime_key(ctl, code):
    """vk_shader.c: sha256(control[0:ctl_key_len] + code[0:control + 0x704])"""
    return hashlib.sha256(ctl[:ctl_key_len(ctl)] + code[:u32(ctl, 0x704)]).hexdigest()


def keys_sha(keys):
    """the sorted keys one a line ('\\n'-joined and ended), sha256 (review p0-shaders.md 3, keyhash.py)"""
    return hashlib.sha256(''.join(k + '\n' for k in sorted(keys)).encode()).hexdigest()


def expected_shaders():
    try:
        return json.loads(EXPECTED.read_text(encoding='utf-8')).get('shaders') or {}
    except (OSError, ValueError):
        return {}


def expected_romfs():
    try:
        return json.loads(EXPECTED.read_text(encoding='utf-8')).get('romfs') or {}
    except (OSError, ValueError):
        return {}


def read_oracle():
    """nxnative's shader_map.tsv of the same merged RomFS: ({16-hex key: stage}, rows, {package: [(index, stage)]}).
    Two comment lines, a header, then one row per unique key: package / index / stage / dm_ctl_sha16 / source. The package
    column names the archive a key was first seen in, so the ten packages' indices must be exactly 0..n-1 (gate 9).
    -> (dict, rows, packages) or (None, 0, {})"""
    p = SPLIT / 'shader_map.tsv'
    if not p.is_file():
        return None, 0, {}
    out, rows, pkgs = {}, 0, defaultdict(list)
    for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
        if line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) >= 5 and re.fullmatch(r'[0-9a-f]{16}', f[3] or '') and f[1].isdigit():
            rows += 1
            st = MAP_STAGE.get(f[2], f[2])
            out[f[3]] = st
            pkgs[f[0]].append((int(f[1]), st))
    return out, rows, dict(pkgs)


def oracle_packages_ok(pkgs):
    """each package's indices are exactly 0..n-1 and its rows' stages agree with the package's name prefix"""
    bad = []
    for name, rows in sorted(pkgs.items()):
        idx = sorted(i for i, _ in rows)
        if idx != list(range(len(rows))):
            bad.append([name, 'indices not 0..n-1', len(rows), idx[:4], idx[-4:]])
        pref = name.split('_')[0]
        wrong = sorted({st for _, st in rows if st != pref})
        if wrong:
            bad.append([name, 'stage differs from the package prefix', wrong])
    return bad


# ---------------------------------------------------------------- S1: the gates


def gates(d, exp, sample=False):
    """the nine gates over the pak inventory (d: raw.json's fields plus shaders, oracle, romfs, main_sha) -> (passed,
    {gate: bool}, {gate: values}, by_stage). Every gate is independent of the others' values, so a break shows in its own
    gate. The definitions are this game's, not UO's: there is no GLSLC here, so gates 2/4/6/8 are redefined (module
    docstring). A partial walk (--inv-jobs) is not a match: gate 3 then fails on the counts, as it should"""
    sh = d['shaders']
    keys, cen, cov = set(sh), d['census'], d['facts']
    by_stage = dict(sorted(Counter(v[0] for v in sh.values()).items()))
    ex_, g = {}, {}
    # 1 the sources: main (the image the PC-side LZ5 decoder is taken from) and the merged RomFS the paks are ranges of
    r, rexp = d['romfs'], d['romfs_expected']
    g['1_sources'] = (bool(d['main_sha']) and r['bytes'] > 0 and len(d['paks']) == 4
                      and all(p['version'] == 4 for p in d['paks'])
                      and (not rexp.get('sha256') or rexp['sha256'] == r['sha256'])
                      and (not rexp.get('index_sha256') or rexp['index_sha256'] == r['index_sha256'])
                      and (not rexp.get('files') or rexp['files'] == r['files']))
    ex_['1_sources'] = dict(main=str(MAIN_NSO), main_sha256=d['main_sha'], romfs=r, romfs_expected=rexp or None,
                            paks=d['paks'], view_paths=d['view_paths'])
    # 2 an independent witness: the global shader cache, read on its own (UO compared two readers of one main)
    w = d['witness']
    g['2_witness'] = (bool(w.get('found')) and w['size_ok'] and w['header_count'] == w['records']
                      and not w['not_in_inventory'] and not w['stage_differs'])
    ex_['2_witness'] = {k: v for k, v in w.items() if k not in ('keys', 'key_stages')}
    # 3 the counts nxnative's map of the same RomFS records
    ksha = d['sorted_keys_sha256']
    psha = keys_sha({k[:16] for k in keys})
    g['3_expected'] = (len(keys) == EXPECTED_KEYS and by_stage == EXPECTED_BY_STAGE and d['records'] == EXPECTED_OUTPUTS
                       and (not exp or (len(keys) == exp.get('keys') and by_stage == exp.get('by_stage')
                                        and ksha == exp.get('sorted_keys_sha256') and d['records'] == exp.get('records')
                                        and (not exp.get('sorted_prefix16_sha256')
                                             or psha == exp['sorted_prefix16_sha256']))))
    ex_['3_expected'] = dict(keys=len(keys), by_stage=by_stage, records=d['records'], sorted_keys_sha256=ksha,
                             sorted_prefix16_sha256=psha, full=d['full'],
                             recorded=dict(keys=EXPECTED_KEYS, by_stage=EXPECTED_BY_STAGE, records=EXPECTED_OUTPUTS),
                             expected={k: exp.get(k) for k in ('keys', 'by_stage', 'sorted_keys_sha256',
                                                             'sorted_prefix16_sha256', 'records')} if exp else None)
    # 4 decode completeness. Every refusal is a blind-scan guess, and that is proved rather than assumed:
    # ue_inline_shaders.take() calls check() on each record and a real LZ5 block failure raises through oodle_red -- both
    # are counted unreadable by ue_packages, so unreadable=0 leaves only oodle_supposed()'s blind scan as the source
    g['4_decode'] = d['unreadable_total'] == 0 and not cen['bad_span'] and d['records'] > 0
    ex_['4_decode'] = dict(records=d['records'], unique_keys=len(keys), unreadable=d['unreadable_total'],
                           refused_streams=d['refused'], bad_span=len(cen['bad_span']), bad_span_examples=cen['bad_span'][:8],
                           refusal_attribution='blind scan only (see the comment above)',
                           control_bytes=d['control_bytes'], code_bytes=d['code_bytes'])
    # 5 the key rules: the inventory's keys ARE the runtime's, so nxnative's skey must be their first 16 hex digits
    pre = defaultdict(set)
    for k in keys:
        pre[k[:16]].add(k)
    coll = sorted(p for p, v in pre.items() if len(v) > 1)
    g['5_key_rules'] = not cen['skey_differs'] and not coll and not cen['band']
    ex_['5_key_rules'] = dict(skey_differs=len(cen['skey_differs']), examples=cen['skey_differs'][:8],
                              prefix_collisions=len(coll), collision_examples=coll[:8],
                              control_len_760_7cc=len(cen['band']), band_examples=cen['band'][:8],
                              control_len=cen['ctl20'], control_own_len=cen['ctl_len'])
    # 6 stage and headers. UO's "no geometry shader" clause is REMOVED: this game has 23 gs and 234 cs keys, and
    # shader_facts.tsv must cover exactly the compute keys with the control's own thread group size
    g['6_stage'] = (not cen['stage_differs'] and not cen['graphics_without_header'] and not cen['compute_with_header']
                    and bool(cov.get('present')) and not cov.get('missing') and not cov.get('extra')
                    and not cov.get('local_differs'))
    ex_['6_stage'] = dict(stage_differs=len(cen['stage_differs']), examples=cen['stage_differs'][:8],
                          graphics_without_header=len(cen['graphics_without_header']),
                          compute_with_header=len(cen['compute_with_header']), code_magic=cen['code_magic'],
                          geometry=by_stage.get('gs', 0), compute=by_stage.get('cs', 0),
                          facts={k: v for k, v in cov.items() if k != 'shared_bytes'},
                          shared_bytes=cov.get('shared_bytes'))
    # 7 no reader problems: no file it could not read, no key whose copies disagree, no refusal in the witness itself
    g['7_unreadable'] = (d['unreadable_total'] == 0 and d['conflict_total'] == 0
                         and (not w.get('found') or w['refused'] == 0))
    ex_['7_unreadable'] = dict(unreadable=d['unreadable_total'], conflicts=d['conflict_total'],
                               witness_refused=w.get('refused'), examples=d['unreadable'][:20],
                               conflict_examples=d['conflicts'][:8])
    # 8 the control sections' NVN version (this game has no GLSLC header to compare against)
    ver = Counter(cen['versions'])
    top = max((tuple(map(int, v.split('.'))) for v in ver), default=(0, 0))
    g['8_gpu_code'] = (top <= GPU_CODE_MAX and (not exp.get('gpu_code_versions') or sample
                                               or dict(sorted(ver.items())) == exp['gpu_code_versions'].get('controls')))
    ex_['8_gpu_code'] = dict(controls=dict(sorted(ver.items())), newest=f'{top[0]}.{top[1]}', max=list(GPU_CODE_MAX),
                             expected=exp.get('gpu_code_versions'),
                             note='the census is over the NVN1 control sections (+0x4 / +0x8), not a GLSLC header')
    # 9 nxnative's map: keys, stages, and the ten packages' index integrity
    smap, rows, pkgs = d['oracle'], d['oracle_rows'], d['oracle_pkgs']
    ours = {k[:16]: sh[k][0] for k in keys}
    missing = sorted(set(smap or {}) - set(ours))
    extra = sorted(set(ours) - set(smap or {}))
    stage_diff = sorted(p for p in set(ours) & set(smap or {}) if ours[p] != smap[p])
    pbad = oracle_packages_ok(pkgs)
    g['9_oracle'] = (smap is None or (rows == EXPECTED_KEYS and not missing and not extra and not stage_diff and not pbad))
    ex_['9_oracle'] = dict(oracle=str(SPLIT / 'shader_map.tsv') if smap is not None else None, rows=rows,
                           expected_rows=EXPECTED_KEYS, missing_from_inventory=len(missing), not_in_oracle=len(extra),
                           stage_differs=len(stage_diff), packages=len(pkgs), package_problems=pbad,
                           examples=dict(missing=missing[:8], not_in_oracle=extra[:8], stage_differs=stage_diff[:8]),
                           facts=str(SPLIT / 'shader_facts.tsv'),
                           pairs_note='shader_pairs.tsv is degenerate here (every vertex row points at one pixel key) and '
                                      'is not used as an oracle; S7 computes the pairing from the seed itself')
    passed = all(g.values())
    return passed, g, ex_, by_stage


def inventory(a):
    """S1: the pak walk in a container (the host has no unicorn/capstone), then the nine gates over what it wrote
    -> ({key64: (stage, control, code, source)}, record)"""
    t0 = time.monotonic()
    below_normal()
    for p, what in ((ROMFS, 'the merged RomFS'), (ROMFS_INDEX, 'the RomFS index'), (MAIN_NSO, 'main (the LZ5 decoder)')):
        if not p.is_file():
            sys.exit(f'{what} missing: {p}')
    inv = BUILD / 'inventory'
    inv.mkdir(parents=True, exist_ok=True)
    say(f'inventory: {ROMFS.stat().st_size / 2**30:.2f} GiB RomFS, four paks, {INV_PARTS} jobs / {INV_WORKERS} workers in '
        f'{TOOLS} (the game\'s own LZ5_decompress_safe under unicorn)')
    # the RomFS is mounted by its own path, never through src(): 14.8 GiB must not be copied to a staging drive
    mounts = [(PREP, '/prep', True), (src(NXNATIVE), '/nx', True), (src(MN), '/mn', True), (inv, '/out', False)]
    cmd = ['python3', '/mn/dqxis/dqxis_inventory_in_container.py', '--parts', str(INV_PARTS),
           '--workers', str(INV_WORKERS), '--title', TITLE]
    if getattr(a, 'inv_jobs', 0):
        cmd += ['--jobs', str(a.inv_jobs)]
    if getattr(a, 'inv_reuse', False):
        cmd += ['--reuse']
    rc, tail = run_container(a, f'{run_name(a)}-inv', mounts, {}, TOOLS, cmd, memory=INV_MIB, stage='inventory')
    if a.dry_run:
        return {}, dict(seconds=0, keys=0, records=0, by_stage={}, gates={}, gates_pass=False, gate_values={},
                        geometry=dict(keys=[]), main={}, oracle={})
    if rc:
        sys.exit(f'the inventory container failed ({rc}): {tail[-3:]}')
    raw = json.loads((inv / 'raw.json').read_text(encoding='utf-8'))
    with open(inv / 'shaders.pkl', 'rb') as f:
        shaders = pickle.load(f)
    say(f'inventory: {raw["records"]} records, {len(shaders)} keys {dict(sorted(Counter(v[0] for v in shaders.values()).items()))}, '
        f'{raw["refused"]} refused streams, {raw["unreadable_total"]} unreadable, {raw["conflict_total"]} conflicts '
        f'in {raw["seconds"]:.0f} s')
    idx = json.loads(ROMFS_INDEX.read_text(encoding='utf-8'))
    say('hashing the merged RomFS and main for gate 1 (14.8 GiB: about a minute)')
    romfs = dict(path=str(ROMFS), bytes=ROMFS.stat().st_size, sha256=sha256(ROMFS),
                 index_sha256=sha256(ROMFS_INDEX), files=len(idx['files']))
    main_sha = sha256(MAIN_NSO)
    smap, rows, pkgs = read_oracle()
    d = dict(raw, shaders=shaders, oracle=smap, oracle_rows=rows, oracle_pkgs=pkgs,
             romfs=romfs, romfs_expected=expected_romfs(), main_sha=main_sha)
    passed, g, ex_, by_stage = gates(d, expected_shaders(), a.sample)
    secs = time.monotonic() - t0
    geo = sorted(k for k in shaders if shaders[k][0] == 'gs')
    rec = dict(version=VERSION, game_dir=GAME_DIR, title=TITLE, seconds=round(secs, 1),
               procs=INV_WORKERS, units=raw['jobs'], sample=a.sample, full=raw['full'],
               romfs=romfs, main=dict(path=str(MAIN_NSO), sha256=main_sha),
               paks=raw['paks'], view_paths=raw['view_paths'],
               records=raw['records'], keys=len(shaders), by_stage=by_stage,
               records_by_stage=raw['records_by_stage'], duplicates=raw['records'] - len(shaders),
               refused=raw['refused'], unreadable=raw['unreadable_total'], conflicts=raw['conflict_total'],
               sorted_keys_sha256=raw['sorted_keys_sha256'],
               control_bytes=raw['control_bytes'], code_bytes=raw['code_bytes'],
               oracle=dict(tables=str(SPLIT), shader_map=str(SPLIT / 'shader_map.tsv'),
                           shader_map_sha256=sha256(SPLIT / 'shader_map.tsv'), rows=rows, expected_rows=EXPECTED_KEYS,
                           packages=len(pkgs), facts_sha256=sha256(SPLIT / 'shader_facts.tsv'),
                           facts_rows=raw['facts'].get('rows')),
               nxnative=dict(head=git_head(NXNATIVE),
                             shader_split_sha256=sha256(NXNATIVE / 'dm' / 'gfx' / 'tools' / 'shader_split.py'),
                             profile=str(PROFILE), dirty=git_dirty(NXNATIVE)),
               geometry=dict(count=len(geo), keys=geo, planned=False,
                             why='the shared translation chain accepts vs/ps/cs only (totk_xlate Service.cs:409); '
                                 'supporting geometry means changing a component UO/SAR/KSA share'),
               compute=dict(count=by_stage.get('cs', 0), shared_bytes=raw['facts'].get('shared_bytes') or {}),
               witness={k: v for k, v in raw['witness'].items() if k not in ('keys', 'key_stages')},
               census=raw['census'], gates=g, gates_pass=passed, gate_values=ex_)
    return shaders, rec


def request(key, stage, control, code):
    """vk_shader.c request_miss for an NVN1 control (the runtime's request, so a device fill and the seed agree): c1 and
    the code's end at +0x700 / +0x704, graphics code from +0x30, early fragment tests only where ctl_key_len is 0x880 and
    +0x718 is set (vk_earlyz.h), compute's thread group at +0x748, depth_minus_w the seed's (true: near = -w)"""
    c1, length = struct.unpack_from('<II', control, 0x700)
    rq = dict(variant=f'{key}-{SUFFIX}', stage=stage, depth_minus_w=DEPTH_MINUS_W,
              early_fragment_tests=stage == 'ps' and ctl_key_len(control) == 0x880 and bool(control[0x718]),
              c1=code[c1:length].hex(), code_hex=code[0 if stage == 'cs' else 0x30:length].hex(), **ANSWERS)
    if stage == 'cs':
        rq['local'] = list(struct.unpack_from('<III', control, 0x748))
    return rq


def plan(a):
    """S1 + S2: the inventory and its gates, then the default requests in chunks"""
    wait_heavy('inventory')
    shaders, rec = inventory(a)
    inv = BUILD / 'inventory'
    inv.mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        return 0
    say(f'inventory in {rec["seconds"]:.0f} s: {rec["records"]} records, {rec["keys"]} keys {rec["by_stage"]} '
        f'({rec["duplicates"]} repeats); {rec["refused"]} refused streams, {rec["unreadable"]} unreadable, '
        f'{rec["conflicts"]} conflicts')
    for k, v in rec['gates'].items():
        say(f'  gate {k}: {"pass" if v else "FAIL"}')
    (inv / 'inventory.json').write_text(json.dumps(rec, indent=1))
    with open(inv / 'keys.tsv', 'w', encoding='utf-8', newline='\n') as f:
        f.write('# key\tstage\tcontrol_key_len\tcode_len\tsource (the first place the walk saw it)\n')
        for k in sorted(shaders):
            stage, control, code, where = shaders[k]
            f.write(f'{k}\t{stage}\t{ctl_key_len(control):#x}\t{len(code)}\t{where}\n')
    log_event('inventory', dict(seconds=rec['seconds'], keys=rec['keys'], records=rec['records'],
                                gates=rec['gates'], gates_pass=rec['gates_pass']))
    if not rec['gates_pass']:
        say(f'the inventory fails its gates: no plan (see {inv / "inventory.json"})'); return 1
    # the 23 geometry keys are inventoried and gated but not planned: the shared chain refuses them (Service.cs:409)
    todo = sorted((k, v) for k, v in shaders.items() if v[0] in PLANNED_STAGES)
    if a.sample:
        per = Counter(); keep = []
        for k, v in todo:
            if per[v[0]] < a.sample:
                per[v[0]] += 1; keep.append((k, v))
        todo = keep
    s = write_plan(BUILD / 'plan', 'main', ((k, v[0], v[1], v[2]) for k, v in todo),
                   dict(inventory_keys=len(shaders), sample=a.sample, by_stage=rec['by_stage'],
                        geometry_not_planned=rec['geometry']['keys'], geometry_why=rec['geometry']['why'],
                        depth_minus_w=DEPTH_MINUS_W, xlate_sha256=sha256(XLATE), spirv_cross_sha256=sha256(SPIRV_CROSS)))
    say(f'plan: {s["requests"]} requests in {s["chunks"]} chunks, {sum(p.stat().st_size for p in (BUILD / "plan").glob("chunk-*.jsonl")) / 2**20:.0f} MiB')
    log_event('plan', dict(requests=s['requests'], chunks=s['chunks']))
    return 0


def chunk_keys(weight, units):
    """ksa_seed.py's: heaviest keys first, chunk sizes falling from 1/(2*units) of the work to a floor of 1/(12*units)"""
    order = sorted(weight, key=lambda k: (-weight[k], k))
    total = sum(weight.values()); floor = max(1, total // (12 * units))
    out, cur, size, remaining = [], [], 0, total
    target = max(floor, remaining // (2 * units))
    for key in order:
        cur.append(key); size += weight[key]
        if size >= target:
            out.append(cur); remaining -= size
            cur, size = [], 0
            target = max(floor, remaining // (2 * units))
    if cur:
        out.append(cur)
    return out


def write_plan(plan_dir, tag, items, extra=None, units=CHUNK_UNITS, reqs=None):
    """Requests into chunk files of whole keys (one JSON request a line, in key order) + plan.json. items: (key, stage,
    control, code) for default requests made one key at a time (the code is not turned into text at once), or reqs: ready
    requests (variants, fills)"""
    if plan_dir.exists():
        shutil.rmtree(plan_dir)
    plan_dir.mkdir(parents=True)
    if reqs is not None:
        by_key = defaultdict(list)
        for rq in reqs:
            by_key[rq['variant'][:64]].append(rq)
        weight = {k: sum(len(rq['code_hex']) // 2 + 4096 for rq in v) for k, v in by_key.items()}
        make = lambda k: sorted(by_key[k], key=lambda r: r['variant'])   # noqa: E731
        n = len(reqs)
    else:
        items = list(items)
        src = {k: (st, ctl, code) for k, st, ctl, code in items}
        weight = {k: u32(ctl, 0x704) - (0 if st == 'cs' else 0x30) + 4096 for k, st, ctl, code in items}
        make = lambda k: [request(k, *src[k])]   # noqa: E731
        n = len(items)
    cut = chunk_keys(weight, units) if weight else []
    for i, keys in enumerate(cut):
        with open(plan_dir / f'chunk-{i:04d}.jsonl', 'w', encoding='utf-8', newline='\n') as f:
            for k in sorted(keys):
                for rq in make(k):
                    f.write(json.dumps(rq, separators=(',', ':')) + '\n')
    summary = dict(tag=tag, requests=n, keys=len(weight), chunks=len(cut), xlate_env=XLATE_ENV, **(extra or {}))
    (plan_dir / 'plan.json').write_text(json.dumps(summary, indent=1))
    return summary


def plan_requests(keys, plan_dir=None):
    plan_dir = plan_dir or BUILD / 'plan'
    want, out = set(keys), {}
    for p in sorted(plan_dir.glob('chunk-*.jsonl')):
        with open(p, encoding='utf-8') as f:
            for line in f:
                if line[12:76] in want:
                    rq = json.loads(line)
                    out[rq['variant'][:64]] = rq
    return out


# ---------------------------------------------------------------- probing and allocation (Kirby's, with the share)

def probe_docker():
    r = subprocess.run(['docker', 'run', '--rm', IMAGE, 'sh', '-c', 'nproc; grep MemAvailable /proc/meminfo; cat /proc/loadavg'],
                       capture_output=True, text=True, env=ENV)
    if r.returncode:
        sys.exit(f'docker run {IMAGE} failed: {(r.stdout + r.stderr).strip()[-500:]}')
    lines = r.stdout.split('\n')
    cpus, mem, load1 = int(lines[0]), int(lines[1].split()[1]) // 1024, float(lines[2].split()[0])
    s = subprocess.run(['docker', 'stats', '--no-stream', '--format', '{{.Name}}\t{{.CPUPerc}}'], capture_output=True, text=True, env=ENV)
    other, names = 0.0, []
    for line in s.stdout.splitlines():
        name, _, cpu = line.partition('\t')
        if name and not name.startswith('dqxis-seed-'):
            try:
                other += float(cpu.strip().rstrip('%')) / 100
            except ValueError:
                pass
            names.append(name)
    return cpus, mem, load1, other, names


def probe_host():
    r = subprocess.run(['powershell', '-NoProfile', '-Command',
                        '$l = 1..3 | ForEach-Object { (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average; '
                        'Start-Sleep -Milliseconds 1000 }; ($l | Sort-Object)[1]; (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory'],
                       capture_output=True, text=True)
    v = r.stdout.split()
    try:
        return float(v[0]), int(v[1]) / 1024 / 1024
    except (IndexError, ValueError):
        return 0.0, 8.0


def allocate(a, what):
    wait_heavy(what)
    if a.dry_run:
        cpus, mem, load1, other, names, hload = os.cpu_count() or 4, 8192, 0.0, 0.0, [], 0.0
    else:
        hload = probe_host()[0]
        cpus, mem, load1, other, names = probe_docker()
    busy = max(math.ceil(load1), math.ceil(other), math.ceil(cpus * hload / 100))
    free = max(4, min(cpus - busy, int(cpus * SHARE)))
    budget = max(0, min(mem - RESERVE_MIB, int(mem * SHARE)))
    t = max(4, min(free, budget // SERVICE_MIB))
    services = a.services or 4
    containers = a.containers or max(1, t // services)
    jobs = a.jobs or max(2, min(free, budget // TOOL_MIB))
    al = dict(stage=what, cpus=cpus, mem_available_mib=mem, load1=load1, other_cpu=round(other, 2), others=names, host_load=hload,
              busy=busy, free_cpus=free, budget_mib=budget, share=SHARE, translators=containers * services, containers=containers,
              services=services, jobs=jobs)
    say(f'{what}: Docker {cpus} CPUs, {mem / 1024:.1f} GiB available, load {load1:.1f}, others {other:.1f} CPUs '
        f'({", ".join(names) or "none"}), the PC at {hload:.0f}%, share {SHARE} -> {containers} containers x {services} translators, {jobs} jobs')
    if not a.dry_run:
        log_event('allocate', al)
    return al


# ---------------------------------------------------------------- Docker helpers (Kirby's)

def run_name(a):
    return 'dqxis-seed-' + (a.volume[len('dqxis-seed-'):] if a.volume.startswith('dqxis-seed-') else a.volume)


def events_path():
    return BUILD / 'logs' / 'events.jsonl'


DRY = False


def log_event(kind, data):
    if DRY:
        return
    events_path().parent.mkdir(parents=True, exist_ok=True)
    with open(events_path(), 'a', encoding='utf-8') as f:
        f.write(json.dumps(dict(t=time.strftime('%Y-%m-%d %H:%M:%S'), kind=kind, **data)) + '\n')


def docker_args(name, mounts, env, image, cmd, memory=None):
    args = ['docker', 'run', '--rm', '--name', name]
    if memory:
        args += ['--memory', f'{memory}m']
    for host, guest, ro in mounts:
        src = host if isinstance(host, str) and not re.search(r'[\\/:]', host) else docker_path(host)
        args += ['-v', f'{src}:{guest}' + (':ro' if ro else '')]
    for k, v in (env or {}).items():
        args += ['-e', f'{k}={v}']
    return args + [image] + cmd


# Docker Desktop can lose a drive share (as it did for SW5 on 2026-12-04: the VM's 9p mount answers I/O errors while C:
# still mounts). DQXIS_DOCKER_STAGE=<folder on another drive>: every folder a container mounts read-only is copied there first
# (code, the reference's games/totk/android and scripts, translator, SPIRV-Cross; a few tens of MB) and mounted from the
# copy; the build (DQXIS_SEED_BUILD) must then be on that drive too.
STAGE = Path(os.environ['DQXIS_DOCKER_STAGE']) if os.environ.get('DQXIS_DOCKER_STAGE') else None
_staged = {}


def src(p):
    """the host folder a container mounts read-only: p, or with DQXIS_DOCKER_STAGE its copy (made once per process)"""
    p = Path(p)
    if STAGE is None:
        return p
    if p not in _staged:
        dst = STAGE / 'ro' / re.sub(r'[^A-Za-z0-9]+', '_', str(p.resolve())).strip('_')[-90:]
        if dst.exists():
            shutil.rmtree(dst)
        if p.resolve() == UPSTREAM.resolve():   # the containers use games/totk/android and games/totk/scripts of it
            for sub in ('games/totk/android', 'games/totk/scripts'):
                shutil.copytree(p / sub, dst / sub, ignore=shutil.ignore_patterns('__pycache__'))
        else:
            shutil.copytree(p, dst, ignore=shutil.ignore_patterns('__pycache__'))
        _staged[p] = dst
    return _staged[p]


def popen(args, dry):
    if dry:
        say('$', ' '.join(args)); return None
    return subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', env=ENV)


def relay(proc, prefix, tail, log):
    for line in proc.stdout:
        line = line.rstrip()
        tail.append(line); del tail[:-60]
        try:
            print(f'{prefix} {line}', flush=True)
        except (OSError, ValueError):
            pass
        if log:
            log.write(f'{prefix} {line}\n'); log.flush()


def finish(proc, prefix, log=None):
    tail = []
    t = threading.Thread(target=relay, args=(proc, prefix, tail, log), daemon=True); t.start()
    proc.wait(); t.join()
    return proc.returncode, tail


def run_container(a, name, mounts, env, image, cmd, memory=None, stage='run'):
    args = docker_args(name, mounts, env, image, cmd, memory)
    p = popen(args, a.dry_run)
    if p is None:
        return 0, []
    (BUILD / 'logs').mkdir(parents=True, exist_ok=True)
    with open(BUILD / 'logs' / f'{stage}.log', 'a', encoding='utf-8') as log:
        log.write('$ ' + ' '.join(args) + '\n')
        return finish(p, f'[{name}]', log)


def ours(prefix):
    r = subprocess.run(['docker', 'ps', '-aq', '--filter', f'name={prefix}-'], capture_output=True, text=True, env=ENV)
    return r.stdout.split()


def cleanup(a, remove_volume):
    ids = ours(run_name(a))
    if ids:
        subprocess.run(['docker', 'rm', '-f', *ids], capture_output=True, env=ENV)
    if remove_volume:
        subprocess.run(['docker', 'volume', 'rm', '-f', a.volume], capture_output=True, env=ENV)


def volume_exists(name):
    return subprocess.run(['docker', 'volume', 'inspect', name], capture_output=True, env=ENV).returncode == 0


def fresh_volume(a):
    cleanup(a, True)
    if volume_exists(a.volume):
        r = subprocess.run(['docker', 'ps', '-a', '--filter', f'volume={a.volume}', '--format', '{{.Names}}'],
                           capture_output=True, text=True, env=ENV)
        sys.exit(f'the Docker volume {a.volume} is still in use by: {" ".join(r.stdout.split()) or "?"}')
    r = subprocess.run(['docker', 'volume', 'create', a.volume], capture_output=True, text=True, env=ENV)
    if r.returncode:
        sys.exit(f'docker volume create {a.volume}: {r.stderr.strip()}')


def vol(a):
    return (a.volume, '/work', False)


def short(text, n=400):
    return text if len(text) <= n else '...' + text[-n:]


def git_head(repo):
    try:
        r = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    except OSError:   # no git on this PC (a packaged copy has no .git either): no commit to record
        return None
    return r.stdout.strip() or None


def git_dirty(repo):
    try:
        r = subprocess.run(['git', '-C', str(repo), 'status', '--porcelain', '--untracked-files=no'], capture_output=True, text=True)
    except OSError:
        return None
    return bool(r.stdout.strip())


def mounts_common():
    """the folders every container of a stage mounts read-only (this folder at /dqxis, Kirby's ksa half at /ksa)"""
    return [(src(HERE), '/dqxis', True), (src(MN / 'ksa'), '/ksa', True)]


def ctr(a, name, cmd, mounts=(), capture=True):
    """one dqxis_seed_in_container.py command on the volume -> (exit code, its last stdout line, all stdout)"""
    r = subprocess.run(docker_args(f'{run_name(a)}-{name}', [vol(a), *mounts_common(), *mounts], {}, IMAGE,
                                   ['python3', '/dqxis/dqxis_seed_in_container.py', *cmd]),
                       capture_output=True, text=True, errors='replace', env=ENV)
    lines = r.stdout.strip().splitlines()
    return r.returncode, (lines[-1] if lines else '') + ('' if not r.returncode else ' ' + short(r.stderr)), r.stdout


# ---------------------------------------------------------------- S3 translate

def worker_mounts(a, plan_dir):
    return [(src(UPSTREAM), '/android', True), (src(MN / 'tools'), '/tools', True), (src(HERE), '/dqxis', True), (src(MN / 'ksa'), '/ksa', True),
            (plan_dir, '/in/plan', True), (src(XLATE.parent), '/in/xlate', True), (src(SPIRV_CROSS.parent), '/in/sc', True), vol(a)]


def translate(a, plan_dir, tag, fresh, containers=None):
    for p, what in ((XLATE, 'translator'), (SPIRV_CROSS, 'SPIRV-Cross'), (plan_dir / 'plan.json', 'plan'), (FILL_PATH, FILL)):
        if not p.is_file():
            sys.exit(f'{what} missing: {p}' + (' (run --plan first)' if what == 'plan' else ''))
    if XLATE.name != 'totk_xlate':
        sys.exit('the containers run /in/xlate/totk_xlate: name the translator totk_xlate')
    if XLATE_SHA256 and not os.environ.get('DQXIS_XLATE') and sha256(XLATE) != XLATE_SHA256 and not a.dry_run:
        sys.exit(f'{XLATE}: sha256 {sha256(XLATE)}, not the pinned build {XLATE_SHA256[:12]}... (set DQXIS_XLATE to use another build)')
    planned = json.loads((plan_dir / 'plan.json').read_text())
    al = allocate(a, f'translate ({tag})')
    n, s = al['containers'], al['services']
    if containers:
        n = min(n, containers)
    n = max(1, min(n, planned['chunks'] or 1))
    if fresh and not a.dry_run:
        fresh_volume(a)
    elif not a.dry_run:
        run_container(a, f'{run_name(a)}-reset', [vol(a)], {}, IMAGE, ['sh', '-c',
                      f'rm -f /work/failed; mkdir -p /work/claims /work/reports; for c in /work/claims/{tag}-*; do '
                      f'[ -e "$c" ] || continue; b=$(basename "$c"); [ -f /work/reports/$b.json ] || rmdir "$c"; done'],
                      stage='translate')
    prefix = run_name(a)
    names = [f'{prefix}-w{i + 1:02d}' for i in range(n)]
    t0 = time.monotonic()
    mounts = worker_mounts(a, plan_dir)
    procs = [popen(docker_args(names[i], mounts, XLATE_ENV, IMAGE, ['nice', '-n', '10', 'python3', '/dqxis/dqxis_seed_in_container.py', 'work', str(s)],
                               memory=s * 400 + 256), a.dry_run) for i in range(n)]
    if a.dry_run:
        return 0
    (BUILD / 'logs').mkdir(parents=True, exist_ok=True)
    log = open(BUILD / 'logs' / f'translate-{tag}.log', 'a', encoding='utf-8')
    results, first = [None] * n, []

    def wait(i):
        results[i] = finish(procs[i], f'[w{i + 1:02d}]', log)
        if results[i][0] and not first:
            first.append(i)
    threads = [threading.Thread(target=wait, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    log.close()
    secs = time.monotonic() - t0
    log_event('translate', dict(tag=tag, containers=n, services=s, seconds=round(secs), failed_container=first[0] + 1 if first else None))
    if first:
        collect_reports(a, plan_dir, tag)
        i = first[0]
        print(f'--- w{i + 1:02d} exited {results[i][0]}:\n' + '\n'.join(results[i][1][-25:]), flush=True)
        say(f'translation ({tag}) failed in w{i + 1:02d}; run again with --resume to retry the chunks without a report')
        return 1
    return collect_reports(a, plan_dir, tag, f' in {secs:.0f} s ({n} containers x {s})')


def collect_reports(a, plan_dir, tag, how=''):
    """the chunks' reports on the volume -> <build>/<tag>-translate.json (and for main failures.json)"""
    code, tail = run_container(a, f'{run_name(a)}-collect',
                               [vol(a), (plan_dir, '/in/plan', True), (src(HERE), '/dqxis', True), (src(MN / 'ksa'), '/ksa', True),
                                (BUILD, '/out', False)], {}, IMAGE,
                               ['python3', '/dqxis/dqxis_seed_in_container.py', 'collect', tag], stage='translate')
    if a.dry_run:
        return 0
    r = json.loads((BUILD / f'{tag}-translate.json').read_text())
    say(f'translated ({tag}) {r["translated"]} of {r["requests"]} requests, {r["failed"]} failed{how}; '
        f'chunk time sum {r["chunk_seconds"]["sum"]} s, longest {r["chunk_seconds"]["max"]} s')
    for e, v in list(r['errors'].items())[:15]:
        print(f'  {len(v):5d}  {e}   e.g. {v[0]}')
    if tag == 'main':
        (BUILD / 'failures.json').write_text(json.dumps(r['errors'], indent=1))
    return 1 if code or r['missing'] else 0


# ---------------------------------------------------------------- S4 check and audits (Kirby's)

def tool_ok(a):
    if a.dry_run:
        return True
    r = subprocess.run(['docker', 'run', '--rm', TOOLS, 'sh', '-c', 'command -v spirv-val && command -v spirv-opt'],
                       capture_output=True, text=True, errors='replace', env=ENV)
    if r.returncode:
        say(f'{TOOLS} lacks spirv-val / spirv-opt'); return False
    return True


def check(a, list_name=None, plan_dir=None, tag='variants'):
    if not tool_ok(a):
        return 1
    prefix = run_name(a)
    mounts = [vol(a), (src(MN / 'mkw'), '/mkw', True), (src(MN / 'tools'), '/tools', True)]
    lst = []
    if list_name:
        mounts.append((plan_dir, '/in/plan', True)); lst = [f'/in/plan/{list_name}']
    out = {}
    if not a.dry_run:
        code, last, _ = ctr(a, 'capfix', ['capfix', lst[0] if lst else '-'], [(plan_dir, '/in/plan', True)] if list_name else [])
        if code:
            say(f'capfix failed: {last}'); return 1
        out['capfix'] = json.loads(last)
        log_event('capfix', dict(modules=out['capfix']['modules'], fixed=out['capfix']['storage_image_extended_formats']))
        say(f'capfix: StorageImageExtendedFormats added to {out["capfix"]["storage_image_extended_formats"]} of {out["capfix"]["modules"]} modules')
    for step, script, log in (('val', '/mkw/spirv_val_par.sh', 'spirv-val.txt'), ('opt', '/tools/spirv_opt_seed.sh', 'spirv-opt.txt')):
        al = allocate(a, f'spirv-{step}')
        jobs = al['jobs']
        inner = f'nice -n 10 sh {script} {VSEED} {jobs} {" ".join(lst)}'
        if list_name:
            inner = (f'[ -f /work/seed/{log} ] && cp /work/seed/{log} /tmp/keep; {inner}; rc=$?; mv /work/seed/{log} /work/seed/{tag}-{log}; '
                     f'[ -f /tmp/keep ] && cp /tmp/keep /work/seed/{log}; exit $rc')
        t0 = time.monotonic()
        code, tail = run_container(a, f'{prefix}-{step}', mounts, {}, TOOLS, ['sh', '-c', inner], memory=jobs * 256 + 512, stage='check')
        secs = time.monotonic() - t0
        last = tail[-1] if tail else ''
        out[step] = dict(code=code, last=last, seconds=round(secs), jobs=jobs)
        log_event(f'spirv-{step}', out[step])
        say(f'spirv-{step}: {last} ({secs:.0f} s, {jobs} jobs)')
        if code:
            return 1
        if step == 'val' and not list_name and not a.dry_run:
            code, last, _ = ctr(a, 'prune', ['prune-rows'])
            if code:
                say(f'prune-rows failed: {last}'); return 1
            out['prune'] = json.loads(last)
            say(f'prune-rows: {len(out["prune"]["rows_removed"])} .vv rows of invalid modules removed, {len(out["prune"]["vv_removed"])} .vv left empty removed')
    if list_name:
        if not a.dry_run:
            (BUILD / f'{tag}-check.json').write_text(json.dumps(out, indent=1))
        return 0
    if audit(a):
        return 1
    code, _ = run_container(a, f'{prefix}-mark', [vol(a), (BUILD, '/out', False)], {}, IMAGE, ['sh', '-c',
                            'touch /work/seed/.ssa-done && cp /work/seed/spirv-val.txt /work/seed/spirv-opt.txt /out/'], stage='check')
    if not a.dry_run:
        (BUILD / 'check.json').write_text(json.dumps(out, indent=1))
    return code


# SPIR-V capabilities the census names, and the device feature each needs (Kirby's table, ksa_seed.py CAPS)
CAPS = {1: ('Shader', None), 2: ('Geometry', 'geometryShader'), 9: ('Float16', 'shaderFloat16'), 10: ('Float64', 'shaderFloat64'),
        11: ('Int64', 'shaderInt64'), 12: ('Int64Atomics', 'shaderInt64'), 22: ('Int16', 'shaderInt16'), 39: ('Int8', 'shaderInt8'),
        32: ('ClipDistance', 'shaderClipDistance'), 33: ('CullDistance', 'shaderCullDistance'), 35: ('SampleRateShading', 'sampleRateShading'),
        25: ('ImageGatherExtended', 'shaderImageGatherExtended'), 27: ('StorageImageMultisample', 'shaderStorageImageMultisample'),
        49: ('StorageImageExtendedFormats', 'shaderStorageImageExtendedFormats'),
        55: ('StorageImageReadWithoutFormat', 'shaderStorageImageReadWithoutFormat'),
        56: ('StorageImageWriteWithoutFormat', 'shaderStorageImageWriteWithoutFormat'), 57: ('MultiViewport', 'multiViewport'),
        53: ('TransformFeedback', None), 4427: ('DrawParameters', 'shaderDrawParameters'),
        5013: ('StencilExportEXT', 'VK_EXT_shader_stencil_export'), 5254: ('ShaderViewportIndexLayerEXT', 'VK_EXT_shader_viewport_index_layer'),
        69: ('ShaderLayer', 'shaderOutputLayer'), 70: ('ShaderViewportIndex', 'shaderOutputViewportIndex'),
        5347: ('PhysicalStorageBufferAddresses', 'bufferDeviceAddress'), 4433: ('StorageBuffer16BitAccess', 'storageBuffer16BitAccess'),
        4448: ('StorageBuffer8BitAccess', 'storageBuffer8BitAccess'), 5379: ('DemoteToHelperInvocation', 'shaderDemoteToHelperInvocation'),
        5345: ('VulkanMemoryModel', 'vulkanMemoryModel'), 46: ('SampledBuffer', None), 47: ('ImageBuffer', None), 50: ('ImageQuery', None),
        61: ('GroupNonUniform', None), 62: ('GroupNonUniformVote', None), 64: ('GroupNonUniformBallot', None),
        65: ('GroupNonUniformShuffle', None), 5378: ('FragmentShaderPixelInterlockEXT', None)}
WATCH = ('Int64', 'Float64', 'StencilExportEXT', 'ShaderViewportIndexLayerEXT', 'PhysicalStorageBufferAddresses')


def device_features():
    if not VK_PROFILE.is_file():
        return None
    out = {}

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, (bool, int)) and not isinstance(v, float):
                    out.setdefault(k, v)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads(VK_PROFILE.read_text(encoding='utf-8', errors='replace')))
    return out


def audit(a):
    al = allocate(a, 'audit')
    jobs = al['jobs']
    t0 = time.monotonic()
    code, tail = run_container(a, f'{run_name(a)}-audit', [vol(a), *mounts_common(), (BUILD, '/out', False)], {}, IMAGE,
                               ['nice', '-n', '10', 'python3', '/dqxis/dqxis_seed_in_container.py', 'audit', str(jobs)],
                               memory=jobs * 256 + 512, stage='check')
    if code or a.dry_run:
        return code
    au = json.loads((BUILD / 'audit-raw.json').read_text())
    dev = device_features()
    caps = {}
    for cid, n in sorted(au['capabilities'].items(), key=lambda kv: int(kv[0])):
        name, feat = CAPS.get(int(cid), (f'cap{cid}', None))
        have = None if dev is None or not feat else bool(dev.get(feat)) if feat in dev else False
        caps[name] = dict(id=int(cid), modules=n, by_stage=au['capabilities_by_stage'].get(cid), device_feature=feat, device=have)
    if 'Float64' in caps:
        caps['Float64']['modules_with_float64_types'] = au['float64_types']['count']
    unknown = sorted(n for n, v in caps.items() if n.startswith('cap'))
    unsupported = {k: (v['modules'] if k != 'Float64' else v['modules_with_float64_types']) for k, v in caps.items() if v['device'] is False}
    unsupported = {k: n for k, n in unsupported.items() if n}
    watch = {k: caps.get(k, {}).get('modules', 0) for k in WATCH}
    # without the device's profile (DQXIS_VK_PROFILE missing) the device part is skipped, not failed; a capability the table
    # does not know fails the census either way
    au.update(capability_census=caps, watch=watch, unsupported_on_device=unsupported, unknown_capabilities=unknown,
              device_profile=str(VK_PROFILE) if dev else None, census_skipped=dev is None,
              census_pass=not unknown and (dev is None or not unsupported),
              seconds=round(time.monotonic() - t0))
    (BUILD / 'audit.json').write_text(json.dumps(au, indent=1))
    log_event('audit', dict(seconds=au['seconds'], watch=watch, unsupported=unsupported, census_pass=au['census_pass']))
    say(f'audit: {au["modules"]} modules {au["by_stage"]}; watched {watch}; not on the device {unsupported or "none"}; unknown {unknown or "none"}; '
        f'VS Layer {au["vs_layer"]["count"]}, ViewportIndex {au["vs_viewport_index"]["count"]}, VS storage writes {au["vs_storage_writes"]["count"]}, '
        f'kind-0 {au["kind0"]["count"]}; 64-bit types: int {au["int64_types"]["count"]}, float {au["float64_types"]["count"]}; '
        f'TXQ out of bounds {au["txq_out_of_bounds"]["count"]}; census {"pass" if au["census_pass"] else "FAIL"}'
        + (f' (no device profile {VK_PROFILE}: the device part skipped)' if dev is None else ''))
    return 0 if au['census_pass'] else 1


# ---------------------------------------------------------------- S5 the failures, classified

# (class, how it is handled, test on (stage, message), fallback). The first that matches. A failure none matches is
# unclassified; one only a fallback class matches counts as unclassified too unless it is signed off in
# native-harmonyos/dqxis/dqxis262144-xlate-signoff.tsv (variant <TAB> class <TAB> who and why): the classes there name a failure,
# they do not pass it. This game has no known class of its own yet; the first full pass fills the file.
FAIL_RULES = [
    ('spirv-val', 'a module the translator wrote and spirv-val refuses: set aside, the draw skipped and requested; needs a '
     'sign-off until the class is known', lambda st, m: m.startswith('spirv-val'), True),
    # this game's own classes, measured on a 623-key bounded sample (200 of each stage, all 23 geometry). They must come
    # before the generic exception rule below, which would otherwise swallow them.
    ('xlate:chain-no-geometry', 'the shared translation chain accepts vs/ps/cs only (totk_xlate Service.cs:409). The 23 '
     'geometry keys are inventoried and gated but NOT planned, so a default pass should not reach this class; it is here '
     'for a device fill that asks for one. Supporting geometry means changing a component UO/SAR/KSA share: a separate '
     'decision. Needs a sign-off', lambda st, m: st == 'gs' and 'not supported by the translation chain' in m, True),
    ('xlate:sc-nullptr-compute', 'SPIRV-Cross throws nullptr on a compute module: 12 of a 200-key sample, all larger than '
     'the passing mean (14,293 vs 4,854 bytes of GPU code). Not a shared-memory or thread-group limit -- 32768 shared and '
     '(512,1,1) also pass. The draw is skipped and requested on the device. Needs a sign-off',
     lambda st, m: st == 'cs' and 'nullptr' in m, True),
    ('xlate:exception', 'the translator throws: no module, the draw skipped and requested (the device fill fails the same); '
     'needs a sign-off', lambda st, m: bool(re.match(r'\w+(Exception|Error)\b', m)), True),
]


def short_message(msg):
    """the failure's class and place only (no disassembly of the game's shader): 'spirv-val error: line N: <what>' up to
    the first comma, or the exception's type"""
    m = re.match(r'spirv-val (\w+): line (\d+): ([^,%\t]*)', msg)
    if m:
        return f'spirv-val {m.group(1)}: line {m.group(2)}: {m.group(3).strip()}'
    m = re.match(r'(\w+(?:Exception|Error))\b', msg)
    if m:
        return m.group(1)
    return re.split(r'[%\t]', msg, 1)[0].strip()[:80]


def classify(a):
    """S5: the main pass's failed translations (main-translate.json) and the modules spirv-val set aside (spirv-val.txt),
    each classified -> native-harmonyos/dqxis/dqxis262144-xlate-failures.tsv. 1 if a failure is unclassified, or only a fallback
    class matches it and it is not signed off"""
    tr = json.loads((BUILD / 'main-translate.json').read_text()) if (BUILD / 'main-translate.json').is_file() else {}
    val = (BUILD / 'spirv-val.txt').read_text(errors='replace').splitlines() if (BUILD / 'spirv-val.txt').is_file() else []
    signed = {}
    if SIGNOFF_TSV.is_file():
        for line in SIGNOFF_TSV.read_text(encoding='utf-8').splitlines():
            f = line.split('\t')
            if line and not line.startswith('#') and len(f) >= 3 and f[2].strip():
                signed[(f[0], f[1])] = f[2]
    stage = {}
    keys = BUILD / 'inventory' / 'keys.tsv'
    if keys.is_file():
        for line in keys.read_text(encoding='utf-8').splitlines():
            if not line.startswith('#'):
                f = line.split('\t'); stage[f[0]] = f[1]
    rows = []
    for err, variants in (tr.get('errors') or {}).items():
        for v in variants:
            rows.append((v, stage.get(v[:64], '?'), 'xlate', err))
    for line in val:
        if line.strip():
            name, _, msg = line.partition('\t')
            v = name[:-4] if name.endswith('.spv') else name
            rows.append((v, stage.get(v[:64], '?'), 'spirv-val', 'spirv-val ' + (msg.strip() or '?')))
    out, unclassified, unsigned = [], [], []
    for v, st, where, msg in sorted(rows):
        rule = next((r for r in FAIL_RULES if r[2](st, msg)), None)
        if rule is None:
            unclassified.append((v, st, where, short_message(msg))); continue
        if rule[3] and (v, rule[0]) not in signed:
            unsigned.append((v, st, rule[0], short_message(msg)))
        out.append(f'{v}\t{st}\t{rule[0]}\t{where}\t{short_message(msg)}')
    head = ['# DRAGON QUEST XI S 1.0.4 (dqxis262144): every default variant the full seed does not hold (dqxis_seed.py --classify):',
            '# the translator failed on it, or spirv-val set the module aside. variant <TAB> stage <TAB> class <TAB> where <TAB> message',
            '# (the error and its place only). How each class is handled (a fallback class needs a sign-off in '
            f'{SIGNOFF_TSV.name}):'] + [f'#   {r[0]}: {r[1]}' for r in FAIL_RULES]
    by = Counter(l.split('\t')[2] for l in out)
    if not a.dry_run:
        FAILURES_TSV.write_bytes(('\n'.join(head + out) + '\n').encode('utf-8'))
    res = dict(failures=len(rows), classified=len(out) - len(unsigned), unclassified=len(unclassified), fallback_unsigned=len(unsigned),
               by_class=dict(by), unclassified_examples=unclassified[:20], unsigned_examples=unsigned[:20])
    (BUILD / 'classify.json').write_text(json.dumps(res, indent=1, ensure_ascii=False))
    log_event('classify', {k: v for k, v in res.items() if not k.endswith('_examples')})
    say(f'classify: {len(rows)} failures, {len(out)} with a class {dict(by)}, {len(unclassified)} unclassified, {len(unsigned)} only in a '
        f'fallback class without a sign-off -> {FAILURES_TSV}')
    for u in unclassified[:10]:
        print('  unclassified', u)
    for u in unsigned[:10]:
        print('  fallback class, not signed off', u)
    return 1 if unclassified or unsigned else 0


# ---------------------------------------------------------------- S6b variants: integer vertex inputs

def variant_rows(path):
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) < 3 or not re.fullmatch(r'[0-9a-f]{64}-[0-9a-f]{12}', f[0]) or f[1] not in ('vs', 'ps', 'cs'):
            sys.exit(f'{path}:{n}: not "variant<TAB>stage<TAB>answers[<TAB>sha1]"')
        answers = {kind: {} for kind in ANSWERS}
        for dep in filter(None, f[2].split(';')):
            m = re.fullmatch(r'(attr|fout|img|tex):([0-9]+)=([^;=\s]+)', dep)
            if not m:
                sys.exit(f'{path}:{n}: not an answer: {dep}')
            kind, slot, value = m.groups()
            if kind == 'img' and '/' in value:
                t, fmt = value.split('/', 1)
                value = dict(type=t, fmt=fmt)
            answers[kind][slot] = value
        rows.append((f[0], f[1], answers, f[2], f[3].strip() if len(f) > 3 else ''))
    return rows


def merge_variant_rows(path, head, mine_suffix_of, new_rows, what):
    """new_rows (variant, stage, flat answers) into the variants list after the rows that are not this step's (a row this
    step wrote before and writes again keeps its recorded sha1); head lines once"""
    path = Path(path)
    text = path.read_text(encoding='utf-8') if path.is_file() else ''
    lines = [l for l in text.splitlines() if l]
    old = {l.split('\t', 1)[0]: l for l in lines if not l.startswith('#')}
    comments = [l for l in lines if l.startswith('#')]
    keep = [l for v, l in old.items() if not mine_suffix_of(l)]
    mine = []
    for v, st, flat in new_rows:
        o = old.get(v, '')
        mine.append(o if o.startswith(f'{v}\t{st}\t{flat}') else f'{v}\t{st}\t{flat}')
    for h in head:
        if h not in comments:
            comments.append(h)
    body = sorted(set(keep) | set(mine))
    tmp = Path(str(path) + '.tmp')
    tmp.write_bytes(('\n'.join(comments + body) + '\n').encode('utf-8')); os.replace(tmp, path)
    say(f'{what}: {len(mine)} rows of this step, {len(keep)} other rows kept -> {path}')


ATTRINT_HEAD = ['# --attrint (design 7.4, v1 as Kirby a1f755d): every default vertex module whose inputs are used as an integer gets one',
                '# variant with all those inputs uint (<build>/attrint-locations.tsv); sint and mixed answers wait for the device (v2).']


def attrint(a, path=FILL_VARIANTS):
    """S6b: the integer-input table of every default vertex module and its uint variants"""
    if a.dry_run:
        say(f'attrint: would read the default modules of {VSEED} into {path} (dry run)'); return 0
    code, last, out = ctr(a, 'intin', ['intinputs', SUFFIX])
    if code:
        say(f'attrint failed: {last}'); return 1
    t = json.loads(last)
    with open(BUILD / 'attrint-locations.tsv', 'w', encoding='utf-8', newline='\n') as f:
        f.write('# key\tinput locations used as an integer (default module)\n')
        for key, locs in sorted(t['keys'].items()):
            f.write(f'{key}\t{",".join(map(str, locs))}\n')
    rows = []
    for key, locs in sorted(t['keys'].items()):
        ans = {str(l): 'uint' for l in locs}
        v = f'{key}-{pss.suffix(dict(attr=ans, fout={}, img={}, tex={}))}'
        rows.append((v, 'vs', ';'.join(f'attr:{l}=uint' for l in sorted(locs))))
    if not a.dry_run:
        merge_variant_rows(path, ATTRINT_HEAD, lambda l: l.split('\t')[1] == 'vs' and all(x.startswith('attr:') and x.endswith('=uint') for x in l.split('\t')[2].split(';')), rows, 'attrint')
    by_loc = Counter(l for locs in t['keys'].values() for l in locs)
    sets = Counter(','.join(map(str, locs)) for locs in t['keys'].values())
    say(f'attrint: {t["scanned"]} default vertex modules, {len(rows)} use an input as an integer; by location {dict(sorted(by_loc.items()))}; '
        f'{len(sets)} location sets')
    rec = dict(scanned=t['scanned'], flagged=len(rows), by_location=dict(sorted(by_loc.items())), sets=dict(sets.most_common(40)))
    (BUILD / 'attrint.json').write_text(json.dumps(rec, indent=1))
    log_event('attrint', rec)
    return 0


def variants(a, path):
    rows = variant_rows(path)
    base = plan_requests({v[:64] for v, *_ in rows})
    reqs, refused = [], []
    for variant, stage, answers, flat, sha in rows:
        rq = base.get(variant[:64])
        if rq is None or rq['stage'] != stage:
            refused.append(f'{variant}: ' + ('not in the plan' if rq is None else f'a {rq["stage"]} shader, not {stage}'))
            continue
        reqs.append(dict(rq, variant=variant, **answers))
    say(f'{path}: {len(rows)} variants, {len(reqs)} to translate, {len(refused)} refused')
    for r in refused[:20]:
        print('  refused', r)
    if a.dry_run:
        return 0
    pdir = BUILD / 'plan-variants'
    tag = 'var' + time.strftime('%Y%m%d-%H%M%S')
    write_plan(pdir, tag, None, units=4, reqs=reqs)
    (pdir / 'rows.json').write_text(json.dumps([[v, flat, sha] for v, _, _, flat, sha in rows]))
    (pdir / 'modules.txt').write_bytes(''.join(f'{rq["variant"]}.spv\n' for rq in reqs).encode())
    res = dict(rows=len(rows), refused=refused, shadowed=[], invalid=[], tag=tag)
    if reqs:
        if translate(a, pdir, tag, fresh=False, containers=max(1, len(reqs) // 200)):
            return 1
        tr = json.loads((BUILD / f'{tag}-translate.json').read_text())
        res['failed'] = tr['errors']
        if check(a, 'modules.txt', pdir):
            return 1
        code, last, _ = ctr(a, 'vf', ['fill-finish', '/in/plan/modules.txt'], [(pdir, '/in/plan', True)])
        if code:
            say(f'variants: fill-finish failed: {last}'); return 1
        fin = json.loads(last)
        res.update(shadowed=sorted(v for v, f in fin.items() if f['status'] == 'shadowed'),
                   invalid=sorted(v for v, f in fin.items() if f['status'] == 'invalid'))
        gone = set(res['shadowed']) | set(res['invalid']) | {v for vs in tr['errors'].values() for v in vs}
        (pdir / 'rows.json').write_text(json.dumps([[v, flat, sha] for v, _, _, flat, sha in rows if v not in gone]))
    code, last, _ = ctr(a, 'cv', ['check-variants', SUFFIX], [(pdir, '/in/plan', True)])
    if code:
        say(f'check-variants failed: {last}'); return 1
    res.update(json.loads(last))
    (BUILD / 'variants.json').write_text(json.dumps(res, indent=1))
    log_event('variants', {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in res.items() if k != 'sha1'})
    say(f'variants: {res["rows"] - len(res["missing"])} of {len(rows)} in the seed, {len(res["shadowed"])} removed (an earlier row has their '
        f'answers), {len(res["invalid"])} invalid, {sum(len(v) for v in (res.get("failed") or {}).values())} failed to translate, '
        f'{len(res["unlisted"])} without their .vv row, {len(res["not_chosen"])} not chosen, {len(res["default_lost"])} defaults lost')
    return 0 if not (res['missing'] or res['unlisted'] or res['not_chosen'] or res['default_lost']) else 1


# ---------------------------------------------------------------- S7 single-stage pairing

def pairs(a):
    if a.dry_run:
        say('pairs: would read the default modules of the volume (dry run)'); return 0
    code, last, _ = ctr(a, 'pairs', ['pairs', SUFFIX], [(BUILD, '/out', False)])
    if code:
        say(f'pairs failed: {last}'); return 1
    p = json.loads(last)
    log_event('pairs', {k: v for k, v in p.items() if not k.endswith('examples')})
    say(f'pairs: {p["ps"]} default pixel shaders, {p["vs"]} vertex; input locations no vertex shader writes: {p["locations_never_written"]}; '
        f'pixel shaders that read one: {p["ps_reading_unwritten"]}; with no vertex shader writing all their inputs: {p["ps_without_cover"]}')
    return 0


# ---------------------------------------------------------------- S9 pack / export, the report

def pack(a, export):
    sh = (f'mkdir -p /out/shaders/{VERSION} && python3 /android/games/totk/scripts/pack_shader_seed.py {VSEED} '
          f'--output /out/shaders/{VERSION}/seed.vkpack && cp {VSEED}/sb-align.txt /out/shaders/{VERSION}/')
    if export:
        # without pre-opt-<version> (the SSA pass's originals, about as big again: --restore and E3 do not need them)
        sh += f' && tar -C /work/seed --exclude=./pre-opt-{VERSION} -cf /out/loose-{VERSION}.tar . && ls -l /out/loose-{VERSION}.tar'
    t0 = time.monotonic()
    code, tail = run_container(a, f'{run_name(a)}-pack', [vol(a), (src(UPSTREAM), '/android', True), (BUILD, '/out', False)], {}, IMAGE,
                               ['sh', '-c', sh], stage='pack')
    log_event('pack', dict(code=code, export=export, seconds=round(time.monotonic() - t0)))
    if code or a.dry_run:
        return code
    report(a, export)
    return 0


def report(a, export=False):
    seed = BUILD / 'shaders' / VERSION / 'seed.vkpack'
    jl = lambda p: json.loads(p.read_text()) if p.is_file() else None   # noqa: E731
    inv = jl(BUILD / 'inventory' / 'inventory.json') or {}
    plan_j = jl(BUILD / 'plan' / 'plan.json') or {}
    tr = jl(BUILD / 'main-translate.json') or {}
    var = jl(BUILD / 'variants.json')
    au = jl(BUILD / 'audit.json')
    val = (BUILD / 'spirv-val.txt').read_text().splitlines() if (BUILD / 'spirv-val.txt').is_file() else []
    opt = (BUILD / 'spirv-opt.txt').read_text().splitlines() if (BUILD / 'spirv-opt.txt').is_file() else []
    code, last, _ = ctr(a, 'stats', ['stats'])
    stats = json.loads(last) if code == 0 and last.strip() else None
    with open(seed, 'rb') as f:
        head = f.read(32)
    count = struct.unpack_from('<Q', head, 16)[0]
    events = [json.loads(l) for l in events_path().read_text(encoding='utf-8').splitlines()] if events_path().is_file() else []
    old = jl(BUILD / 'seed-report.json') or {}
    loose = BUILD / f'loose-{VERSION}.tar'
    rep = dict(
        version=VERSION, game_dir=GAME_DIR, title=TITLE, build=str(BUILD), volume=a.volume,
        seed=dict(path=str(seed), bytes=seed.stat().st_size, sha256=sha256(seed), entries=count,
                  sb_align=(BUILD / 'shaders' / VERSION / 'sb-align.txt').read_text().strip()),
        inventory={k: inv.get(k) for k in ('seconds', 'procs', 'units', 'keys', 'records', 'by_stage', 'records_by_stage',
                                           'duplicates', 'refused', 'unreadable', 'conflicts', 'sorted_keys_sha256',
                                           'geometry', 'gates', 'gates_pass', 'control_bytes', 'code_bytes', 'compute',
                                           'romfs', 'main', 'oracle', 'nxnative', 'witness')},
        gate_values=inv.get('gate_values'),
        plan=dict(requests=plan_j.get('requests'), chunks=plan_j.get('chunks'), sample=plan_j.get('sample'), depth_minus_w=plan_j.get('depth_minus_w')),
        translate=dict(requests=tr.get('requests'), translated=tr.get('translated'), failed=tr.get('failed'),
                       errors={e: len(v) for e, v in (tr.get('errors') or {}).items()}, failed_variants=sorted(v for vs in (tr.get('errors') or {}).values() for v in vs)[:400]),
        classify=jl(BUILD / 'classify.json'),
        capfix=(jl(BUILD / 'check.json') or {}).get('capfix', {}).get('storage_image_extended_formats'),
        spirv_val=dict(invalid=len(val), modules=val[:400], rows_removed=len(((jl(BUILD / 'check.json') or {}).get('prune') or {}).get('rows_removed') or [])),
        ssa=dict(optimized=sum(1 for l in opt if l.startswith('opt ')), kept=sum(1 for l in opt if l.startswith('kept '))),
        audits={k: v for k, v in (au or {}).items() if k not in ('capabilities', 'capabilities_by_stage')} if au else None,
        attrint=jl(BUILD / 'attrint.json'), pairs=jl(BUILD / 'pairs.json'),
        variants={k: v for k, v in (var or {}).items() if k not in ('sha1', 'vv')} if var else None,
        volume_stats=stats,
        loose_tar=dict(path=str(loose), bytes=loose.stat().st_size, sha256=sha256(loose)) if export and loose.is_file() else old.get('loose_tar'),
        fills=[{k: v for k, v in (jl(f) or {}).items() if k in ('tag', 'time', 'requests', 'in_seed', 'invalid', 'shadowed', 'failed', 'seed_sha256')}
               for f in sorted(BUILD.glob('fill-fill*.json'))],
        forked_from=old.get('forked_from'),
        identity=dict(translator=str(XLATE), translator_sha256=sha256(XLATE), translator_pinned=XLATE_SHA256 or None,
                      spirv_cross_sha256=sha256(SPIRV_CROSS), upstream=git_head(UPSTREAM), nxnative=git_head(NXNATIVE),
                      xlate_env=XLATE_ENV, depth_minus_w=DEPTH_MINUS_W, fill_script=str(FILL_PATH), fill_script_sha256=sha256(FILL_PATH),
                      container_script_sha256=sha256(HERE / 'dqxis_seed_in_container.py'),
                      inventory_script_sha256=sha256(HERE / 'dqxis_inventory_in_container.py'), main=str(MAIN_NSO),
                      main_sha256=(inv.get('main') or {}).get('sha256'),
                      romfs_sha256=(inv.get('romfs') or {}).get('sha256'),
                      shader_split_map_sha256=(inv.get('oracle') or {}).get('shader_map_sha256')),
        events=events)
    (BUILD / 'seed-report.json').write_text(json.dumps(rep, indent=1))
    say(f'seed: {seed} {seed.stat().st_size / 2**20:.1f} MiB, {count} files, sha256 {rep["seed"]["sha256"]}')


def restore(a):
    tar = BUILD / f'loose-{VERSION}.tar'
    rep = json.loads((BUILD / 'seed-report.json').read_text()) if (BUILD / 'seed-report.json').is_file() else {}
    if not tar.is_file() or sha256(tar) != (rep.get('loose_tar') or {}).get('sha256'):
        say(f'restore: {tar} is missing or not the one seed-report.json records'); return 1
    if volume_exists(a.volume):
        say(f'restore: the volume {a.volume} exists already'); return 1
    if a.dry_run:
        say(f'restore: would untar {tar} into {a.volume}'); return 0
    subprocess.run(['docker', 'volume', 'create', a.volume], capture_output=True, env=ENV)
    code, tail = run_container(a, f'{run_name(a)}-restore', [vol(a), (BUILD, '/in', True)], {}, IMAGE,
                               ['sh', '-c', f'mkdir -p /work/seed && tar -C /work/seed -xf /in/loose-{VERSION}.tar && test -f /work/seed/.ssa-done'],
                               stage='restore')
    log_event('restore', dict(code=code, volume=a.volume))
    say(f'restore: {tar.name} -> {a.volume} ' + ('done' if not code else f'FAILED ({code})'))
    if code:
        subprocess.run(['docker', 'volume', 'rm', '-f', a.volume], capture_output=True, env=ENV)
    return code


# ---------------------------------------------------------------- --fork and E3 --fill (Kirby's)

DEVICE_VARIANT = re.compile(r'^[0-9a-f]{64}-[0-9a-f]{12}$')


def fill_requests(req_dir):
    reqs, refused = [], []
    for p in sorted(Path(req_dir).glob('*.json')):
        try:
            rq = json.loads(p.read_text(encoding='utf-8'))
        except ValueError as e:
            refused.append(f'{p.name}: not JSON ({e})'); continue
        v = rq.get('variant') if isinstance(rq, dict) else None
        if not isinstance(v, str) or not DEVICE_VARIANT.match(v) or p.name != f'{v}.json':
            refused.append(f'{p.name}: not a request for <key>-<12 hex>'); continue
        if rq.get('stage') not in ('vs', 'ps', 'cs') or not isinstance(rq.get('code_hex'), str):
            refused.append(f'{p.name}: stage {rq.get("stage")!r} or no code'); continue
        if 'arch' in rq:
            refused.append(f'{p.name}: arch {rq.get("arch")!r} (an NVN1 request has none)'); continue
        if rq.get('depth_minus_w') is not DEPTH_MINUS_W:
            refused.append(f'{p.name}: depth_minus_w {rq.get("depth_minus_w")!r}, the seed has {DEPTH_MINUS_W}: '
                           f'translate the whole seed again (DQXIS_DEPTH_MINUS_W={int(bool(rq.get("depth_minus_w")))})'); continue
        reqs.append(rq)
    return reqs, refused


def add_variants(path, rows):
    path = Path(path)
    text = path.read_text(encoding='utf-8') if path.is_file() else ''
    have = {l.split('\t', 1)[0] for l in text.splitlines() if l and not l.startswith('#')}
    new = [r for r in rows if r[0] not in have]
    if new:
        if text and not text.endswith('\n'):
            text += '\n'
        text += ''.join('\t'.join(r) + '\n' for r in new)
        tmp = path.with_suffix(path.suffix + '.tmp')
        tmp.write_bytes(text.encode('utf-8')); os.replace(tmp, path)
    return new


def seed_identity_problems(a, build=None, volume=None):
    build = build or BUILD
    p = build / 'seed-report.json'
    if not p.is_file():
        return [f'{p} is missing: build the seed first (--all)']
    rep = json.loads(p.read_text())
    idt = rep.get('identity') or {}
    out = []
    volume = volume or a.volume
    if rep.get('volume') != volume:
        out.append(f'volume {volume}, but the seed of {build} was built on {rep.get("volume")}')
    if idt.get('translator_sha256') != sha256(XLATE):
        out.append(f'translator {XLATE} is not the seed\'s ({str(idt.get("translator_sha256"))[:12]}...)')
    if idt.get('xlate_env') != XLATE_ENV or idt.get('depth_minus_w') != DEPTH_MINUS_W:
        out.append(f'XLATE_ENV / depth_minus_w {XLATE_ENV} {DEPTH_MINUS_W} are not the seed\'s ({idt.get("xlate_env")} {idt.get("depth_minus_w")})')
    if idt.get('fill_script_sha256') != sha256(FILL_PATH):
        out.append(f'{FILL_PATH} is not the one the seed was built with')
    return out


def report_volume():
    p = BUILD / 'seed-report.json'
    return json.loads(p.read_text()).get('volume') if p.is_file() else None


FORK_FILES = ('plan/plan.json', 'main-translate.json', 'failures.json', 'check.json', 'spirv-val.txt', 'spirv-opt.txt', 'audit.json',
              'classify.json', 'attrint.json', 'attrint-locations.tsv', 'pairs.json', 'variants.json', 'logs/events.jsonl',
              'inventory/inventory.json', 'inventory/keys.tsv', f'shaders/{VERSION}/seed.vkpack', f'shaders/{VERSION}/sb-align.txt')
TREE_SUM = 'cd {0} && find . -type f -printf "%s %P\\n" | LC_ALL=C sort | sha256sum'


def fork(a, base):
    """mkw_seed.py fork: BASE's seed, its volume and its pack copied to --volume (new) and this build, so that E3 adds to the
    copy; refused unless E3 would fill BASE itself and BASE's volume has a finished seed and no fill journal"""
    base = Path(base).resolve()
    if base == BUILD:
        say(f'fork: {base} is this build (DQXIS_SEED_BUILD): fork into another one'); return 1
    p = base / 'seed-report.json'
    if not p.is_file():
        say(f'fork: {p} is missing'); return 1
    rep = json.loads(p.read_text())
    src = rep.get('volume')
    if not src:
        say(f'fork: {p} names no volume'); return 1
    if (BUILD / 'seed-report.json').is_file():
        say(f'fork: {BUILD} already has a seed-report.json'); return 1
    if a.volume == src or volume_exists(a.volume):
        say(f'fork: the volume {a.volume} exists (or is the base\'s): name a new one'); return 1
    problems = seed_identity_problems(a, base, src)
    seed = base / 'shaders' / VERSION / 'seed.vkpack'
    if sha256(seed) != (rep.get('seed') or {}).get('sha256'):
        problems.append(f'{seed} is not the seed its report names ({str((rep.get("seed") or {}).get("sha256"))[:12]}...)')
    r = subprocess.run(docker_args(f'{run_name(a)}-fkchk', [(src, '/from', True)], {}, IMAGE, ['sh', '-c',
                       f'test -d /from/seed/{VERSION} && test -f /from/seed/.ssa-done && ! ls /from/journal/*/journal.json >/dev/null 2>&1']),
                       capture_output=True, env=ENV)
    if r.returncode:
        problems.append(f'the volume {src} has no finished seed (.ssa-done) or keeps a fill journal')
    if problems:
        for t in problems:
            say(f'fork refused: {t}')
        return 1
    if a.dry_run:
        say(f'fork: would copy {src} -> {a.volume} and {base} -> {BUILD} (dry run)'); return 0
    t0 = time.monotonic()
    r = subprocess.run(['docker', 'volume', 'create', a.volume], capture_output=True, text=True, env=ENV)
    if r.returncode:
        say(f'docker volume create {a.volume}: {r.stderr.strip()}'); return 1
    sums = f'{TREE_SUM.format("/from")}; {TREE_SUM.format("/to")}'
    code, tail = run_container(a, f'{run_name(a)}-fork', [(src, '/from', True), (a.volume, '/to', False)], {}, IMAGE,
                               ['sh', '-c', f'cp -a /from/. /to/ && {sums}'], stage='fork')
    got = [l.split()[0] for l in tail if re.fullmatch(r'[0-9a-f]{64}\s+-', l.strip())]
    if code or len(got) != 2 or got[0] != got[1]:
        subprocess.run(['docker', 'volume', 'rm', '-f', a.volume], capture_output=True, env=ENV)
        say(f'fork: copying {src} to {a.volume} failed (exit {code}, file lists {got}); the new volume removed'); return 1
    for rel in FORK_FILES + tuple(f.name for f in base.glob('fill-fill*.json')):
        if (base / rel).is_file():
            (BUILD / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(base / rel, BUILD / rel)
    rep.update(build=str(BUILD), volume=a.volume, forked_from=dict(build=str(base), volume=src, seed_sha256=rep['seed']['sha256'],
                                                                  files=got[0], time=time.strftime('%Y-%m-%d %H:%M:%S')))
    rep['seed']['path'] = str(BUILD / 'shaders' / VERSION / 'seed.vkpack')
    (BUILD / 'seed-report.json').write_text(json.dumps(rep, indent=1))
    log_event('fork', dict(rep['forked_from'], seconds=round(time.monotonic() - t0)))
    say(f'fork: {src} -> {a.volume}, {base} -> {BUILD} (seed {rep["seed"]["sha256"][:16]}...) in {time.monotonic() - t0:.0f} s')
    return 0


def fill(a, req_dir):
    """E3 (Kirby's): journal, translate, spirv-val + SSA, rows, pack; a failure after the journal rolls the volume back"""
    reqs, refused = fill_requests(req_dir)
    tag = 'fill' + time.strftime('%Y%m%d-%H%M%S')
    say(f'fill {tag}: {len(reqs)} requests from {req_dir}, {len(refused)} refused')
    for r in refused[:20]:
        print('  refused', r)
    res = dict(tag=tag, time=time.strftime('%Y-%m-%d %H:%M:%S'), volume=a.volume, requests=len(reqs), refused=refused, code=None,
               translated=[], failed={}, invalid=[], shadowed=[], in_seed=[], variants_added=[], seed_sha256=None, rolled_back=None)

    def done(code, last=True):
        res['code'] = code
        for f in (BUILD / f'fill-{tag}.json', *([BUILD / 'fill-last.json'] if last else [])):
            f.write_text(json.dumps(res, indent=1))
        return code

    def undo(why):
        code, last, _ = ctr(a, 'frb', ['fill-rollback', tag])
        res['rolled_back'] = json.loads(last) if code == 0 else f'FAILED: {last}'
        say(f'fill {tag}: {why}; ' + (f'the seed on {a.volume} rolled back ({last})' if code == 0 else f'ROLLBACK FAILED ({last}): build the seed again'))
        return done(1)
    if a.dry_run:
        say(f'fill: would translate {len(reqs)} requests into {a.volume}:{VSEED} (dry run)'); return 0
    if not reqs:
        return done(0 if not refused else 1)
    problems = seed_identity_problems(a)
    if problems:
        res['refused_fill'] = problems
        for p in problems:
            say(f'fill refused: {p}')
        return done(1)
    r = subprocess.run(docker_args(f'{run_name(a)}-fcheck', [vol(a)], {}, IMAGE, ['sh', '-c', f'test -d {VSEED} && test -f /work/seed/.ssa-done']),
                       capture_output=True, env=ENV)
    if r.returncode:
        say(f'fill: the volume {a.volume} has no finished seed ({VSEED}, .ssa-done): --restore it first'); return done(1)
    pdir = BUILD / 'plan-fill'
    write_plan(pdir, tag, None, dict(source=str(req_dir)), units=1, reqs=reqs)
    code, last, _ = ctr(a, 'fbg', ['fill-begin', tag], [(pdir, '/in/plan', True)])
    if code:
        say(f'fill-begin failed: {last}'); return done(1)
    if translate(a, pdir, tag, fresh=False, containers=max(1, len(reqs) // 200)):
        return undo('translation failed')
    tr = json.loads((BUILD / f'{tag}-translate.json').read_text())
    res.update(translated=tr['done'], failed=tr['errors'])
    stage_of = {rq['variant']: rq['stage'] for rq in reqs}
    answers_of = {rq['variant']: ';'.join(f'{k}:{s}={v if not isinstance(v, dict) else v.get("type", "") + ("/" + v["fmt"] if v.get("fmt") else "")}'
                                          for k in ('attr', 'fout', 'img', 'tex') for s, v in sorted((rq.get(k) or {}).items(), key=lambda kv: int(kv[0])))
                  for rq in reqs}
    fin = {}
    if tr['done']:
        (pdir / 'modules.txt').write_bytes(''.join(f'{v}.spv\n' for v in tr['done']).encode())
        if check(a, 'modules.txt', pdir, tag=tag):
            return undo('spirv-val / SSA failed')
        code, last, _ = ctr(a, 'ff', ['fill-finish', '/in/plan/modules.txt'], [(pdir, '/in/plan', True)])
        if code:
            return undo(f'fill-finish failed: {last}')
        fin = json.loads(last)
        res.update(invalid=sorted(v for v, f in fin.items() if f['status'] == 'invalid'),
                   shadowed=sorted(v for v, f in fin.items() if f['status'] == 'shadowed'),
                   in_seed=sorted(v for v, f in fin.items() if f['status'] == 'listed'))
    if res['in_seed']:
        done(None, last=False)
        if pack(a, export=True):
            return undo('the pack failed (seed.vkpack may be partly written: pack again after the rollback)')
        res['seed_sha256'] = sha256(BUILD / 'shaders' / VERSION / 'seed.vkpack')
        rows = [(v, stage_of.get(v, '?'), answers_of.get(v, ''), fin[v]['sha1']) for v in res['in_seed']]
        res['variants_added'] = [r[0] for r in add_variants(a.fill_variants, rows)]
    code, last, _ = ctr(a, 'fcm', ['fill-commit', tag])
    if code:
        say(f'fill-commit: {last} (the journal stays on the volume)')
    say(f'fill {tag}: {len(res["translated"])} translated, {sum(len(v) for v in res["failed"].values())} failed; {len(res["in_seed"])} in the '
        f'seed, {len(res["shadowed"])} covered by an earlier row, {len(res["invalid"])} invalid; {len(res["variants_added"])} rows added to {a.fill_variants}')
    return done(0)


# ---------------------------------------------------------------- --all

def run_all(a):
    t0 = time.monotonic()
    if plan(a):
        return 1
    if a.dry_run:   # --plan writes nothing in a dry run (no game-derived file): the later stages have nothing to read
        say('--all --dry-run: the inventory and its gates were checked, no request was written and nothing ran')
        return 0
    if translate(a, BUILD / 'plan', 'main', fresh=not a.resume):
        return 1
    if check(a):
        return 1
    if classify(a):
        say('classify: an unclassified failure (see classify.json); the seed goes on, the step fails the build')
        a.failed_steps.append('classify')
    if not a.sample:
        if attrint(a):
            say('variants: the list is not complete; the seed goes on without it'); a.failed_steps.append('attrint')
        elif variants(a, FILL_VARIANTS):
            say('variants: not complete (see variants.json)'); a.failed_steps.append('variants')
        if pairs(a):
            a.failed_steps.append('pairs')
    if pack(a, export=not a.no_export):
        return 1
    if not a.dry_run:
        log_event('all', dict(seconds=round(time.monotonic() - t0), failed_steps=a.failed_steps))
    say(f'all in {time.monotonic() - t0:.0f} s' + (f'; steps that failed: {a.failed_steps}' if a.failed_steps else ''))
    return 1 if a.failed_steps else 0


def positive(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError('must be 1 or more')
    return n


def env_int(name):
    return int(os.environ[name]) if os.environ.get(name) else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for s in ('plan', 'translate', 'collect', 'check', 'audit', 'classify', 'attrint', 'pairs', 'pack', 'export', 'restore', 'all'):
        ap.add_argument(f'--{s}', action='store_true')
    ap.add_argument('--variants', metavar='TSV')
    ap.add_argument('--fill', metavar='DIR', help='E3: the device shader requests in DIR into the seed on the volume')
    ap.add_argument('--fill-variants', metavar='TSV', default=str(FILL_VARIANTS), help='E3 adds the new variants here (default %(default)s)')
    ap.add_argument('--fork', metavar='BUILD', help='copy the seed of BUILD (its volume and pack) to --volume and DQXIS_SEED_BUILD first')
    ap.add_argument('--sample', type=int, default=0)
    ap.add_argument('--inv-jobs', type=int, default=0, metavar='N',
                    help='S1: walk only the first N jobs (a partial inventory; gate 3 then fails on the counts)')
    ap.add_argument('--inv-reuse', action='store_true',
                    help='S1: re-take the census/facts/witness over the walk already in <build>/inventory instead of '
                         'walking again (the walk\'s counts are carried forward); re-check a corrected gate rule cheaply')
    ap.add_argument('--volume')
    ap.add_argument('--clean', action='store_true', help='remove the volume at the end')
    ap.add_argument('--no-export', action='store_true', help='--all without the loose tar')
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--containers', type=positive, default=env_int('DQXIS_SEED_CONTAINERS'))
    ap.add_argument('--services', type=positive, default=env_int('DQXIS_SEED_SERVICES'))
    ap.add_argument('--jobs', type=positive, default=env_int('DQXIS_SEED_JOBS'))
    a = ap.parse_args(argv)
    a.failed_steps = []
    if a.fork and not a.volume:
        sys.exit('--fork needs --volume (a new volume for the copy)')
    if not a.volume:
        a.volume = os.environ.get('DQXIS_SEED_VOLUME') or ((a.fill or a.restore) and report_volume()) or 'dqxis-seed-work'
    global DRY
    DRY = a.dry_run
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    BUILD.mkdir(parents=True, exist_ok=True); (BUILD / 'logs').mkdir(exist_ok=True)
    if not a.volume.startswith('dqxis-seed-'):
        sys.exit('the volume name must start with dqxis-seed- (the cleanup only touches that prefix)')
    try:
        if a.all:
            return run_all(a)
        if a.plan and plan(a):
            return 1
        if a.translate and translate(a, BUILD / 'plan', 'main', fresh=not a.resume):
            return 1
        if a.collect and not a.translate and collect_reports(a, BUILD / 'plan', 'main'):
            return 1
        if a.check and check(a):
            return 1
        if a.audit and not a.check and audit(a):
            return 1
        if a.classify and classify(a):
            return 1
        if a.attrint and attrint(a):
            return 1
        if a.variants and variants(a, a.variants):
            return 1
        if a.pairs and pairs(a):
            return 1
        if (a.pack or a.export) and pack(a, export=a.export):
            return 1
        if a.fork and fork(a, a.fork):
            return 1
        if a.restore and restore(a):
            return 1
        if a.fill and fill(a, a.fill):
            return 1
        return 0
    finally:
        if not a.dry_run:
            cleanup(a, a.clean)


if __name__ == '__main__':
    sys.exit(main())
