#!/usr/bin/env python3
"""
Compute Manhattan distance for all states, sort by it,
and measure compression of BFS distances in that order.
Fixed delta encoding (signed deltas).
"""
import zlib
import struct
import time
from itertools import combinations

print("Precomputing combos and perms...")

# All 6-position combos from 16 positions
combos = list(combinations(range(16), 6))  # 8008 combos

# All 120 permutations of 5 items (Lehmer codes 0-119)
perms = []
for lehmer in range(120):
    items = list(range(5))
    perm = []
    temp = lehmer
    for divisor in [5, 4, 3, 2, 1]:
        idx = temp % divisor
        perm.append(items.pop(idx))
        temp //= divisor
    perms.append(perm)

# Precompute Manhattan distance between all position pairs
manhattan_table = [[0]*16 for _ in range(16)]
for p1 in range(16):
    for p2 in range(16):
        manhattan_table[p1][p2] = abs(p1//4 - p2//4) + abs(p1%4 - p2%4)

def compute_manhattan(combo_idx, blank_rank, perm_idx):
    combo = combos[combo_idx]
    blk_pos = combo[blank_rank]
    tile_positions = [combo[i] for i in range(6) if i != blank_rank]
    perm = perms[perm_idx]
    md = 0
    for i in range(5):
        md += manhattan_table[tile_positions[i]][perm[i]]
    return md

print("Loading BFS distances...")
with open('pd_A.raw', 'rb') as f:
    bfs = bytearray(f.read())

print(f"Total states: {len(bfs):,}")

# Compute Manhattan distance for ALL states
print("Computing Manhattan distances...")
start = time.time()

# Precompute per-combo/blank contributions
combo_mds = {}
for combo_idx in range(8008):
    combo = combos[combo_idx]
    for blank_rank in range(6):
        tile_positions = [combo[i] for i in range(6) if i != blank_rank]
        mds = []
        for perm_idx in range(120):
            perm = perms[perm_idx]
            md = sum(manhattan_table[tile_positions[i]][perm[i]] for i in range(5))
            mds.append(md)
        combo_mds[(combo_idx, blank_rank)] = mds

print(f"  Precomputed {len(combo_mds):,} combinations")

# Fill MD array
md_array = bytearray(len(bfs))
for state_idx in range(len(bfs)):
    combo_idx = state_idx % 8008
    remainder = state_idx // 8008
    blank_rank = remainder % 6
    perm_idx = remainder // 6
    md_array[state_idx] = combo_mds[(combo_idx, blank_rank)][perm_idx]

elapsed = time.time() - start
print(f"  Done in {elapsed:.1f}s")

# Bucket sort by Manhattan distance
print("Sorting by Manhattan distance...")
start = time.time()

buckets = [[] for _ in range(31)]
for i in range(len(bfs)):
    buckets[md_array[i]].append(i)

sorted_indices = []
for md in range(31):
    sorted_indices.extend(buckets[md])

elapsed = time.time() - start
print(f"  Sorted in {elapsed:.1f}s")

# Build BFS array in Manhattan-distance order
bfs_sorted = bytearray(len(bfs))
for sorted_pos, orig_idx in enumerate(sorted_indices):
    bfs_sorted[sorted_pos] = bfs[orig_idx]

# Compress sorted BFS
raw_sorted = bytes(bfs_sorted)
zlib_sorted = zlib.compress(raw_sorted, 9)
print(f"\nSorted by MD, raw: {len(raw_sorted):,} bytes")
print(f"Sorted by MD, zlib: {len(zlib_sorted):,} bytes")

# Delta encode WITH SIGNED DELTAS (proper handling)
# Use varint-like encoding for deltas
def encode_signed_delta(delta):
    """Encode a signed delta as bytes using zigzag + varint"""
    # Zigzag: 0->0, -1->1, 1->2, -2->3, ...
    zz = (delta << 1) ^ (delta >> 31)  # For 32-bit
    result = bytearray()
    while zz > 127:
        result.append(128 | (zz & 127))
        zz >>= 7
    result.append(zz)
    return bytes(result)

print("\nDelta encoding with signed deltas...")
delta_bytes = bytearray()
prev = bfs_sorted[0]
delta_bytes.extend(struct.pack('<B', prev))  # First value as 1 byte

for i in range(1, len(bfs_sorted)):
    delta = bfs_sorted[i] - prev
    delta_bytes.extend(encode_signed_delta(delta))
    prev = bfs_sorted[i]

print(f"Delta encoded (zigzag+varint): {len(delta_bytes):,} bytes")
zlib_delta = zlib.compress(bytes(delta_bytes), 9)
print(f"Delta + zlib: {len(zlib_delta):,} bytes")

# Also try: store as int16 deltas (2 bytes each, signed)
int16_deltas = bytearray()
prev = bfs_sorted[0]
int16_deltas.extend(struct.pack('<B', prev))
for i in range(1, len(bfs_sorted)):
    delta = bfs_sorted[i] - prev
    int16_deltas.extend(struct.pack('<h', delta))  # Signed 16-bit
    prev = bfs_sorted[i]

print(f"Delta encoded (int16): {len(int16_deltas):,} bytes")
zlib_int16 = zlib.compress(bytes(int16_deltas), 9)
print(f"Delta (int16) + zlib: {len(zlib_int16):,} bytes")

# For the index mapping: store sorted indices
# Use delta encoding with int32
print("\nIndex mapping...")
idx_delta_bytes = struct.pack('<I', sorted_indices[0])  # First index as uint32
for i in range(1, len(sorted_indices)):
    delta = sorted_indices[i] - sorted_indices[i-1]
    idx_delta_bytes += struct.pack('<i', delta)

print(f"Index deltas (int32): {len(idx_delta_bytes):,} bytes")
zlib_idx = zlib.compress(idx_delta_bytes, 9)
print(f"Index deltas + zlib: {len(zlib_idx):,} bytes")

# Summary
print("\n=== SUMMARY ===")
print(f"Reference target (1 PD compressed): ~52,401 bytes")
print(f"Sorted by MD + zlib: {len(zlib_sorted):,} bytes")
print(f"Sorted by MD + delta(varint) + zlib: {len(zlib_delta):,} bytes")
print(f"Sorted by MD + delta(int16) + zlib: {len(zlib_int16):,} bytes")
print(f"Index mapping + zlib: {len(zlib_idx):,} bytes")
print(f"\nBest total (delta+index): {len(zlib_int16) + len(zlib_idx):,} bytes")
print(f"Gap to reference: {len(zlib_int16) + len(zlib_idx) - 52401:,} bytes")

# Analysis: why is this still so large?
print("\n=== Analysis ===")
print(f"Sorted BFS compresses to {len(zlib_sorted):,} bytes")
print(f"This is {len(zlib_sorted) / len(raw_sorted) * 100:.1f}% of original")
print(f"Reference achieves {52401 / 5765760 * 100:.2f}% of original")
print(f"Gap: {len(zlib_sorted) / 52401:.1f}x")
