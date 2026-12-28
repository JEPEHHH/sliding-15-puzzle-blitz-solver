#!/usr/bin/env python3
"""Build additive pattern databases for 15-puzzle.
Three groups of 5 tiles: {1-5}, {6-10}, {11-15}
Uses BFS with combinatorial number system encoding.
"""
import sys
from collections import deque
import math
import struct

GOAL = (1,2,3,4, 5,6,7,8, 9,10,11,12, 13,14,15,0)

MOVES = []
for r in range(4):
    for c in range(4):
        pos = r*4 + c
        m = []
        if r > 0: m.append((r-1)*4 + c)
        if r < 3: m.append((r+1)*4 + c)
        if c > 0: m.append(r*4 + (c-1))
        if c < 3: m.append(r*4 + (c+1))
        MOVES.append(m)

# Precompute binomial coefficients
def C(n, k):
    if k < 0 or k > n: return 0
    return math.comb(n, k)

def combo_encode(positions):
    s = sorted(positions)
    return sum(C(si, len(s) - i) for i, si in enumerate(reversed(s)))

def combo_decode(idx, n=16, k=6):
    result = []
    for r in range(k, 0, -1):
        a = r - 1
        limit = n if not result else result[-1]
        while a + 1 < limit and C(a + 1, r) <= idx:
            a += 1
        result.append(a)
        idx -= C(a, r)
    return result[::-1]

def perm_encode(indices):
    k = len(indices)
    result = 0
    factorial = math.factorial(k - 1)
    used = set()
    for i in range(k - 1):
        idx = indices[i]
        cnt = sum(1 for j in range(idx) if j not in used)
        result += cnt * factorial
        used.add(idx)
        factorial //= (k - 1 - i)
    return result

def perm_decode(perm, k=5):
    result = []
    available = list(range(k))
    if k == 1:
        return [0]
    factorial = math.factorial(k - 1)
    for i in range(k - 1):
        cnt = perm // factorial
        perm %= factorial
        factorial //= (k - 1 - i)
        result.append(available.pop(cnt))
    result.append(available[0])
    return result

def state_encode(blank_pos, tile_positions, k=5):
    all_pos = [blank_pos] + tile_positions
    combo = combo_encode(all_pos)
    sorted_pos = sorted(all_pos)
    blank_rank = sorted_pos.index(blank_pos)
    non_blank = [p for p in sorted_pos if p != blank_pos]
    tile_indices = [non_blank.index(p) for p in tile_positions]
    perm = perm_encode(tile_indices)
    return perm * 48048 + blank_rank * 8008 + combo

def state_decode(idx, k=5):
    combo = idx % 8008
    idx //= 8008
    blank_rank = idx % 6
    idx //= 6
    perm = idx
    sorted_pos = combo_decode(combo)
    blank_pos = sorted_pos[blank_rank]
    non_blank = [p for p in sorted_pos if p != blank_pos]
    tile_indices = perm_decode(perm, k)
    tile_positions = [non_blank[i] for i in tile_indices]
    return blank_pos, tile_positions

def build_one_pd(tiles):
    k = len(tiles)
    size = 16 * math.perm(15, k)
    print(f"  Array size: {size:,} bytes ({size/1e6:.1f} MB)", file=sys.stderr)
    
    dist = bytearray(size)
    for i in range(size):
        dist[i] = 255
    
    goal_tile_pos = [GOAL.index(t) for t in tiles]
    
    # Multi-source BFS: initialize ALL goal states (tiles at goals, blank at ANY position)
    # Goal: tiles at goal_tile_pos, blank at any position NOT occupied by tiles
    q = deque()
    for blank_pos in range(16):
        if blank_pos in goal_tile_pos:
            continue  # Blank can't be at a tile's goal position
        
        goal_idx = state_encode(blank_pos, goal_tile_pos, k)
        if goal_idx < size and dist[goal_idx] == 255:
            dist[goal_idx] = 0
            q.append(goal_idx)
    
    print(f"  Multi-source BFS: {len(q)} goal states, array {size:,}", file=sys.stderr, flush=True)
    count = len(q)
    max_d = 0
    processed = 0
    
    while q:
        idx = q.popleft()
        d = dist[idx]
        max_d = max(max_d, d)
        processed += 1
        
        if d >= 45:
            continue
        
        blank_pos, tile_positions = state_decode(idx, k)
        
        for nb in MOVES[blank_pos]:
            tile_at_nb = None
            for i, tp in enumerate(tile_positions):
                if tp == nb:
                    tile_at_nb = i
                    break
            
            new_blank = nb
            new_tile_positions = list(tile_positions)
            if tile_at_nb is not None:
                new_tile_positions[tile_at_nb] = blank_pos
            
            new_idx = state_encode(new_blank, new_tile_positions, k)
            
            if new_idx < size and dist[new_idx] == 255:
                dist[new_idx] = d + 1
                q.append(new_idx)
                count += 1
        
        if processed % 500000 == 0:
            print(f"    Progress: {processed:,}/{size:,} ({100*processed/size:.1f}%)", file=sys.stderr)
    
    print(f"  BFS done: {count:,} states reached, max_dist={max_d}, processed={processed:,}", file=sys.stderr)
    return dist

def compress_pd(dist, fn):
    """Store only non-255 entries as (index, distance) pairs.
    Write directly to file for efficiency."""
    entries = []
    for i, d in enumerate(dist):
        if d != 255:
            entries.append((i, d))
    print(f"  Compressing: {len(entries):,} non-255 entries", file=sys.stderr)
    
    with open(fn, 'wb') as f:
        f.write(struct.pack('<I', len(entries)))
        for idx, d in entries:
            f.write(struct.pack('<IB', idx, d))
    
    import os
    size = os.path.getsize(fn)
    print(f"  Saved {fn}: {size:,} bytes", file=sys.stderr, flush=True)
    return size

if __name__ == '__main__':
    groups = [
        ([1,2,3,4,5], 'A'),
        ([6,7,8,9,10], 'B'),
        ([11,12,13,14,15], 'C'),
    ]
    
    for tiles, label in groups:
        print(f"\nBuilding PD-{label} for tiles {tiles}...", file=sys.stderr, flush=True)
        dist = build_one_pd(tiles)
        fn = f'pd_{label}.dat'
        compress_pd(dist, fn)
    
    total = sum(len(open(f'pd_{L}.dat', 'rb').read()) for _, L in groups)
    print(f"\nTotal compressed: {total:,} bytes ({total/1024:.1f} KB)", file=sys.stderr)
    print("Done!", file=sys.stderr)
