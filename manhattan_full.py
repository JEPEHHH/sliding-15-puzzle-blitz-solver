#!/usr/bin/env python3
"""
Compute Manhattan distance for all states, sort by it,
and measure compression of BFS distances in that order.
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

# Tile goals: tile 1->pos 0, tile 2->pos 1, ..., tile 5->pos 4
tile_goals = list(range(5))

def compute_manhattan(combo_idx, blank_rank, perm_idx):
    """Compute Manhattan distance for a state."""
    combo = combos[combo_idx]
    blk_pos = combo[blank_rank]
    
    # Get tile positions (all positions except blank)
    tile_positions = []
    for i in range(6):
        if i != blank_rank:
            tile_positions.append(combo[i])
    
    # Get which tile (0-4) is at each position
    perm = perms[perm_idx]
    
    # Manhattan distance: sum over tiles of distance to goal
    md = 0
    for i in range(5):
        tile_num = perm[i]  # 0-4
        goal = tile_goals[tile_num]  # Goal position for this tile
        current = tile_positions[i]
        md += manhattan_table[current][goal]
    
    return md

# Load BFS distances
print("Loading BFS distances...")
with open('pd_A.raw', 'rb') as f:
    bfs = bytearray(f.read())

print(f"Total states: {len(bfs):,}")

# Compute Manhattan distance for ALL states
print("Computing Manhattan distances for all states...")
start = time.time()

# We'll build a list of (manhattan_dist, bfs_dist, original_index)
# But that's 5.76M tuples - memory heavy
# Instead, compute Manhattan distances into an array, then sort

manhattan_dists = bytearray(len(bfs))  # Will this overflow? Max MD for 5 tiles is 20

# Actually, max Manhattan for 5 tiles on 4x4: each tile can be at most 6 away
# 5 * 6 = 30. But 30 > 255? No, 30 fits in a byte.
# Wait, is it 30? Let me check: tile at position 15 (bottom-right), goal at 0 (top-left)
# Manhattan = |3-0| + |3-0| = 6. For 5 tiles: max 30.
# 30 < 255, so bytearray works.

# But wait - we have 5 tiles, each can be up to 6 away from goal
# Max Manhattan = 5 * 6 = 30. Fits in byte.

# However, some tiles have goals at positions 0-4, and can be at positions 0-15
# Max distance for one tile: max(|r1-r2| + |c1-c2|) for positions in 0-15
# = max distance on 4x4 grid = 6 (corner to opposite corner)
# For 5 tiles: max 30

# Actually, I realize the tiles' goals are fixed at positions 0-4
# But the tiles can be at ANY of the 16 positions
# So max Manhattan per tile = 6 (from position 15 to position 0)
# For 5 tiles: max 30

# Let me compute efficiently:
# For each combo (8008), precompute the Manhattan contribution of each possible perm

print("  Precomputing per-combo contributions...")
# For each combo and blank_rank, the tile positions are fixed
# For each perm, the tile-to-position mapping is fixed
# Manhattan = sum over (tile, position) of manhattan(position, tile_goal)

# Precompute: for each combo_idx (8008) and blank_rank (6):
#   - tile_positions[5] = positions of the 5 tiles
#   - For each perm_idx (120), compute md

# This is 8008 * 6 * 120 = 5,765,760 iterations
# Each iteration: 5 Manhattan lookups + addition

# Store as array of bytes
md_array = bytearray(len(bfs))

combo_mds = {}  # (combo_idx, blank_rank) -> list of 120 M Ds

for combo_idx in range(8008):
    combo = combos[combo_idx]
    for blank_rank in range(6):
        # Tile positions (sorted by position in combo, excluding blank)
        tile_positions = []
        for i in range(6):
            if i != blank_rank:
                tile_positions.append(combo[i])
        
        # Compute MD for each perm
        mds = []
        for perm_idx in range(120):
            perm = perms[perm_idx]
            md = 0
            for i in range(5):
                md += manhattan_table[tile_positions[i]][perm[i]]  # perm[i] is goal position
            mds.append(md)
        
        combo_mds[(combo_idx, blank_rank)] = mds

print(f"  Precomputed {len(combo_mds):,} combo/blank combinations")

# Now fill md_array
print("  Filling MD array...")
for state_idx in range(len(bfs)):
    combo_idx = state_idx % 8008
    remainder = state_idx // 8008
    blank_rank = remainder % 6
    perm_idx = remainder // 6
    
    md_array[state_idx] = combo_mds[(combo_idx, blank_rank)][perm_idx]

elapsed = time.time() - start
print(f"  Done in {elapsed:.1f}s")

# Now sort states by Manhattan distance
print("Sorting by Manhattan distance...")
start = time.time()

# Create sorted order: indices sorted by (md, original_index)
# To save memory, create a list of (md, index) pairs
# But 5.76M pairs is a lot of memory...
# Use a more memory-efficient approach: bucket sort!

# Bucket sort by Manhattan distance (0-30)
buckets = [[] for _ in range(31)]
for i in range(len(bfs)):
    buckets[md_array[i]].append(i)

# Flatten
sorted_indices = []
for md in range(31):
    sorted_indices.extend(buckets[md])

elapsed = time.time() - start
print(f"  Sorted in {elapsed:.1f}s")

# Now build BFS array in Manhattan-distance order
bfs_sorted_by_md = bytearray(len(bfs))
for sorted_pos, orig_idx in enumerate(sorted_indices):
    bfs_sorted_by_md[sorted_pos] = bfs[orig_idx]

# Compress
print("Compressing...")
raw_sorted = bytes(bfs_sorted_by_md)
zlib_sorted = zlib.compress(raw_sorted, 9)
print(f"  Sorted by MD, raw: {len(raw_sorted):,} bytes")
print(f"  Sorted by MD, zlib: {len(zlib_sorted):,} bytes")

# Delta encode
bfs_deltas = bytearray()
prev = bfs_sorted_by_md[0]
bfs_deltas.append(prev)
for b in bfs_sorted_by_md[1:]:
    delta = (b - prev) % 256  # Handle wraparound (distances don't actually wrap)
    bfs_deltas.append(delta)
    prev = b

zlib_delta = zlib.compress(bytes(bfs_deltas), 9)
print(f"  Sorted by MD, delta+zlib: {len(zlib_delta):,} bytes")

# Also compress the sorted indices (need for reconstruction)
# Store as delta-encoded sorted indices
idx_deltas = bytearray()
prev_idx = sorted_indices[0]
idx_deltas.append(prev_idx)  # First index (2 bytes needed? No, 3 bytes for 5.76M)
# Actually, first index is up to 5,765,759, needs 3 bytes
# Let's use struct for proper encoding
idx_delta_bytes = struct.pack('<I', prev_idx)  # 4 bytes for first

for i in range(1, len(sorted_indices)):
    delta = sorted_indices[i] - sorted_indices[i-1]
    # Delta should be small (indices within same MD bucket are consecutive)
    idx_delta_bytes += struct.pack('<i', delta)  # 4 bytes per delta

zlib_idx = zlib.compress(idx_delta_bytes, 9)
print(f"  Sorted indices (delta+int32+zlib): {len(zlib_idx):,} bytes")

# Summary
print("\n=== SUMMARY ===")
print(f"Reference target (1 PD): ~52,401 bytes (compressed)")
print(f"Sorted by MD, zlib only: {len(zlib_sorted):,} bytes")
print(f"Sorted by MD, delta+zlib: {len(zlib_delta):,} bytes")
print(f"Index mapping: {len(zlib_idx):,} bytes")
print(f"Total (delta+zlib+index): {len(zlib_delta) + len(zlib_idx):,} bytes")
print(f"Gap to reference: {len(zlib_delta) + len(zlib_idx) - 52401:,} bytes")

# Check: what if we don't need the full index mapping?
# If the encoding naturally sorts by MD, then sorted_position ≈ MD-based index
# But we need exact mapping...

# Let's check: within each MD bucket, are indices consecutive?
print("\n=== Within-bucket analysis ===")
for md in range(31):
    if len(buckets[md]) > 0:
        indices = buckets[md]
        if len(indices) < 100:
            print(f"  MD={md}: {len(indices)} states, indices: {indices[:10]}...")
        else:
            # Check if consecutive
            is_consecutive = all(indices[i+1] == indices[i] + 1 for i in range(len(indices)-1))
            if is_consecutive:
                print(f"  MD={md}: {len(indices)} states, CONSECUTIVE")
            else:
                # Check how many breaks
                breaks = sum(1 for i in range(len(indices)-1) if indices[i+1] != indices[i] + 1)
                print(f"  MD={md}: {len(indices)} states, {breaks} breaks")
