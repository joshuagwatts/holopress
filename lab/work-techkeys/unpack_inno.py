#!/usr/bin/env python3
"""Statically decompress Inno Setup payload chunk (LZMA2 after zlb magic).
Never executes anything from the installer. Usage: unpack_inno.py IN OUT"""
import lzma, sys
data = open(sys.argv[1], 'rb').read()
off = data.find(b'zlb\x1a')
assert off >= 0
# chunk: magic(4) + 1 byte, then LZMA2 stream (verified empirically)
f = [{"id": lzma.FILTER_LZMA2, "dict_size": 1 << 26}]
d = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=f)
out = bytearray()
chunk = data[off + 5:]
step = 1 << 20
for i in range(0, len(chunk), step):
    out += d.decompress(chunk[i:i + step])
    if d.eof:
        print('eof at input', i, 'unused', len(d.unused_data))
        break
open(sys.argv[2], 'wb').write(out)
print('payload bytes', len(out), 'head', out[:4])
