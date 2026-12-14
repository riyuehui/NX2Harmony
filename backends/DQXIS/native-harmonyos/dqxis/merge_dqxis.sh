#!/bin/sh
# DRAGON QUEST XI S, data step: the card's base RomFS merged with its 1.0.4 update's BKTR patch by the pinned hactool (the
# reference's patched build, as NativeGames-harmonyos v143/merge_v143.sh builds it), every IVFC level verified. The card is
# the combined "1G+1U+5D" image: the base Program NCA and the update's (BKTR) sit in the same .xci, and merge_xci_dqxis.py
# hands the same file to both sides of the reference's merge (its update NCA copied out by offset).
# Unicorn Overlord's uo/merge_uo.sh with this game's scripts and one difference: assets/expected-dqxis-v262144.json records
# no RomFS yet (the port's UE4 pak handling is not written), so a merge only checks the record when the expected file has
# one and otherwise leaves the merged image and its index local; nothing is written to the project.
# Container: python:3.14 with /android (totk-android, read-only), /keys (prod.keys folder, read-only), /base (the XCI's
# folder, read-only), /work (prepared/dqxis), /venv (cached virtualenv), /xci (a Docker volume: hactool reads the base in
# 4 KiB pieces, slow through a Windows bind mount, so the XCI is copied into the volume in 16 MiB blocks first and the
# copy removed after a verified merge), /repo (the project, read-only).
set -eu
W=/work
mkdir -p "$W/src" "$W/logs"
if [ ! -x /venv/bin/python ]; then
  python3 -m venv /venv
  /venv/bin/pip install -q cryptography==50.0.2 lz4==4.4.5 capstone==5.0.9 nsz==5.0.0
fi
# The hactool build a stopped or earlier merge left in /work is reused (this project's hactool first comes from GitHub).
if [ ! -x "$W/src/hactool/hactool" ]; then
  /venv/bin/python - <<'EOF'
import sys
from pathlib import Path
sys.path.insert(0, '/android')
import build_app as b
src = Path('/work/src/hactool')
b.git_fetch(*b.HACTOOL, src, Path('/work/logs/fetch-hactool.log'))
b.patch_hactool(src, Path('/work/logs'))
print('hactool source', b.HACTOOL[1][:12], 'patched')
EOF
  cd "$W/src/hactool"
  [ -f config.mk ] || cp config.mk.template config.mk
  make -j"$(nproc)" CC=gcc > "$W/logs/hactool-build.log" 2>&1 || { tail -20 "$W/logs/hactool-build.log"; exit 1; }
fi
BASE=$(ls /base/*.xci | head -1)
LOCAL="/xci/game.xci"
if [ "$(stat -c %s "$LOCAL" 2>/dev/null || echo 0)" != "$(stat -c %s "$BASE")" ]; then
  echo "copying the XCI into the volume"; dd if="$BASE" of="$LOCAL" bs=16M status=none
fi
if [ ! -s "$W/romfs/romfs.bin" ]; then
  rm -rf "$W/romfs"
  cd /android/games/totk/scripts
  /venv/bin/python /repo/native-harmonyos/dqxis/merge_xci_dqxis.py "$LOCAL" --keys /keys/prod.keys \
    --hactool "$W/src/hactool/hactool" --output "$W/romfs" > "$W/logs/update-romfs.log" 2>&1 \
    || { tail -30 "$W/logs/update-romfs.log"; exit 1; }
fi
/venv/bin/python - <<'EOF'
import json
from pathlib import Path
r = json.loads(Path('/work/romfs/index.json').read_text())
got = {'romfs_size': r['romfs_size'], 'romfs_sha256': r['romfs_sha256'], 'files': len(r['files'])}
print('merged RomFS', got)
exp = Path('/repo/assets/expected-dqxis-v262144.json')
if exp.is_file():
    want = json.loads(exp.read_text(encoding='utf-8')).get('romfs')
    if want:
        ok = all(want[k] == got[k] for k in got)
        print('matches the recorded 1.0.4 image' if ok else f'DIFFERS from the recorded {want}')
        raise SystemExit(0 if ok else 1)
    print('no RomFS size / hash is recorded in', exp.name, 'yet: the merged image is checked by its index only')
EOF
rm -f /xci/game.xci
