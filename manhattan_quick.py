#!/usr/bin/env python3
"""
Quick test: compress BFS distances sorted by Manhattan distance.
Skip index mapping (too slow).
"""
import zlib
import struct
import time
from itertools import combinations

print("Loading BFS distances...")
with open('pd_A.raw', 'rb') as f:
    bfs = bytearray(f.read())

print(f"Total states: {len(bfs):,}")

# Precompute Manhattan distances quickly
print("Precomputing Manhattan distances...")

combos = list(combinations(range(16), 6))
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

manhattan_table = [[0]*16 for _ in range(16)]
for p1 in range(16):
    for p2 in range(16):
        manhattan_table[p1][p2] = abs(p1//4 - p2//4) + abs(p1%4 - p2%4)

# Precompute all 48,048 combo/blank combinations
combo_mds = []
for combo_idx in range(8008):
    combo = combos[combo_idx]
    for blank_rank in range(6):
        tile_positions = [combo[i] for i in range(6) if i != blank_rank]
        mds = []
        for perm_idx in range(120):
            perm = perms[perm_idx]
            md = sum(manhattan_table[tile_positions[i]][perm[i]] for i in range(5))
            mds.append(md)
        combo_mds.append(mds)

print(f"  Precomputed {len(combo_mds):,} combinations")

# Fill MD array
start = time.time()
md_array = bytearray(len(bfs))
idx = 0
for combo_blank_idx in range(len(combo_mds)):
    mds = combo_mds[combo_blank_idx]
    for perm_idx in range(120):
        md_array[idx] = mds[perm_idx]
        idx += 1
elapsed = time.time() - start
print(f"  Filled MD array in {elapsed:.1f}s")

# Bucket sort
start = time.time()
buckets = [[] for _ in range(31)]
for i in range(len(bfs)):
    buckets[md_array[i]].append(i)

sorted_indices = []
for md in range(31):
    sorted_indices.extend(buckets[md])
elapsed = time.time() - start
print(f"  Sorted in {elapsed:.1f}s")

# Build sorted BFS
bfs_sorted = bytearray(len(bfs))
for pos, orig in enumerate(sorted_indices):
    bfs_sorted[pos] = bfs[orig]

# Compress
print("\n=== Compression Results ===")
raw_sorted = bytes(bfs_sorted)
zlib_sorted = zlib.compress(raw_sorted, 9)
print(f"Sorted by MD + zlib: {len(zlib_sorted):,} bytes")

# Delta encode with signed 16-bit deltas
start = time.time()
delta_bytes = bytearray()
prev = bfs_sorted[0]
delta_bytes.append(prev)  # First value

for i in range(1, len(bfs_sorted)):
    delta = bfs_sorted[i] - prev
    delta_bytes.extend(struct.pack('<h', delta))
    prev = bfs_sorted[i]

elapsed = time.time() - start
print(f"  Delta encoded in {elapsed:.1f}s")

zlib_delta = zlib.compress(bytes(delta_bytes), 9)
print(f"Sorted by MD + delta(int16) + zlib: {len(zlib_delta):,} bytes")

# Compare with unsorted (original encoding order)
zlib_unsorted = zlib.compress(bytes(bfs), 9)
print(f"\nOriginal order + zlib: {len(zlib_unsorted):,} bytes")
print(f"Sorted by MD gives: {len(zlib_sorted) / len(zlib_unsorted):.2f}x compression relative to unsorted")
print(f"Sorted by MD + delta gives: {len(zlib_delta) / len(zlib_unsorted):.2f}x compression relative to unsorted")

# Reference target
print(f"\nReference target: ~52,401 bytes per PD")
print(f"Current best: {len(zlib_delta):,} bytes")
print(f"Gap: {len(zlib_delta) / 52401:.1f}x larger than reference")
