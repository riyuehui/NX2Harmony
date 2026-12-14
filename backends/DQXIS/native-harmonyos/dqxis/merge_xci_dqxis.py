"""totk-android's scripts/extract_update_romfs.py for DRAGON QUEST XI S's combined card image ("1G+1U+5D").

Forked from backends/UO/native-harmonyos/uo/merge_xci_uo.py (which forks KSA's). The reference merges a base XCI/NSP with
an update NSP and accepts only Tears of the Kingdom's Program NCAs. This card holds both Program NCAs: the base one
(title 01006C300E9F0000, no BKTR section) and the 1.0.4 update's (BKTR). Here the same XCI is passed as base and update;
the base side picks the Program NCA without a BKTR section, the update side the one with it, and the reference's "update
must be an NSP" check is told the update side is a package of NCAs (the merge only needs the update NCA's bytes, which it
copies out of the file by offset). Everything else (hactool's BKTR merge, the six IVFC levels, the image SHA-256, the
index) runs unchanged.
Run from the reference's games/totk/scripts directory:
  python merge_xci_dqxis.py <game.xci> --keys prod.keys --hactool hactool --output <romfs dir>
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path('.').resolve()))
import extract_update_romfs as m  # noqa: E402

TITLES = ('01006C300E9F0000', '01006C300E9F0800')


def bktr(h):
    return any(h[0x400 + i * 512 + 4] == 4 for i in range(4))


def program(records, update=False):
    picks = [(r, h) for r, h in records
             if r['content_type'] == 0 and r['title_id'] in TITLES and bktr(h) == update]
    if len(picks) != 1:   # the update's Program NCA may carry an update title ID outside TITLES: fall back to BKTR alone
        picks = [(r, h) for r, h in records if r['content_type'] == 0 and bktr(h) == update]
    m.require(len(picks) == 1, f'expected one {"update" if update else "base"} Program NCA in the card, found {len(picks)}')
    print(f'{"update" if update else "base"} Program NCA {picks[0][0]["name"]} ({picks[0][0]["size"]} bytes)', flush=True)
    return picks[0]


_entries = m.container_entries
_calls = {'n': 0}


def entries(f, size):
    kind, ents = _entries(f, size)
    _calls['n'] += 1
    # merge() reads the base first, then the update: only the update side is reported as a package of NCAs
    return ('nsp' if _calls['n'] == 2 and kind == 'xci' else kind), ents


m.program_nca = program
m.container_entries = entries
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('game', type=Path)
    ap.add_argument('--keys', required=True, type=Path)
    ap.add_argument('--hactool', required=True, type=Path)
    ap.add_argument('--output', required=True, type=Path)
    a = ap.parse_args()
    m.merge(a.game, a.game, a.keys, a.hactool, a.output)
