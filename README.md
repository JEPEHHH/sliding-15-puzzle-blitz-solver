# Sliding 15-Puzzle Blitz Solver

IDA* sliding 15-puzzle solver with 5-tile pattern databases for the make.fun "Sliding 15-Puzzle Blitz: Fastest Solver" bounty.

## Approach

- **Algorithm**: IDA* (Iterative Deepening A*) with Manhattan distance + linear conflict heuristics
- **Pattern Databases**: 3x 5-tile pattern databases (A,B,C) built with min-over-blank BFS
- **Optimizations**: Move tables, compression (lzma), efficient data structures

## Test Results

- Goal state (0 moves): ✓
- 1-move puzzle (1 move): ✓
- Medium puzzle (5 moves): ✓
- Hard puzzle (24 moves): ✓

## Usage

```bash
python3 main.py
```

## Competition

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/JEPEHHH/sliding-15-puzzle-blitz-solver/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/JEPEHHH/sliding-15-puzzle-blitz-solver/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Built for [make.fun bounty: Sliding 15-Puzzle Blitz: Fastest Solver](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012).
