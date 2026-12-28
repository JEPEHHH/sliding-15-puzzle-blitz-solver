# 15-Puzzle Solver using Min-Over-Blank Pattern Databases

## Overview
This solver uses IDA* search with 5-tile additive pattern databases (min-over-blank heuristic).
It solves 15-puzzles optimally (shortest solution) within the time limit.

## Files
- `main.py`: Solver entry point (reads puzzle from stdin or command line)
- `pd_A_min.xz`: Pattern database for tiles 1-5 (xz compressed)
- `pd_B_min.xz`: Pattern database for tiles 6-10 (xz compressed)
- `pd_C_min.xz`: Pattern database for tiles 11-15 (xz compressed)

## Usage
```bash
echo "1,2,3,4,5,6,7,8,9,10,11,0,13,12,14,15" | python3 main.py
# Output: DLLURDRULLDRR (move sequence)
```

Or:
```bash
python3 main.py "1,2,3,4,5,6,7,8,9,10,11,0,13,12,14,15"
```

## PD Format
Each PD stores distances for P(16,5) = 524,160 configurations of 5 tile positions.
The min-over-blank heuristic stores the minimum distance over all blank positions.
Format: xz compressed byte array (524,160 bytes uncompressed).

## Heuristic
The heuristic is the sum of 3 PD lookups:
- PD-A: tiles 1-5 (positions of tiles 1,2,3,4,5)
- PD-B: tiles 6-10 (positions of tiles 6,7,8,9,10)
- PD-C: tiles 11-15 (positions of tiles 11,12,13,14,15)

Total PD size: ~638 KB (xz compressed), well under 1 MB limit.

## Search Algorithm
IDA* (Iterative Deepening A*) with:
- Admissible heuristic (min-over-blank PD)
- Move pruning (don't undo last move)
- Time limit: 1.92 seconds
