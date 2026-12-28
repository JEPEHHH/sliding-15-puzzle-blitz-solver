#!/usr/bin/env python3
"""
Test: encode states by Manhattan distance, see if the resulting
distance array is more compressible (approximately sorted by BFS distance).
"""
import zlib
import struct

with open('pd_A.raw', 'rb') as f:
    raw = bytearray(f.read())

# Goal positions for tiles 1-5: positions 0-4
# Tile i (1-indexed) has goal position i-1

# Precompute Manhattan distance between any two positions on 4x4 board
def manhattan(p1, p2):
    r1, c1 = divmod(p1, 4)
    r2, c2 = divmod(p2, 4)
    return abs(r1 - r2) + abs(c1 - c2)

# For each state, compute Manhattan distance
# State encoding: state_index = perm * 48048 + blank_rank * 8008 + combo
# Where:
#   - combo: which 6 positions are used (blank + 5 tiles) -> C(16,6) = 8008
#   - blank_rank: which of the 6 is blank (0-5)
#   - perm: permutation of 5 tiles (0-119)

# To decode state_index:
#   combo = state_index % 8008
#   remainder = state_index // 8008
#   blank_rank = remainder % 6
#   perm = remainder // 6

# We need to decode each state to compute Manhattan distance
# This is slow for 5.76M states, but let's try a sample first

print("Decoding state encoding...")
print("State index = perm * 48048 + blank_rank * 8008 + combo")

# Let's build a fast decoder
# Precompute the 8008 combos (which 6 positions)
from itertools import combinations

combos = list(combinations(range(16), 6))  # 8008 combos

# Precompute Lehmer code to permutation (120 permutations of 5 items)
# Lehmer code: rank of permutation in lexicographic order
# Decoding: for n=5, digits are base-5, base-4, base-3, base-2, base-1
def lehmer_to_perm(lehmer):
    items = list(range(5))  # [0, 1, 2, 3, 4]
    perm = []
    for divisor in [5, 4, 3, 2, 1]:
        idx = lehmer % divisor
        perm.append(items.pop(idx))
        lehmer //= divisor
    return perm

# For a sample of states, compute Manhattan distance
import random
random.seed(42)

sample_size = 100000
sample_indices = random.sample(range(len(raw)), sample_size)

manhattan_dists = []
bfs_dists = []

for idx in sample_indices:
    # Decode state
    combo_idx = idx % 8008
    remainder = idx // 8008
    blank_rank = remainder % 6
    perm_idx = remainder // 6
    
    combo = combos[combo_idx]
    blk_pos = combo[blank_rank]
    tile_positions = list(combo)
    tile_positions.pop(blank_rank)
    
    # Get tile numbers from permutation
    perm = lehmer_to_perm(perm_idx)
    # perm[i] = which tile (0-4) is at position tile_positions[i]
    # Tile numbers are perm[i] + 1 (tiles 1-5)
    
    # Compute Manhattan distance
    md = 0
    for i, tile_idx in enumerate(perm):
        tile_num = tile_idx + 1  # Tile 1-5
        goal_pos = tile_num - 1  # Goal position 0-4
        current_pos = tile_positions[i]
        md += manhattan(current_pos, goal_pos)
    
    manhattan_dists.append(md)
    bfs_dists.append(raw[idx])

# Check correlation
print(f"\nSampled {sample_size:,} states")
print(f"Manhattan distance range: {min(manhattan_dists)} - {max(manhattan_dists)}")
print(f"BFS distance range: {min(bfs_dists)} - {max(bfs_dists)}")

# Check: are states with similar Manhattan distances close in BFS distance?
from collections import defaultdict
md_to_bfs = defaultdict(list)
for md, bfs in zip(manhattan_dists, bfs_dists):
    md_to_bfs[md].append(bfs)

print(f"\nBFS distance distribution by Manhattan distance:")
for md in sorted(md_to_bfs.keys())[:10]:
    bfs_vals = md_to_bfs[md]
    print(f"  MD={md}: BFS range {min(bfs_vals)}-{max(bfs_vals)}, mean={sum(bfs_vals)/len(bfs_vals):.1f}, n={len(bfs_vals)}")

# Key question: if we sort states by Manhattan distance,
# how "sorted" are the BFS distances?
# Compute: for consecutive states in Manhattan-distance order,
# what's the delta in BFS distance?

# Sort sample by Manhattan distance
sorted_pairs = sorted(zip(manhattan_dists, bfs_dists))
bfs_in_order = [bfs for _, bfs in sorted_pairs]

bfs_deltas_sorted = [abs(bfs_in_order[i+1] - bfs_in_order[i]) for i in range(len(bfs_in_order)-1)]
print(f"\nBFS deltas when sorted by Manhattan distance:")
print(f"  Mean: {sum(bfs_deltas_sorted)/len(bfs_deltas_sorted):.2f}")
print(f"  % delta <= 1: {sum(1 for d in bfs_deltas_sorted if d <= 1)/len(bfs_deltas_sorted)*100:.1f}%")
print(f"  % delta <= 5: {sum(1 for d in bfs_deltas_sorted if d <= 5)/len(bfs_deltas_sorted)*100:.1f}%")
print(f"  % delta <= 10: {sum(1 for d in bfs_deltas_sorted if d <= 10)/len(bfs_deltas_sorted)*100:.1f}%")

# Compare with random order
bfs_in_random = [bfs for _, bfs in zip(manhattan_dists, bfs_dists)]
bfs_deltas_random = [abs(bfs_in_random[i+1] - bfs_in_random[i]) for i in range(len(bfs_in_random)-1)]
print(f"\nBFS deltas in random order (original encoding):")
print(f"  Mean: {sum(bfs_deltas_random)/len(bfs_deltas_random):.2f}")
print(f"  % delta <= 1: {sum(1 for d in bfs_deltas_random if d <= 1)/len(bfs_deltas_random)*100:.1f}%")

# If sorting by Manhattan distance gives smaller BFS deltas,
# the array is "more sorted" and compresses better.
