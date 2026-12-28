import zlib
import base64
import struct
import os
from collections import defaultdict

with open('pd_A.raw', 'rb') as f:
    raw = bytearray(f.read())

print(f"Raw PD-A size: {len(raw):,} bytes")

# Build sorted list
dist_to_indices = defaultdict(list)
for idx, dist in enumerate(raw):
    if dist != 255:
        dist_to_indices[dist].append(idx)

for d in dist_to_indices:
    dist_to_indices[d].sort()

sorted_items = []
for d in sorted(dist_to_indices.keys()):
    for idx in dist_to_indices[d]:
        sorted_items.append((d, idx))

# Sorted distances
sorted_dists = bytes([d for d, _ in sorted_items])
zlib_sorted = zlib.compress(sorted_dists, 9)
print(f"Sorted distances + zlib: {len(zlib_sorted):,} bytes")

# Build position mapping
pos_map = [0] * len(raw)
for pos, (_, orig) in enumerate(sorted_items):
    pos_map[orig] = pos

# Delta-encode
pos_deltas = [pos_map[i+1] - pos_map[i] for i in range(len(raw) - 1)]

# int32 encoding
pos_deltas_bytes = b''.join(struct.pack('<i', d) for d in pos_deltas)
print(f"Position deltas (int32 raw): {len(pos_deltas_bytes):,} bytes")
zlib_pos = zlib.compress(pos_deltas_bytes, 9)
print(f"Position deltas + zlib: {len(zlib_pos):,} bytes")

# Varint encoding
varint = bytearray()
for d in pos_deltas:
    zz = (d << 1) ^ (d >> 31)
    while True:
        byte = zz & 0x7F
        zz >>= 7
        if zz:
            byte |= 0x80
        varint.append(byte)
        if not zz:
            break

print(f"Position deltas (varint): {len(varint):,} bytes")
zlib_varint = zlib.compress(bytes(varint), 9)
print(f"Position deltas (varint) + zlib: {len(zlib_varint):,} bytes")

print("\n=== SUMMARY ===")
print(f"Reference target (3 PDs compressed): 157,202 bytes")
print(f"Sorted distances per PD: {len(zlib_sorted):,} bytes")
print(f"Position mapping per PD (int32): {len(zlib_pos):,} bytes")
print(f"Total per PD: {len(zlib_sorted) + len(zlib_pos):,} bytes")
print(f"For 3 PDs: {3 * (len(zlib_sorted) + len(zlib_pos)):,} bytes")
print(f"Gap: +{3 * (len(zlib_sorted) + len(zlib_pos)) - 157202:,} bytes")
print(f"\nPosition mapping is {len(zlib_pos)/len(zlib_sorted):.1f}x larger than sorted distances")
