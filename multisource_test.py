#!/usr/bin/env python3
"""
Build PD with MULTI-SOURCE BFS: goal = tiles at targets, blank at ANY position.
Start BFS from ALL goal states simultaneously.
"""
import sys
from collections import deque
from itertools import combinations, permutations
from pathlib import Path

repo = Path('/home/ubuntu/bounties/sliding-15-puzzle/repo')
sys.path.insert(0, str(repo))
from build_pd import (
    combo_index_to_positions, manhattan, make_neighbors,
    tile_groups, bfs_goal_rank, max_cap,
    encode_full, decode_full,
)

# Tile groups: {1,2,3,4,5}, {6,7,8,9,10}, {11,12,13,14,15}
# For each group, the goal is tiles at positions 0-4 (tile i at position i-1)

def build_pd_multisource(tiles, max_d=45):
    """
    Build PD for tiles {tiles} using multi-source BFS.
    Goal states: tiles at their target positions (0..len(tiles)-1), blank at ANY position.
    """
    tiles = sorted(tiles)
    n_tiles = len(tiles)
    N = 16 * comb(15, n_tiles) * factorial(n_tiles)  # Total states
    
    from math import comb, factorial
    
    n_positions = 16
    n_combos = comb(n_positions, n_tiles + 1)  # Choose blank + tiles from 16
    n_blank_ranks = n_tiles + 1
    n_perms = factorial(n_tiles)
    total_states = n_combos * n_blank_ranks * n_perms
    
    print(f"Building PD for tiles {tiles} (n={n_tiles})")
    print(f"State space: {total_states:,}")
    
    # Distance array, init with 255 (unreachable)
    dist = bytearray(b'\xff') * total_states
    
    # BFS
    queue = deque()
    
    # All goal states: tiles at positions 0..n_tiles-1, blank at any OTHER position
    # Goal: tile i (tiles[i]) at position i
    goal_positions = list(range(n_tiles))  # [0, 1, 2, ..., n_tiles-1]
    
    # For each possible blank position (not one of the goal positions)
    for blank_pos in range(n_positions):
        if blank_pos in goal_positions:
            continue
        
        # This is a goal state: tiles at goal_positions, blank at blank_pos
        # Find the combo that contains these positions
        all_positions = goal_positions + [blank_pos]
        combo = tuple(sorted(all_positions))
        combo_idx = None
        for i, c in enumerate(combinations(range(n_positions), n_tiles + 1)):
            if c == combo:
                combo_idx = i
                break
        
        if combo_idx is None:
            continue
        
        # The combo is (0, 1, 2, ..., n_tiles-1, blank_pos)
        # Blank rank: position of blank_pos in the sorted combo
        blank_rank = combo.index(blank_pos)
        
        # Permutation: tile i (tiles[i]) is at position goal_positions[i]
        # In the combo, the tile positions are all_positions except blank_pos
        # Sorted tile positions: [0, 1, 2, ..., n_tiles-1]
        # Tile i is at position i, so perm[i] = tiles[i] (the tile number)
        # But perm is the permutation of TILE NUMBERS (0..n_tiles-1), not positions
        # perm[i] = which tile (0-indexed) is at the i-th tile position
        # Tile i should be at position i, so perm[i] = i
        perm_idx = 0  # Identity permutation: [0, 1, 2, ..., n_tiles-1]
        
        # Encode
        state_idx = perm_idx * (n_combos * n_blank_ranks) + blank_rank * n_combos + combo_idx
        # Actually, encoding: state_index = perm * (n_combos * n_blank_ranks) + blank_rank * n_combos + combo_idx
        # Wait, let me check the encoding order...
        
        # From build_pd.py:
        # state_index = (perm_idx * (n_combos * n_blank_ranks)) + (blank_rank * n_combos) + combo_idx
        # Hmm, that doesn't look right. Let me re-check.
        
        # Actually from build_pd:
        # def encode_full(state, tiles, n_positions=16):
        #     blank_pos, tile_positions = state
        #     combo = tuple(sorted([blank_pos] + tile_positions))
        #     combo_idx = COMBO_INDEX[combo]
        #     blank_rank = combo.index(blank_pos)
        #     perm_idx = PERM_INDEX[tuple(sorted_tiles)]
        #     return perm_idx * (n_combos * n_blank_ranks) + blank_rank * n_combos + combo_idx
        
        # So: state_index = perm_idx * (n_combos * n_blank_ranks) + blank_rank * n_combos + combo_idx
        
        # For goal state: perm_idx = 0 (identity), blank_rank = position of blank in combo, combo_idx = index of combo
        encoding = perm_idx * (n_combos * n_blank_ranks) + blank_rank * n_combos + combo_idx
        
        dist[encoding] = 0
        queue.append(encoding)
    
    print(f"Initial goal states: {len(queue)}")
    
    # Precompute neighbors for this tile set
    # Actually, we need to swap blank with adjacent tiles
    # Neighbors depend on which tiles are at adjacent positions
    
    # To make this efficient, we need to precompute transitions
    # For now, let's just verify the concept with a small example
    
    # Actually, this is getting complicated. Let me just verify that
    # the multi-source BFS gives the same distances as the single-source BFS
    # for the reachable states.
    
    # For a quick verification, let's just check the first few states
    print("\nVerifying multi-source BFS concept...")
    print(f"Queue size: {len(queue)}")
    print(f"First few goal encodings: {list(queue)[:5]}")
    
    return dist, queue, total_states

if __name__ == '__main__':
    # Quick test with tiles {1,2,3,4,5}
    tiles = [1, 2, 3, 4, 5]
    dist, queue, total = build_pd_multisource(tiles, max_d=45)
    
    print(f"\nTotal states: {total:,}")
    print(f"Goal states initialized: {len(queue)}")
    
    # Count how many states have distance 0 (all goal states)
    n_goal = sum(1 for d in dist if d == 0)
    print(f"States with distance 0: {n_goal}")
    
    # Expected: 11 goal states (tiles at 0-4, blank at 5-15, but not 0-4)
    # Actually: blank can be at positions 5-15 (11 positions), but combo must include tiles at 0-4
    # So: combo = {0,1,2,3,4, blank_pos} where blank_pos in {5..15}
    # That's 11 combos, each with blank at different rank
    # Total: 11 goal states
    print(f"Expected goal states: 11 (tiles at 0-4, blank at 5-15)")
