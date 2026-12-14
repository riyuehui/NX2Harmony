#!/usr/bin/env python3
"""Print the build ID and SHA-256 of one or more NSO modules (the build ID is the NSO header's 0x20 bytes at 0x40, the
same value nxnative's profiles record). usage: python -B nso_build_id.py <module>...
"""
import hashlib
import struct
import sys
from pathlib import Path


def build_id(path):
    raw = Path(path).read_bytes()
    magic = raw[:4]
    if magic == b'NSO0':
        ident = raw[0x40:0x60]
    elif magic == b'MOD0':
        ident = b''
    else:
        ident = b''
    return magic, ident, hashlib.sha256(raw).hexdigest()[:16], hashlib.sha256(raw).hexdigest()


if __name__ == '__main__':
    for p in sys.argv[1:]:
        magic, ident, short, full = build_id(p)
        print(f'{Path(p).name:10} magic {magic.decode("ascii", "replace")} build_id {ident.hex() or "-":40} '
              f'sha256 {full}')
