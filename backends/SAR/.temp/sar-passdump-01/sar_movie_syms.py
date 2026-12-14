#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Read-only: check which movie SDK symbols exist in SAR's subsdk0 module images.
import os

ROOT = r'D:\server\NX2Harmony\NX2Harmony\backends\SAR'
CAND = [
    os.path.join(ROOT, 'prepared', 'sar', 'exefs', 'subsdk0'),
    os.path.join(ROOT, 'prepared', 'sar', 'rewrite', 'rewritten', 'subsdk0.patched.bin'),
]

# required by ksa_movie.c md_syms_once via msym() -> fatal if absent
FATAL = [
    '_ZTVN5movie7DecoderE',
    '_ZN5movie6Buffer18SetDataAndCapacityEPvm',
    '_ZN5movie6Buffer8SetRangeEii',
    '_ZNK5movie6Buffer4DataEv',
    '_ZNK5movie6Buffer8CapacityEv',
    '_ZNK5movie6Buffer4SizeEv',
    '_ZN5movie9MediaData8SetInt32EPKci',
    '_ZN5movie9MediaData7SetRectEPKciiii',
    '_ZNK5movie9MediaData9FindInt32EPKcPi',
    '_ZNK5movie9MediaData9FindInt64EPKcPl',
    '_ZNK5movie9MediaData10FindBufferEPKcPPNS_6BufferE',
    '_ZNK5movie9MediaData10FindStringEPKcPS2_',
    '_ZN2nn2os11SignalEventEPNS0_9EventTypeE',
]
# tolerant lookups (runtime_symbol, no fail)
TOLERANT = [
    '_ZNK5movie9MediaData12CountEntriesEv',
    '_ZdlPv',
]
# control: movie_host.c already proved these resolve in SAR
CONTROL = [
    '_ZNK5movie6Buffer4BaseEv',
    '_ZN5movie9MediaData9SetStringEPKcS2_',
    '_ZN5movie7DecoderC1ENS_11DecoderTypeENS_19DecoderOutputFormatENS_11DecoderModeEi',
]

blobs = []
for p in CAND:
    if os.path.exists(p):
        b = open(p, 'rb').read()
        blobs.append((p, b))
        print('%s  %d bytes  magic=%r' % (os.path.basename(p), len(b), b[:4]))
    else:
        print('MISSING %s' % p)
print('')

for label, syms in [('FATAL (ksa_movie msym)', FATAL), ('TOLERANT', TOLERANT), ('CONTROL (already proven)', CONTROL)]:
    print('=== %s ===' % label)
    for s in syms:
        needle = s.encode()
        hits = []
        for p, b in blobs:
            n = b.count(needle)
            if n:
                hits.append('%s x%d' % (os.path.basename(p), n))
        print('  %-70s %s' % (s, ', '.join(hits) if hits else 'NOT FOUND'))
    print('')