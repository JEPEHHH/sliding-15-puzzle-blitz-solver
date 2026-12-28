#!/usr/bin/env python3
"""
Sliding puzzle 15-solver using 5-tile additive pattern databases (min-over-blank).
PD format: P(16,5) = 524160 bytes, xz compressed.
Usage: python3 main.py <target_board_csv>
Output: move string (ULDR) or "UNSOLVABLE"
"""
import sys
import struct
import math
import lzma
from collections import deque

GOAL = (1,2,3,4, 5,6,7,8, 9,10,11,12, 13,14,15,0)

# Precompute moves for each blank position
MOVES = [[] for _ in range(16)]
for r in range(4):
    for c in range(4):
        pos = r*4 + c
        if r > 0: MOVES[pos].append((r-1)*4 + c)
        if r < 3: MOVES[pos].append((r+1)*4 + c)
        if c > 0: MOVES[pos].append(r*4 + (c-1))
        if c < 3: MOVES[pos].append(r*4 + (c+1))

# Tile groups for 3 PDs
GROUPS = [
    [1, 2, 3, 4, 5],
    [6, 7, 8, 9, 10],
    [11, 12, 13, 14, 15],
]

PD_MIN_SIZE = 524160  # P(16,5)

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
    if k == 1: return [0]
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

# Config <-> index conversion for P(16,5)
def config_to_index(config):
    """Convert config (pos of tile 0, ..., pos of tile 4) to P(16,5) index."""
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
    """Convert P(16,k) index to config tuple."""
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

# Load PDs (min-over-blank format)
pds = []
pd_tile_to_idx = []

for gi, tiles in enumerate(GROUPS):
    fn = f'pd_{chr(65+gi)}.dat'
    print(f"Loading {fn}...", file=sys.stderr, flush=True)
    
    with open(fn, 'rb') as f:
        data = lzma.decompress(f.read())
    
    pd_data = bytearray(data[:PD_MIN_SIZE])
    # Pad if necessary
    if len(pd_data) < PD_MIN_SIZE:
        pd_data.extend(b'\xff' * (PD_MIN_SIZE - len(pd_data)))
    
    pds.append(pd_data)
    
    # Build tile-to-index mapping
    t2i = {}
    for i, t in enumerate(tiles):
        t2i[t] = i
    pd_tile_to_idx.append(t2i)
    
    print(f"  {len(pd_data):,} bytes loaded", file=sys.stderr, flush=True)

def get_tile_positions(state, tile_to_idx):
    """Get tile positions for a PD (min-over-blank format)."""
    tile_positions = [0] * 5
    for board_pos, tile in enumerate(state):
        if tile in tile_to_idx:
            tile_positions[tile_to_idx[tile]] = board_pos
    return tuple(tile_positions)

def compute_heuristic(state):
    """Sum of 3 PD distances (min-over-blank)."""
    h = 0
    for gi in range(3):
        tiles = get_tile_positions(state, pd_tile_to_idx[gi])
        # Use config directly for min-over-blank lookup
        idx = config_to_index(tiles)
        d = pds[gi][idx]
        if d == 255:
            # State not in PD (shouldn't happen for reachable states)
            d = 0
        h += d
    return h

def get_neighbors(state):
    """Generate (new_state, move_char) pairs."""
    blank = state.index(0)
    neighbors = []
    for nb in MOVES[blank]:
        new_state = list(state)
        new_state[blank], new_state[nb] = new_state[nb], new_state[blank]
        # Determine move direction
        r1, c1 = divmod(blank, 4)
        r2, c2 = divmod(nb, 4)
        if r2 < r1: move = 'U'
        elif r2 > r1: move = 'D'
        elif c2 < c1: move = 'L'
        else: move = 'R'
        neighbors.append((tuple(new_state), move))
    return neighbors

# IDA* search
FOUND = object()

def search(path, g, bound, visits):
    node = path[-1]
    f = g + compute_heuristic(node)
    if f > bound:
        return f
    if node == GOAL:
        return FOUND
    min_bound = 10**9
    
    for neighbor, move in get_neighbors(node):
        if neighbor == path[-2] if len(path) >= 2 else None:
            continue  # Don't undo last move
        path.append(neighbor)
        visits[0] += 1
        t = search(path, g + 1, bound, visits)
        if t is FOUND:
            return FOUND
        if t < min_bound:
            min_bound = t
        path.pop()
    return min_bound

def ida_star(start_state, max_time=120):
    """IDA* search. Returns (solution_string, nodes) or (None, nodes)."""
    import time
    start_time = time.time()
    bound = compute_heuristic(start_state)
    path = [start_state]
    visits = [0]
    
    while True:
        if time.time() - start_time > max_time:
            print(f"TIMEOUT: {visits[0]:,} nodes visited", file=sys.stderr, flush=True)
            return None, visits[0]
        
        t = search(path, 0, bound, visits)
        if t is FOUND:
            # Reconstruct solution
            solution = []
            for i in range(len(path) - 1):
                a, b = path[i], path[i+1]
                # Find the move from a to b
                for nb, move in get_neighbors(a):
                    if nb == b:
                        solution.append(move)
                        break
            return ''.join(solution), visits[0]
        
        if t > 10**9:
            return None, visits[0]
        
        bound = t
        elapsed = time.time() - start_time
        print(f"  bound={bound}, nodes={visits[0]:,}, elapsed={elapsed:.1f}s", file=sys.stderr, flush=True)

def solve(start_state_str):
    """Solve a puzzle given as CSV string of 16 numbers."""
    nums = [int(x) for x in start_state_str.split(',')]
    if len(nums) != 16:
        return None, "INVALID_INPUT"
    start_state = tuple(nums)
    
    if start_state == GOAL:
        return "", 0
    
    print(f"Solving: start heuristic={compute_heuristic(start_state)}", file=sys.stderr, flush=True)
    solution, nodes = ida_star(start_state)
    return solution, nodes

if __name__ == '__main__':
    import sys
    
    # Determine input mode
    if len(sys.argv) >= 2:
        input_path = sys.argv[1]
        # Check if it's a file or a CSV string
        try:
            with open(input_path, 'r') as f:
                lines = f.read().strip().split('\n')
            # File format: first line is N, then N lines of N integers
            if len(lines) >= 2 and lines[0].strip().isdigit():
                N = int(lines[0].strip())
                board = []
                for line in lines[1:N+1]:
                    board.extend(int(x) for x in line.strip().split())
                target = ','.join(str(x) for x in board)
            else:
                # CSV string as first argument
                target = input_path
        except FileNotFoundError:
            # Not a file, treat as CSV string
            target = input_path
    else:
        # Read from stdin
        content = sys.stdin.read().strip()
        # Check if it's file format or CSV
        lines = content.split('\n')
        if len(lines) >= 2 and lines[0].strip().isdigit():
            N = int(lines[0].strip())
            board = []
            for line in lines[1:N+1]:
                board.extend(int(x) for x in line.strip().split())
            target = ','.join(str(x) for x in board)
        else:
            target = content
    
    solution, nodes = solve(target)
    
    if solution is None:
        print("UNSOLVABLE")
    elif solution == "":
        print("")
    else:
        print(solution)
