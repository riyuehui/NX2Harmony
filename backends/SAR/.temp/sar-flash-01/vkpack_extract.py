#!/usr/bin/env python3
"""Read-only single-member extraction from a TOTKVKP1 seed pack.

Mirrors the validation rules of android/gfx/vk_seed_pack.h (vk_seed_pack_open):
  header  <8sIIQQ>  magic TOTKVKP1, version 1, record size 104, count, total size
  record  <84sIQQ>  NUL-padded basename, reserved zero, absolute offset, length
Payload offsets are 8-byte aligned, records are sorted by basename, ranges do
not overlap. Nothing is unpacked wholesale: only the index is scanned and only
the explicitly requested members are read out. The pack is never modified.

    python vkpack_extract.py PACK --prefix ca1e8e4dc8ee46e8            (list only)
    python vkpack_extract.py PACK --prefix ca1e8e4dc8ee46e8 --out DIR  (extract)
"""
import argparse
import os
import re
import struct
import sys

MAGIC = b'TOTKVKP1'
HEADER = struct.Struct('<8sIIQQ')
RECORD = struct.Struct('<84sIQQ')
NAME_OK = re.compile(rb'[A-Za-z0-9_.-]+')


def read_index(path):
    """Validate the pack and return (file_size, [(name, offset, length), ...])."""
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        head = f.read(HEADER.size)
        if len(head) != HEADER.size:
            raise ValueError('pack shorter than its header')
        magic, version, recsize, count, total = HEADER.unpack(head)
        if magic != MAGIC:
            raise ValueError('bad magic %r' % magic)
        if version != 1 or recsize != 104:
            raise ValueError('unsupported version/record size %d/%d' % (version, recsize))
        if total != size:
            raise ValueError('header total %d != file size %d' % (total, size))
        if count > (size - HEADER.size) // RECORD.size:
            raise ValueError('record count %d does not fit the file' % count)
        index_end = HEADER.size + count * RECORD.size
        if index_end > size:
            raise ValueError('index runs past the end of the file')
        raw = f.read(count * RECORD.size)
        if len(raw) != count * RECORD.size:
            raise ValueError('short index read')

        rows, ranges, prev = [], [], None
        for i in range(count):
            rec = raw[i * RECORD.size:(i + 1) * RECORD.size]
            padded, reserved, offset, length = RECORD.unpack(rec)
            nul = padded.find(b'\0')
            name = padded if nul < 0 else padded[:nul]
            if not name or len(name) > 83 or not NAME_OK.fullmatch(name):
                raise ValueError('record %d: invalid basename %r' % (i, name))
            if any(padded[j] for j in range(len(name) + 1, 84)):
                raise ValueError('record %d: non-zero padding' % i)
            if not (name.endswith(b'.spv') or name.endswith(b'.vk') or name.endswith(b'.vv')):
                raise ValueError('record %d: unexpected extension' % i)
            if len(name) == len(os.path.splitext(name)[1]):
                raise ValueError('record %d: empty stem' % i)
            if prev is not None:
                common = min(len(prev), len(name))
                order = (prev[:common] > name[:common]) - (prev[:common] < name[:common])
                if order > 0 or (order == 0 and len(prev) >= len(name)):
                    raise ValueError('records are not strictly sorted at %d' % i)
            prev = name
            if reserved or (offset & 7) or offset < index_end or offset > size:
                raise ValueError('record %d: bad reserved/offset' % i)
            end = offset + length
            if end > size:
                raise ValueError('record %d: payload runs past the end' % i)
            rows.append((name.decode('ascii'), offset, length))
            if length:
                ranges.append((offset, end))
        ranges.sort()
        for i in range(1, len(ranges)):
            if ranges[i][0] < ranges[i - 1][1]:
                raise ValueError('payload ranges overlap')
    return size, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pack')
    ap.add_argument('--prefix', action='append', default=[],
                    help='basename prefix to select (repeatable); default: all names')
    ap.add_argument('--suffix', default=None, help='only this extension, e.g. .spv')
    ap.add_argument('--out', default=None, help='directory to write selected members into')
    ap.add_argument('--limit', type=int, default=40, help='max names to print (0 = all)')
    args = ap.parse_args(argv)

    size, rows = read_index(args.pack)
    print('pack %s: %d bytes, %d members, index validated' % (args.pack, size, len(rows)))

    sel = rows
    if args.prefix:
        sel = [r for r in rows if any(r[0].startswith(p) for p in args.prefix)]
    if args.suffix:
        sel = [r for r in sel if r[0].endswith(args.suffix)]

    print('selected %d member(s)' % len(sel))
    shown = sel if args.limit <= 0 else sel[:args.limit]
    for name, offset, length in shown:
        print('  %-84s offset=%-10d length=%d' % (name, offset, length))
    if len(shown) < len(sel):
        print('  ... %d more' % (len(sel) - len(shown)))

    if args.out:
        if not sel:
            print('nothing to extract')
            return 0
        os.makedirs(args.out, exist_ok=True)
        with open(args.pack, 'rb') as f:
            for name, offset, length in sel:
                f.seek(offset)
                data = f.read(length)
                if len(data) != length:
                    raise ValueError('short payload read for %s' % name)
                dst = os.path.join(args.out, name)
                if os.path.exists(dst):
                    raise ValueError('refusing to overwrite existing %s' % dst)
                with open(dst, 'wb') as g:
                    g.write(data)
                print('wrote %s (%d bytes)' % (dst, length))
    return 0


if __name__ == '__main__':
    sys.exit(main())