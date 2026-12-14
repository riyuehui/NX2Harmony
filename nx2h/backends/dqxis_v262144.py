"""DRAGON QUEST XI S 1.0.4 (01006C300E9F0000, update v262144, NintendoSDK 7.3.2, NVN1): this port's scripts (the UO
backend project copied for this game, its native-harmonyos/dqxis/ scripts), in the order they were run by hand. A Switch 1
game on Kirby Star Allies' host; its shader translator is Z-A's NVN1 one, its shader seed a fork of UO's (the LZ5 paks
read with nxnative's uepak.py). Unreal Engine 4.18.3 (JackGame). Its status is games.tsv's.

  inputs   the game's card image (.xci) holding the base game and the 1.0.4 update (the "1G+1U+5D" card: base, update and
           five DLCs) and prod.keys. The scanner knows a card only by its file name's [01006C300E9F0000] tag; a [v262144]
           tag is not needed (the hashes decide below). The card carries no system fonts (see fonts)
  fonts    not taken from a card here (this card's update partition carries no system NCAs): prepared/dqxis/shared-fonts
           holds the six nn::pl shared fonts as BFTTF stand-ins wrapped from one TrueType face of this PC, as the UO port
           did (_uo_work/make_shared_fonts.py; this PC has no firmware dump), so nx2h/fonts.py is not run. The step only
           checks them; without them the build stops and says where real ones come from (the player's own other card image
           or firmware dump)
  inspect  native-harmonyos/dqxis/inspect_xci_dqxis.py <card> --keys --out prepared/dqxis --reference <totk-android>, on a PC
           Python with cryptography: prepared/dqxis/{base,update}/exefs, control/, xci-inventory.json, control.json (last);
           then update/exefs against the port's assets/expected-dqxis-v262144.json (build IDs, every file's SHA-256) and
           base/exefs against its base_exefs_sha256
  merge    native-harmonyos/dqxis/merge_dqxis.sh in python:3.14 with the mounts its header names: the totk-android checkout
           (/android, read-only), the keys' folder (/keys, read-only), a folder whose only .xci is the card (/base,
           read-only: the card's own folder, else a hard link or a copy in prepared/nx2h-stage/card), prepared/dqxis (/work:
           the pinned hactool's source and build, the merge's temporary files and the RomFS, on the backend's drive), the
           project (/repo, read-only) and two Docker volumes: its Python environment (/venv) and the card's copy hactool
           reads in 4 KiB pieces (/xci; the script removes the copy after a verified merge, the volume goes too). hactool
           comes from GitHub and pip from the fastest package index (PIP_INDEX_URL; PyPI's own on a second try) ->
           prepared/dqxis/romfs/{romfs.bin, index.json}. Unlike Kirby's, assets/expected-dqxis-v262144.json records no RomFS yet
           (the port's UE4 pak handling is not written): this merge only checks a record when the file has one, else the merged
           image and its index stay local
  rewrite  native-harmonyos/dqxis/rewrite_dqxis.py in nativegames-tools:1 (main, subsdk0, sdk): --skip-equiv
           when the expected file records all three modules' Darwin images (the images are reproduced, and the emulator
           equivalence check is not run again: it passed on those very images when they were recorded); otherwise --record,
           which writes the Darwin image hashes into assets/expected-dqxis-v262144.json (a local record: nothing is
           downloaded) and runs the equivalence check on them, as the port's own builds did. A rewrite never runs on
           another game's images: the ExeFS is checked first
  guest    native-harmonyos/prepare_guest.py dqxis262144 (prepare_guest.sh's DQXIS branch, no shell on the PC): one
           nativegames-tools:1 run exports main with game_patches_dqxis.c (TOTK_EXPORT_DQXIS=1) and writes the runtime tables
           (dqxis/prepare_runtime_dqxis.py: three modules, the dqxis262144 mark), then gen_embed_ohos.py ... dqxis262144 and
           game_data_ohos.py (romfs-config.txt, shared-fonts.txt, romfs/runtime-index.bin)
  xlate    Z-A's NVN1 translator: the Z-A backend's when it was built from the same sources (build_xlate.sh,
           xlate_edits.py), else native-harmonyos/xlate/build_xlate.sh in dotnet/sdk:10.0-noble-aot as za_202.py builds
           it -> artifacts/xlate-ohos/totk_xlate
  seed     1 SPIRV-Cross: another backend's (the same pin), else built in python:3.14
           2 native-harmonyos/dqxis/dqxis_seed.py --all --clean on a PC Python with lz4 (not -I: lz4 may sit in the user's
             site-packages): S1's inventory (nxnative's shader_split.py / uepak.py with the game's own nxnative profile
             dm/games/01006C300E9F0000: 38,892 unique shaders, 4,654 VS / 33,981 PS / 234 CS / 23 GS, in the LZ5 paks and
             the engine's GlobalShaderCache) and its nine
             gates, the translation in python:3.14 workers on the Docker volume dqxis-seed-nx2h (removed at the end; not the
             hand runs' dqxis-seed-work), spirv-val, SSA and the audits in nativegames-tools:1, the classification, the
             attrint variants, the pairs, the pack and the loose export -> prepared/dqxis/seed-build/shaders/dqxis262144/
             {seed.vkpack, sb-align.txt} and seed-build/seed-report.json. The lists it would write into its own folder are
             copies in seed-build (DQXIS_VARIANTS made again from the tracked list each run, DQXIS_FAILURES_TSV, DQXIS_SIGNOFF), so
             a build leaves the backend as it is. --all packs and exits 1 when a later stage failed: done means exit 0,
             the report's pack, and variants.json with nothing missing, unlisted, not chosen or default lost
  deps     libopus / libvpx / libdav1d: the package's prebuilt ones (prebuilt-ohos), else another backend's, else built.
           build_ohos.py links all three; this game's cutscenes are VP9 + dual 6-channel Vorbis (libvpx + stb_vorbis),
           dav1d is linked but not used by them
  libs     native-harmonyos/build_ohos.py --gpu vk --version dqxis262144 --guest prepared/dqxis/embed
  hap, install, push   common.py; push as dqxis/push_dqxis.ps1 -GameData -Fonts -RomFS -Seed sends them (files/game-dqxis,
           files/game-dqxis/fonts, files/android/shaders/dqxis262144), the app stopped first (it maps the RomFS and the seed)
The scripts run without the hand runs' own switches (every DQXIS_* and KSA_* of the environment: other folders, translator,
volume, the benchmark gates; TOTK_SHARED_FONTS); the ones this file sets name this backend's own places. Before the first
step the totk-android checkout is checked (za_202.upstream_ready). Every step whose output is there is skipped, so a stopped
build continues where it stopped."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from .. import config
from .. import mirrors
from .. import proc
from . import ksa_v327680 as ksa
from . import oot_v131072
from . import za_202
from .common import docker_path

D2R = za_202.D2R                             # nativegames-tools:1, from the port's tools/docker/d2r.Dockerfile
VER = "dqxis262144"   # the port's name for this version: build_ohos.py --version, prepare_guest.py, the seed folder
MODULES = ("main", "subsdk0", "sdk")   # runtime/loader.c names[NM] under TOTK_GAME_DQXIS: subsdk0 is NintendoSDK_movie
EXPECTED = "assets/expected-dqxis-v262144.json"
PROFILE = "dm/games/01006C300E9F0000"   # nxnative's profile of the game: the seed's inventory gate reads game.tsv
NXNATIVE_FILES = ("dm/gfx/tools/shader_split.py", "dm/gfx/tools/uepak.py", f"{PROFILE}/game.tsv")   # what dqxis_seed.py imports or reads (uepak.py: the LZ5 paks)
VARIANTS = f"{VER}-variants.tsv"        # native-harmonyos/dqxis/<this>: the tracked variants list
FAILURES = f"{VER}-xlate-failures.tsv"  # native-harmonyos/dqxis/<this> (dqxis_seed.py --classify); here a copy in seed-build
SIGNOFF = f"{VER}-xlate-signoff.tsv"    # native-harmonyos/dqxis/<this> (dqxis_seed.py --classify reads it); a copy in seed-build
# Python packages on the PC, as (import names, any one of them | ..., pip name)
CRYPTOGRAPHY = ksa.CRYPTOGRAPHY         # inspect_xci_dqxis.py (totk-android's NCA readers)
# dqxis_seed.py's S1 needs no PC package: the pak walk and the game's LZ5 decoder run in nativegames-tools:1 (unicorn,
# capstone, lz4 are there). The host half is standard library only.
# Docker volumes: dqxis_seed.py's work volume (it takes dqxis-seed-* only; not the hand runs' dqxis-seed-work, whose seed the
# device fills of a hand build fork from) and merge_dqxis.sh's /venv and /xci
SEED_VOLUME = "dqxis-seed-nx2h"
MERGE_VENV = "nx2h-dqxis-venv"
MERGE_XCI = "nx2h-dqxis-xci"
# variants.json lists that must be empty, with what they mean (dqxis_seed.py variants() fails on all of them; a refused,
# shadowed or invalid row never reaches the seed, and then the tracked-list check below fails instead)
VARIANT_FAILS = {"missing": "不在种子里", "unlisted": "没登记在 .vv 里", "not_chosen": "运行时选不到",
                 "default_lost": "默认变体因此选不到"}
# the Z-A backend's translator is this one when these sources are the same (build_xlate.sh reads xlate_edits.py)
XLATE_SOURCES = ksa.XLATE_SOURCES
SPIRV_CROSS_FROM = ksa.SPIRV_CROSS_FROM + (("ksa_v327680", "prepared/ksa/seed-build/spirv-cross/spirv-cross"),
                                           ("sw5_v196608", "prepared/sw5/seed-build/spirv-cross/spirv-cross"),
                                           ("uo_v262144", "prepared/uo/seed-build/spirv-cross/spirv-cross"))


class Backend(ksa.Backend):
    key = "dqxis_v262144"
    title_id = "01006C300E9F0000"
    name = "勇者斗恶龙XI S"
    version = "1.0.4"
    update = "v262144"
    slug = "dqxis"
    log_name = "dqxis"
    # prepared/dqxis after a full build: the game files about 15 GB (base and update ExeFS, control data), the merged RomFS
    # about 14 GB, the seed folder with its loose export a few GB more, plus the merge's temporary update NCA and image
    # beside the RomFS (merge_dqxis.sh wants room for both) and the two Docker volumes
    disk_gb = 60
    # rewrite_dqxis.py runs the emulator equivalence check when the expected file has no recorded Darwin images yet (--record,
    # the first build: about as long as it takes) or when a pass is not remembered: unicorn. _seed_tools adds it to an
    # image built without it, as SW5's rewrite does; the seed's spirv-val / spirv-opt come the same way
    tools_py = (("unicorn", "unicorn==2.1.4"),)

    def __init__(self, ev, hdc):
        super().__init__(ev, hdc)
        u = self.dqxis = self.prep / "dqxis"
        self.exefs = u / "update" / "exefs"
        self.base_exefs = u / "base" / "exefs"
        self.rewritten = u / "rewrite" / "rewritten"
        self.game_data = u / "game-data"
        self.romfs = u / "romfs"
        self.fonts = u / "shared-fonts"
        self.embed = u / "embed"
        self.seed_build = u / "seed-build"
        self.seed = self.seed_build / "shaders" / VER
        self.spirv_cross = self.seed_build / "spirv-cross" / "spirv-cross"
        self.variants = self.seed_build / VARIANTS
        self.xlate = self.root / "artifacts" / "xlate-ohos" / "totk_xlate"
        # the OoT places that are not this game's (no NUP, no plain NSOs, no mesh, step notes or Ampere translator): None,
        # so an OoT step taken by mistake fails at once instead of writing into prepared/oot. No shader-split either: this
        # game's shaders are inline in the RomFS paks, and the oracle tables are nxnative's own (dm/games/<title>), which
        # dqxis_seed.py reads by default -- pointing DQXIS_SPLIT at a folder that does not exist would silently skip gate 9
        self.part = self.plain = self.split = self.mesh = self.notes = self.xlate_src = self.oot = None

    # ---------- what is there ----------
    def _packed(self) -> bool:
        return (self.seed / "seed.vkpack").is_file() and (self.seed / "sb-align.txt").is_file()

    def _seed_ok(self) -> bool:
        return self._packed() and self._variants_ok()[0]

    def _done(self) -> dict:
        """Each step's product, from file checks only; the ExeFS hashes (_modules_ok, _base_ok) are checked in prepare()
        only."""
        g = self.game_data
        seed = self._seed_ok()
        return {
            "fonts": (self.fonts / "manifest.json").is_file(),
            "inspect": self._inspected(),
            "merge": self._romfs_ok(),
            "rewrite": self._rewrite_ok(),
            "guest": self._guest_current() and all((g / f).is_file() for f in
                                                   ("runtime-tables.bin", "romfs-config.txt", "shared-fonts.txt"))
                     and (self.romfs / "runtime-index.bin").is_file(),
            "xlate": self.xlate.is_file() and self.xlate.with_name("totk_xlate.sha256").is_file(),   # the hash last
            "seed_spirvcross": seed or self.spirv_cross.is_file(),
            "seed": seed,
            "deps": self.opus.is_file() and self.vpx.is_file(),
            "dav1d": self.dav1d.is_file(),
        }

    def _inspected(self) -> bool:
        """inspect_xci_dqxis.py writes control.json after the two ExeFS folders."""
        return (self.dqxis / "control.json").is_file() and (self.exefs / "main").is_file() \
            and (self.base_exefs / "main").is_file()

    def _expected_ids(self) -> dict:
        """assets/expected-dqxis-v262144.json: build_id, exefs_sha256 (the update), base_exefs_sha256, rewritten_sha256,
        image (the segment layout rewrite_dqxis.py checks)."""
        if self._expected is None:
            try:
                self._expected = json.loads((self.root / EXPECTED).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._expected = {}
        return self._expected

    def _base_ok(self) -> bool:
        """The base card's ExeFS (inspect_xci_dqxis.py's base/exefs) is the one the port recorded (base_exefs_sha256)."""
        want = self._expected_ids().get("base_exefs_sha256") or {}
        return bool(want) and all((self.base_exefs / n).is_file() and oot_v131072.sha256(self.base_exefs / n) == h
                                  for n, h in want.items())

    def _modules_ok(self) -> bool:
        """The update's ExeFS (build IDs, every file's SHA-256: the OoT check) and the base card's."""
        return super()._modules_ok() and self._base_ok()

    def _romfs_ok(self) -> bool:
        """merge_xci_dqxis.py's RomFS: romfs.bin and its index.json (the reference's merge writes both into a temporary folder
        and renames it into place). The expected file records the merged image's size, SHA-256 and file count under the names
        Kirby's does (romfs_size, romfs_sha256, files), and the index's own SHA-256 besides: all of them are checked, so an
        index rewritten after the merge is not taken for the recorded one. Without a record the merge's own index is checked
        instead (status pass, the image's size, a SHA-256 and its file list)."""
        want = self._expected_ids().get("romfs") or {}
        try:
            r = json.loads((self.romfs / "index.json").read_text(encoding="utf-8"))
            size = (self.romfs / "romfs.bin").stat().st_size
        except (OSError, ValueError):
            return False
        if want:
            if not (r.get("status") == "pass" and size == want.get("romfs_size") == r.get("romfs_size")
                    and r.get("romfs_sha256") == want.get("romfs_sha256")
                    and len(r.get("files") or []) == want.get("files")):
                return False
            ih = want.get("index_sha256")
            if ih:
                try:
                    got = hashlib.sha256((self.romfs / "index.json").read_bytes()).hexdigest()
                except OSError:
                    return False
                if got != ih:
                    return False
            return True
        return r.get("status") == "pass" and size == r.get("romfs_size") and bool(r.get("romfs_sha256")) \
            and bool(r.get("files"))

    def _rewrite_ok(self) -> bool:
        """rewrite_dqxis.py's phase12-validation.json (written last) passed, on this game's ExeFS, with the recorded Darwin
        images (what --skip-equiv rests on; prepare_runtime_dqxis.py checks it again). The first build records them: a report
        without the expected file's three entries is not a finished rewrite."""
        try:
            r = json.loads((self.rewritten / "phase12-validation.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        e = self._expected_ids()
        want, rec = e.get("exefs_sha256") or {}, e.get("rewritten_sha256") or {}
        got, darwin = r.get("module_file_sha256") or {}, r.get("darwin_image_sha256") or {}
        return r.get("status") == "pass" and r.get("rom_version") == self.update and bool(want) and bool(rec) \
            and all(got.get(f"exefs/{m}") == want.get(m) and darwin.get(m) == rec.get(f"{m}.patched.bin") for m in MODULES)

    def _guest_current(self) -> bool:
        """The guest sources come from main's exported text, and that from today's patches and rewrite (prepare_guest.py
        compiles game_patches_dqxis.c with export_text.c)."""
        x0, mod = self.dqxis / "x0" / "main.x0.bin", self.embed / "guest_modules.c"
        if not (x0.is_file() and mod.is_file()):
            return False
        nh = self.root / "native-harmonyos"
        sources = [nh / "overlay/runtime/game_patches_dqxis.c", nh / "tools/export_text.c", self.rewritten / "phase12-validation.json"]
        newest = max((p.stat().st_mtime for p in sources if p.is_file()), default=0)
        return x0.stat().st_mtime >= newest and mod.stat().st_mtime >= x0.stat().st_mtime

    def _tracked(self, name: str) -> Path:
        return self.root / "native-harmonyos" / "dqxis" / name

    def _variants_ok(self) -> tuple:
        """(True, '') when dqxis_seed.py's variants.json (its --variants pass of this run; the seed step removes an earlier
        one first) lists nothing missing, unlisted, not chosen or default lost, and every variant of the tracked list is in
        the seed (its sha1 map): the variants the tested seed had. Else (False, why)."""
        try:
            res = json.loads((self.seed_build / "variants.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False, "没有 variants.json：补翻变体一步没有跑完"
        bad = [f"{len(res[k])} 个{what}" for k, what in VARIANT_FAILS.items() if res.get(k)]
        if bad:
            return False, "、".join(bad)
        tracked = self._tracked(VARIANTS)
        try:
            want = {l.split("\t", 1)[0] for l in tracked.read_text(encoding="utf-8").splitlines()
                    if l.strip() and not l.startswith("#")}
        except OSError:
            return False, f"缺 {tracked}"
        lost = sorted(want - set(res.get("sha1") or {}))
        if lost:
            return False, f"受版本控制的变体表里有 {len(lost)} 个不在种子里（例如 {lost[0][:20]}…）"
        other = res.get("other") or []
        if other:   # the translator built on this PC is not byte-identical to the tested one: only counted
            self.ev.say(f"    {len(other)} 个补翻变体的模块和测试版的不同（本机构建的翻译器），只记录")
        return True, ""

    def needs_inputs(self) -> bool:
        """The card is read by the inspect and merge steps only; their products stay in prepared/dqxis."""
        return not (self._inspected() and self._romfs_ok())

    def needs_keys(self) -> bool:
        """prod.keys reads the card (inspect, merge) and nothing else: the shared fonts are stand-ins on this PC."""
        return self.needs_inputs()

    def needs_nxnative(self) -> bool:
        """The seed's inventory checks every shader against nxnative's profile of this game."""
        return not self._seed_ok()

    def pick_inputs(self, items) -> tuple:
        """The card image whose base is this game, whatever its version tag says (a card tagged with the 1.0.4 update
        first)."""
        def ours(it):
            return any(t.upper() == self.title_id and r == "base" for t, _, r in it.titles)
        cards = sorted((it for it in items if it.kind == "xci" and ours(it)),
                       key=lambda it: not any(r == "update" and v == self.update for _, v, r in it.titles))
        problems = []
        if not cards:
            other = sorted({it.kind for it in items if it.kind != "xci" and ours(it)})
            problems.append(f"缺勇者斗恶龙XI S（DRAGON QUEST XI S）的卡带镜像（.xci，含本体和 1.0.4 更新的 1G+1U+5D 卡带，"
                            f"文件名里要有 [{self.title_id}]）"
                            + (f"；{' / '.join('.' + k for k in other)} 这里还不支持，要未压缩的卡带镜像 .xci" if other else ""))
        return {"xci": cards[0].path if cards else None}, problems

    # ---------- what the steps need ----------
    def nxnative(self):
        """seedds/nxnative (MIT) with this game's profile (dm/games/01006C300E9F0000/game.tsv, and the shader_split.py /
        uepak.py the seed's inventory imports): NXNATIVE, nx2h.local.json "nxnative", else beside this app's checkout or the
        backend; None: not found."""
        if not self._nxnative:
            places = [os.environ.get("NXNATIVE"), config.local().get("nxnative")]
            places = [Path(p) for p in places if p] + [config.REPO.parent / "nxnative", self.root.parent / "nxnative"]
            self._nxnative = next((p for p in places if all((p / f).is_file() for f in NXNATIVE_FILES)), None)
        return self._nxnative

    def _need_nxnative(self):
        nx = self.nxnative()
        if not nx:
            self.ev.red(f"缺 nxnative 仓库（着色器种子要按它的 {PROFILE} 核对全部着色器）：" + self.nxnative_how())
        return nx

    def _dqxis_env(self) -> dict:
        """_env() plus what the port's scripts read: NXNATIVE, the image every step here uses (TOTK_D2R_IMAGE, which the
        backend's local.ohos.env would otherwise give prepare_guest.py), no .pyc beside the scripts (-B for the children
        too); first on PATH the Python of this build. Without the hand runs' own switches: every DQXIS_* of the environment,
        the copied project's UO_* and KSA_* (other folders, translator, volume, the benchmark gates) and TOTK_SHARED_FONTS;
        the steps set the ones they need to this backend's own."""
        env = self._env()
        for k in [k for k in env if k.upper().startswith(("DQXIS_", "UO_", "KSA_")) or k.upper() == "TOTK_SHARED_FONTS"]:
            env.pop(k)
        env["TOTK_D2R_IMAGE"] = D2R
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        nx = self.nxnative()
        if nx:
            env["NXNATIVE"] = str(nx)
        if config.python():
            env["PATH"] = str(Path(config.python()).parent) + os.pathsep + env.get("PATH", "")
        return env

    def _seed_env(self) -> dict:
        """dqxis_seed.py's places, all this backend's: the prepared folder, the update's main (the LZ5 decoder's image), the
        expected file, the translator (named, so a translator built here is taken), SPIRV-Cross, the volume and the copies of
        the lists it reads and writes (in the build folder: the tracked ones stay as they are). DQXIS_SPLIT is deliberately
        not set: the oracle tables are nxnative's game profile, which the script finds itself."""
        b = self.seed_build
        return dict(self._dqxis_env(), DQXIS_PREP=str(self.dqxis), DQXIS_MAIN=str(self.exefs / "main"), DQXIS_SEED_BUILD=str(b),
                    DQXIS_EXPECTED=str(self.root / EXPECTED), DQXIS_XLATE=str(self.xlate),
                    DQXIS_SPIRV_CROSS=str(self.spirv_cross), DQXIS_SEED_VOLUME=SEED_VOLUME,
                    DQXIS_VARIANTS=str(self.variants), DQXIS_FAILURES_TSV=str(b / FAILURES), DQXIS_SIGNOFF=str(b / SIGNOFF))
        # DQXIS_DEPTH_MINUS_W is not set: the nxnative profile records no depth_mode, so the script's provisional default
        # (true, near = -w) stands until a device run says otherwise

    # ---------- steps ----------
    def steps(self, inputs: dict, keys, library: list) -> list:
        """[(label, done, run)], the hand pipeline's order (native-harmonyos/dqxis); the fonts first, so where they come from
        is settled before the long steps."""
        d = self._done
        card = inputs.get("xci")
        return [
            ("系统字体（BFTTF 替身）", lambda: d()["fonts"], lambda: self._fonts_step(keys, library, card)),
            ("读卡带镜像：本体和 1.0.4 更新的程序", lambda: d()["inspect"], lambda: self._inspect(card, keys)),
            ("核对游戏模块", self._modules_ok, self._check_modules),
            ("合并本体和 1.0.4 更新的 RomFS", lambda: d()["merge"], lambda: self._merge(card, keys)),
            ("改写游戏代码（main / subsdk0 / sdk）", lambda: d()["rewrite"], self._rewrite),
            ("客体库、运行时表和游戏数据", lambda: d()["guest"], self._guest),
            ("着色器翻译器（Z-A 的 NVN1 版）", lambda: d()["xlate"], self._xlate),
            ("着色器 1/2：SPIRV-Cross", lambda: d()["seed_spirvcross"], self._spirv_cross_bin),
            ("着色器 2/2：整份翻译、校验、补翻变体并打包", lambda: d()["seed"], self._seed),
            ("第三方静态库 libopus / libvpx", lambda: d()["deps"], self._deps),
            ("第三方静态库 dav1d（链接需要）", lambda: d()["dav1d"], self._dav1d),
        ]

    def _fonts_step(self, keys, library, card=None) -> bool:
        """No nx2h/fonts.py for this port: the six nn::pl shared fonts in prepared/dqxis/shared-fonts are BFTTF stand-ins
        wrapped from one TrueType face of this PC, as the UO port's were (_uo_work/make_shared_fonts.py; this card's update
        partition carries no system NCAs and this PC has no firmware dump). Missing: generate them the same way into this
        folder, or take real ones from the player's own other card image or firmware dump."""
        self.ev.red(f"缺 {self.fonts}（六个 .bfttf 和 manifest.json）：勇者斗恶龙XI S后端的系统字体是用本机一个 TrueType 字体包出来的"
                    "替身（做法同圣兽之王后端 _uo_work/make_shared_fonts.py），不经过 nx2h 的字体步骤；需要真字体时，"
                    "从你自己的另一张卡带镜像（.xci，不必是这个游戏的）或你主机导出的固件里取，再放回这个文件夹")
        return False

    def _clear_inspect(self) -> None:
        """inspect_xci_dqxis.py's products (it keeps an ExeFS folder it finds, so a stopped or wrong one goes first)."""
        for d in ("base", "update", "control"):
            shutil.rmtree(self.dqxis / d, ignore_errors=True)
        for f in ("control.json", "xci-inventory.json", "control.romfs.tmp"):
            (self.dqxis / f).unlink(missing_ok=True)

    def _inspect(self, card, keys) -> bool:
        if not card:
            self.ev.red("要读的卡带镜像没找到（需要含本体和 1.0.4 更新的 .xci）")
            return False
        kf = self._keys_file(keys)
        py = self._py_with(CRYPTOGRAPHY, "读卡带镜像") if kf else ""
        if not py:
            return False
        self._clear_inspect()
        self.dqxis.mkdir(parents=True, exist_ok=True)
        # -B, not -I: cryptography may sit in the user's site-packages, and the readers come from the totk-android
        # checkout, which stays as it is
        if self._run("inspect", [py, "-B", "native-harmonyos/dqxis/inspect_xci_dqxis.py", str(card), "--keys", str(kf),
                                 "--out", "prepared/dqxis", "--reference", str(self.upstream())], env=self._dqxis_env())[0]:
            return False
        if not self._inspected():
            self.ev.red("读卡带镜像没有写出本体和更新的程序（看日志 inspect）")
            return False
        return True

    def _check_modules(self) -> bool:
        if self._modules_ok():
            return True
        e = self._expected_ids()
        if not e.get("build_id") or not e.get("exefs_sha256"):
            self.ev.red(f"后端 {self.root} 缺 {EXPECTED}（或读不出来）："
                        + ("把你手上那份完整的 NX2Harmony 重新完整解压到原处" if config.FROZEN
                           else "它是本仓库 backends/ 里的文件，用 git 恢复（git checkout -- backends）"))
            return False
        update_ok = oot_v131072.Backend._modules_ok(self)
        self._clear_inspect()   # so another card is read next time
        if not update_ok:
            self.ev.red(f"1.0.4 更新里的程序和 {EXPECTED} 对不上，不是 1.0.4（{self.update}）的勇者斗恶龙XI S更新：读出的文件已删除，"
                        "换含 1.0.4 更新的卡带镜像重新构建")
        else:
            self.ev.red(f"卡带镜像里的本体程序和移植时记录的不一致（改过的卡带？）：读出的文件已删除，换原版卡带镜像重新构建")
        return False

    # ---------- the card as a folder of its own (Kirby's staging; merge_dqxis.sh mounts a folder and takes its first *.xci) --
    def merge_command(self, base: Path, keys: Path, env: dict) -> list:
        """docker run of merge_dqxis.sh with the mounts its header names (an LF copy of it: a CRLF checkout stops dash)."""
        mounts = [(docker_path(self.upstream()), "/android", True), (docker_path(keys), "/keys", True),
                  (docker_path(base), "/base", True), (docker_path(self.dqxis), "/work", False), (MERGE_VENV, "/venv", False),
                  (MERGE_XCI, "/xci", False), (docker_path(self.root), "/repo", True)]
        args = ["docker", "run", "--rm"]
        for src, guest, ro in mounts:
            args += ["-v", f"{src}:{guest}" + (":ro" if ro else "")]
        for k, v in env.items():
            args += ["-e", f"{k}={v}"]
        return args + ["python:3.14"] + self._lf("/repo/native-harmonyos/dqxis/merge_dqxis.sh", [])

    def _merge(self, card, keys) -> bool:
        """merge_dqxis.sh (see the module's notes). A RomFS of another image there (merge_dqxis.sh keeps a romfs.bin it finds)
        goes first. A failed first try that got no further than the downloads (no hactool built) runs once more with PyPI's
        own index."""
        if not card:
            self.ev.red("要合并的卡带镜像没找到（需要含本体和 1.0.4 更新的 .xci）")
            return False
        kf = self._keys_file(keys)
        if not kf:
            return False
        if not self.upstream().is_dir():
            self.ev.red(za_202.missing_mount(self.upstream(), "/android"))
            return False
        if self.romfs.exists() and not self._romfs_ok():
            shutil.rmtree(self.romfs, ignore_errors=True)
            self.ev.say("    已有的 RomFS 和 1.0.4 不一致（或不完整），重新合并")
        if not self._ensure_base("python:3.14"):
            return False
        base = self._stage(Path(card))
        if not base:
            return False
        self.dqxis.mkdir(parents=True, exist_ok=True)
        hactool = self.dqxis / "src" / "hactool" / "hactool"
        pip = mirrors.pip_env(self.ev.say)   # {} unless an index answered faster than PyPI
        code = 1
        for i, env in enumerate([pip, {}] if pip else [{}]):
            if i:
                self.ev.say("    换 PyPI 官方源再试一次")
            code = self._run("merge" if not i else f"merge-{i + 1}", self.merge_command(base, kf.parent, env))[0]
            if code:
                # merge_dqxis.sh installs into /venv only when it has no Python yet: a half-made environment (pip stopped)
                # would stay broken in the volume, so it goes (made again next time, about a minute)
                proc.run(["docker", "volume", "rm", "-f", MERGE_VENV], capture_output=True)
            if not code or hactool.is_file():
                break   # done, or the downloads were: another package index would not help
        if code:
            # the card's copy in the volume is reused when its size matches: a bad copy (or a bad dump replaced by a good
            # one of the same size) would fail every later build the same way
            proc.run(["docker", "volume", "rm", "-f", MERGE_XCI], capture_output=True)
            if not hactool.is_file():
                self.ev.say("    合并要先从 GitHub 取 hactool 源码编译、从 Python 包源装几个包：多半是网络问题，网络好时重新构建"
                            "（已完成的步骤会跳过）")
            else:
                self.ev.say("    合并没有做成（或 hactool 校验卡带没通过）：卡带镜像可能不完整或已损坏（看日志 merge），"
                            "从你的主机重新导出一份完整的卡带镜像再构建；prod.keys 太旧也会这样")
            return False
        self._unstage(card)
        proc.run(["docker", "volume", "rm", "-f", MERGE_XCI], capture_output=True)   # merge_dqxis.sh removed the copy itself
        return True

    # ---------- the code, the guest, the translator ----------
    def _rewrite(self) -> bool:
        """--skip-equiv only for the images the expected file records; the first build is --record (it writes them there
        and runs the equivalence check on them). --record writes into the backend's assets/: this is a local record."""
        if not self._seed_tools():   # --record's equivalence check imports unicorn
            return False
        rec = self._expected_ids().get("rewritten_sha256") or {}
        args = ["--skip-equiv"] if all(f"{m}.patched.bin" in rec for m in MODULES) else ["--record"]
        ok = self._docker("rewrite", D2R, [(self.root, "/repo", False)],
                          ["python3", "/repo/native-harmonyos/dqxis/rewrite_dqxis.py", "--exefs",
                           "/repo/prepared/dqxis/update/exefs", "--out", "/repo/prepared/dqxis/rewrite"] + args)
        self._expected = None   # --record wrote the hashes (or the file changed): read it again
        return ok

    def _guest(self) -> bool:
        """prepare_guest.py dqxis262144: one nativegames-tools:1 run (the export and the runtime tables), then
        gen_embed_ohos.py and game_data_ohos.py with the same Python; no shell on the PC."""
        if not self._d2r():
            return False
        env = dict(self._dqxis_env(), TOTK_SHARED_FONTS=str(self.fonts))
        return self._run("guest", [config.python(), "-I", "native-harmonyos/prepare_guest.py", VER], env=env)[0] == 0

    def _xlate(self) -> bool:
        """Z-A's NVN1 translator (build_xlate.sh), not the Switch 2 one of the OoT backend."""
        return self._xlate_from_za() or za_202.Backend._xlate(self)

    def _spirv_cross_bin(self) -> bool:
        """Another backend's linux-x64 SPIRV-Cross (the same pin) when it has one, else built as za_202.py builds it."""
        self.spirv_cross.parent.mkdir(parents=True, exist_ok=True)
        for other, rel in SPIRV_CROSS_FROM:
            try:
                theirs = config.backend_root(other) / rel
            except KeyError:
                continue
            if theirs.is_file() and theirs.resolve() != self.spirv_cross.resolve():
                shutil.copy2(theirs, self.spirv_cross)
                self.ev.say(f"    复制自 {theirs}")
                return True
        snippet = ("set -e; SC=/repo/prepared/dqxis/seed-build/spirv-cross; mkdir -p $SC/obj; rm -rf $SC.src; "
                   f"git clone -q https://github.com/KhronosGroup/SPIRV-Cross.git $SC.src; git -C $SC.src checkout -q {za_202.SPIRV_CROSS}; "
                   "for f in main spirv_cfg spirv_cpp spirv_cross spirv_cross_parsed_ir spirv_cross_util spirv_glsl spirv_hlsl "
                   "spirv_msl spirv_parser spirv_reflect; do echo $f; done | xargs -P $(nproc) -I{} g++ -O3 -DNDEBUG -std=c++11 "
                   "-Wno-deprecated-declarations -c $SC.src/{}.cpp -o $SC/obj/{}.o; g++ $SC/obj/*.o -o $SC/spirv-cross")
        return self._docker("spirv-cross", "python:3.14", [(self.root, "/repo", False)], ["sh", "-c", snippet])

    def seed_command(self, py: str) -> list:
        return [py, "-B", "native-harmonyos/dqxis/dqxis_seed.py", "--all", "--clean"]

    def _seed(self) -> bool:
        """dqxis_seed.py --all on a fresh copy of the tracked variants list. An earlier run's pack, report and variants.json
        go first: this run's decide. --all packs and exits 1 when a later stage failed: exit 0, the report's pack and
        variants.json are checked here."""
        nx = self._need_nxnative()
        py = self._py_with([], "着色器种子") if nx else ""
        if not py:
            return False
        if not (self._seed_tools() and self._ensure_base("python:3.14")):
            return False
        tracked = self._tracked(VARIANTS)
        if not tracked.is_file():
            self.ev.red(f"缺 {tracked}：勇者斗恶龙XI S后端不完整，请用完整的 NX2Harmony 软件包")
            return False
        self.seed_build.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tracked, self.variants)   # this run's copy: --all rewrites it, never the tracked one
        signoff, kept = self._tracked(SIGNOFF), self.seed_build / SIGNOFF
        kept.unlink(missing_ok=True)
        if signoff.is_file():   # only read, but the build leaves the backend as it is: a copy too
            shutil.copyfile(signoff, kept)
        for f in (self.seed_build / "variants.json", self.seed_build / "seed-report.json", self.seed / "seed.vkpack",
                  self.seed / "sb-align.txt"):
            f.unlink(missing_ok=True)
        if self._run("seed", self.seed_command(py), env=self._seed_env())[0]:
            self.ev.red(f"着色器种子没有做成或有一步没通过（看日志 seed 末尾的 “steps that failed”，以及 {self.seed_build} 里的"
                        " variants.json、classify.json）：修好后重新构建（种子会整份重做）")
            return False
        ok, why = self._variants_ok()
        if not ok:
            self.ev.red(f"着色器种子的变体没有补齐（{why}）：看日志 seed 和 {self.seed_build / 'variants.json'}，"
                        "修好后重新构建（种子会整份重做）")
            return False
        try:
            rep = json.loads((self.seed_build / "seed-report.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rep = {}
        pack = self.seed / "seed.vkpack"
        if not pack.is_file() or (rep.get("seed") or {}).get("bytes") != pack.stat().st_size:
            self.ev.red("着色器种子的报告（seed-build/seed-report.json）和 seed.vkpack 对不上：看日志 seed，重新构建")
            return False
        self.ev.say(f"    种子 {pack.stat().st_size / 2 ** 20:.0f} MiB，{(rep.get('seed') or {}).get('entries', '?')} 项")
        return True

    def libs(self) -> bool:
        # the embed again when its paths are another PC's (common._embed_here: this build's module table, main, subsdk0 and sdk)
        if not self._embed_here("prepared/dqxis"):
            return False
        return self._run("libs", [config.python(), "-I", "native-harmonyos/build_ohos.py", "--gpu", "vk", "--version", VER,
                                  "--guest", "prepared/dqxis/embed"])[0] == 0

    def _embed_here(self, out: str) -> bool:
        """common.py's (sources pointing at another PC's or folder's images made again here), with gen_embed_ohos.py's
        version argument: without it the script takes Ocarina of Time's three modules and stops on this game's own table."""
        import re as _re
        out_dir = self.root / out
        s = out_dir / "embed" / "guest_images.S"
        if not s.is_file():
            return True   # nothing prepared yet: the guest step makes them
        paths = _re.findall(r'\.incbin "([^"]+)"', s.read_text(encoding="utf-8", errors="replace"))
        if all(Path(p).is_file() for p in paths):
            return True
        rewritten = out_dir / "rewrite" / "rewritten"
        if not rewritten.is_dir() or not (out_dir / "x0").is_dir():
            self.ev.red(f"客体库源码指向别的位置，又找不到改写后的模块重新生成：{out_dir}")
            return False
        self.ev.say("    客体库源码里的路径是别的电脑 / 文件夹的，按这里的位置重新生成")
        return self._run("embed", [config.python(), "-I", "native-harmonyos/gen_embed_ohos.py", str(rewritten),
                                   str(out_dir / "x0"), str(out_dir / "embed"), VER], cwd=self.root)[0] == 0

    # ---------- push ----------
    def push_list(self) -> list:
        """As dqxis/push_dqxis.ps1 -GameData -Fonts -RomFS -Seed sends them, in that order (game-dqxis first: install() waits for
        that folder; the runtime makes android/shaders/dqxis262144 at the same start)."""
        g, r = self.game_data, self.romfs
        out = [(g / f, f"game-dqxis/{f}") for f in ("runtime-tables.bin", "romfs-config.txt", "shared-fonts.txt")]
        out += [(f, f"game-dqxis/fonts/{f.name}") for f in sorted(self.fonts.glob("*.bfttf"))]
        out += [(r / f, f"game-dqxis/{f}") for f in ("runtime-index.bin", "romfs.bin")]
        out += [(self.seed / f, f"android/shaders/{VER}/{f}") for f in ("sb-align.txt", "seed.vkpack")]
        return out

    def push(self) -> bool:
        """push_dqxis.ps1 -Fonts wants all six: the runtime reads them when a language asks (on this PC they are stand-ins)."""
        n = len(list(self.fonts.glob("*.bfttf")))
        if n != 6:
            self.ev.red(f"{self.fonts} 里有 {n} 个系统字体文件（.bfttf），游戏要 6 个："
                        "这个后端用的是 BFTTF 替身，缺了就重新生成或从自己的卡带/固件取，然后重新构建")
            return False
        return super().push()   # the app stopped first (it maps the RomFS and the seed)
