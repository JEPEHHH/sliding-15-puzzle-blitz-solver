#!/usr/bin/env python3
"""Build additive pattern databases for 15-puzzle — v3 (fixed).
Three groups of 5 tiles: {1-5}, {6-10}, {11-15}
Explicit BFS over (blank_pos, tile_positions) with FULL state as visited key.
Then collapse to min-over-blank array indexed by config_to_index (5-tuple).
Output: lzma-compressed raw bytearray, readable by main.py.
"""
import sys
from collections import deque
import math
import lzma

GOAL = (1,2,3,4, 5,6,7,8, 9,10,11,12, 13,14,15,0)

MOVES = [[] for _ in range(16)]
for r in range(4):
    for c in range(4):
        pos = r*4 + c
        if r > 0: MOVES[pos].append((r-1)*4 + c)
        if r < 3: MOVES[pos].append((r+1)*4 + c)
        if c > 0: MOVES[pos].append(r*4 + (c-1))
        if c < 3: MOVES[pos].append(r*4 + (c+1))

def C(n, k):
    if k < 0 or k > n: return 0
    return math.comb(n, k)

# P(16,5) index <-> 5 tile positions — SAME as main.py
def config_to_index(config):
    available = list(range(16))
    idx = 0
    multiplier = 1
    for i in range(4, -1, -1):
        p = config[i]
        cnt = available.index(p)
        idx += cnt * multiplier
        multiplier *= len(available)
        available.remove(p)
    return idx

def index_to_config(idx, k=5):
    available = list(range(16))
    config = [None] * k
    for i in range(k):
        divisor = 1
        for j in range(k - 1 - i):
            divisor *= (16 - i - 1 - j)
        cnt = idx // divisor if divisor > 0 else 0
        idx %= divisor if divisor > 0 else 1
        config[i] = available.pop(cnt)
    return tuple(config)

PD_MIN_SIZE = 524160  # P(16,5)

def build_one_pd(tiles):
    k = len(tiles)
    goal_tile_pos = tuple(GOAL.index(t) for t in tiles)

    # Phase 1: Explicit BFS. Key = (blank_pos, tile_positions_5tuple).
    # This ensures we explore ALL reachable (blank, tiles) combinations,
    # including cases where blank moves without swapping tiles.
    dist_full = {}  # (blank_pos, tile_positions) -> distance
    q = deque()

    # Seed: all 11 blank positions with tiles at goal (each is a distinct state)
    for blank_pos in range(16):
        if blank_pos in goal_tile_pos:
            continue
        state = (blank_pos, goal_tile_pos)
        dist_full[state] = 0
        q.append(state)

    print(f"  Seeded {len(q)} goal states", file=sys.stderr, flush=True)
    count = len(q)
    max_d = 0
    processed = 0
    FULL_SPACE = 16 * math.perm(15, k)

    while q:
        blank_pos, tile_positions = q.popleft()
        d = dist_full[(blank_pos, tile_positions)]
        max_d = max(max_d, d)
        processed += 1

        if d >= 45:
            continue

        r, c = divmod(blank_pos, 4)
        for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
            nr, nc = r+dr, c+dc
            if 0 <= nr < 4 and 0 <= nc < 4:
                nb = nr*4 + nc
                # Check if a tile occupies nb
                tile_at_nb = None
                for i, tp in enumerate(tile_positions):
                    if tp == nb:
                        tile_at_nb = i
                        break

                if tile_at_nb is not None:
                    # Tile swaps with blank: tile moves to blank's old pos
                    new_tp = list(tile_positions)
                    new_tp[tile_at_nb] = blank_pos
                    new_state = (nb, tuple(new_tp))
                else:
                    # Blank moves to empty nb; tile_positions unchanged
                    # BUT this is a DIFFERENT state (different blank_pos)
                    new_state = (nb, tile_positions)

                if new_state not in dist_full:
                    dist_full[new_state] = d + 1
                    q.append(new_state)
                    count += 1

        if processed % 500000 == 0:
            print(f"    Phase1: {processed:,}/{FULL_SPACE:,} ({100*processed/FULL_SPACE:.1f}%)", file=sys.stderr)

    print(f"  Phase1 done: {count:,} states, max_d={max_d}", file=sys.stderr)

    # Phase 2: Collapse to min-over-blank [0..524159]
    # mb_dist[idx] = min distance across all blank_pos for this tile config
    mb_dist = bytearray(PD_MIN_SIZE)
    for i in range(PD_MIN_SIZE):
        mb_dist[i] = 255

    for (blank_pos, tile_positions), d in dist_full.items():
        idx = config_to_index(tile_positions)
        if d < mb_dist[idx]:
            mb_dist[idx] = d

    goal_idx = config_to_index(goal_tile_pos)
    non255 = sum(1 for b in mb_dist if b != 255)
    print(f"  Goal idx={goal_idx}, dist={mb_dist[goal_idx]}", file=sys.stderr)
    print(f"  Non-255 entries: {non255:,} / {PD_MIN_SIZE:,}", file=sys.stderr)

    # Spot-check: verify a known simple state
    # Tiles {1,2,3,4,5} at (0,2,3,4,5) — tile 2 one step from goal
    # Should be reachable in a few moves
    test_tp = (0, 2, 3, 4, 5)
    test_idx = config_to_index(test_tp)
    print(f"  Spot-check tiles {tiles} at {test_tp}: idx={test_idx}, dist={mb_dist[test_idx]}", file=sys.stderr)

    return mb_dist

def compress_pd(dist, fn):
    """Write lzma-compressed raw bytearray — compatible with main.py."""
    raw = bytes(dist)
    compressed = lzma.compress(raw, preset=9)
    with open(fn, 'wb') as f:
        f.write(compressed)
    import os
    size = os.path.getsize(fn)
    print(f"  Saved {fn}: {size:,} bytes (compressed) / {len(raw):,} bytes (raw)", file=sys.stderr, flush=True)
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
