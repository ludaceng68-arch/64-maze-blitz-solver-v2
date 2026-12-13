import os
import sys

# 64-Maze Blitz solver.
# Input batch: T, then per maze "R C" and R rows of . # S E.
# Output: one line per maze, min 4-directional steps S->E or -1.
# Grader mode: /input/<id>.in -> /output/<id>.out (env dirs honoured).
# Sample mode: stdin -> stdout when no input file is present.
#
# Hybrid exact BFS, chosen per maze by open-cell density:
#   * open mazes  -> bidirectional bit-parallel BFS on a Python-int
#     bitboard (one C-level translate + int(bits, 2) builds the mask,
#     each layer is four shifts/ORs of that int);
#   * corridor / tiny mazes -> flat cell BFS, where the bitboard layer
#     count would explode on long snakes.
#
# Optimisations in this revision (behaviour unchanged, verified against
# the previous version on random batches):
#   1. Bit BFS expands whichever frontier is currently smaller
#      (bit_count) instead of strictly alternating sides. Exactness:
#      while the two visited sets are disjoint the true distance D
#      satisfies D > da + db, so the first meeting after expanding
#      either side by one layer gives D == da + db + 1 exactly.
#      On asymmetric open mazes this avoids blowing up the wide side.
#   2. Cell BFS marks visited cells by walling them in the mutable
#      grid copy itself, dropping the separate visited bytearray and
#      one indexed load + branch per neighbour probe. The goal cell
#      is never walled, and reaching it is detected on enqueue, so
#      the dequeue-side goal test is gone too.
#   3. The padded grid is built with a single join of the rows
#      ("##" between rows is the right wall of one row plus the left
#      wall of the next) instead of one concatenation per row.
#   4. Input validation: non-positive dimensions, a truncated batch,
#      or a row whose length differs from C now yields -1 for that
#      maze instead of raising or silently solving a shifted grid.

TO_BIT = bytes(48 if i == 35 else 49 for i in range(256))
WALL = 35  # ord('#')


def solve_batch(data):
    toks = data.split()
    if not toks:
        return b""
    try:
        t = int(toks[0])
    except ValueError:
        return b""
    idx = 1
    n_toks = len(toks)
    out = []
    append = out.append
    for _ in range(t):
        if idx + 1 >= n_toks:
            append("-1")
            continue
        try:
            r = int(toks[idx])
            c = int(toks[idx + 1])
        except ValueError:
            append("-1")
            idx += 2
            continue
        idx += 2
        if r <= 0 or c <= 0:
            append("-1")
            continue
        rows = toks[idx:idx + r]
        idx += r
        if len(rows) < r or any(len(row) != c for row in rows):
            append("-1")
            continue
        append(str(solve_one(rows, r, c)))
    return ("\n".join(out) + ("\n" if out else "")).encode()


def solve_one(rows, r, c):
    # Padded grid, stride w = c + 2, wall border on every side.
    # Cell index i in this grid is also bit i of the bitboard:
    # int(bits[::-1], 2) puts bits[0] at bit 0.
    w = c + 2
    border = b"#" * w
    grid = border + b"#" + b"##".join(rows) + b"#" + border
    start = grid.find(b"S")
    goal = grid.find(b"E")
    if start < 0 or goal < 0:
        return -1
    if start == goal:
        return 0
    # Walls inside the border: total '#' minus the 2*w + 2*r border cells.
    open_cells = r * c - (grid.count(WALL) - (2 * w + 2 * r))
    if open_cells * 100 < 62 * r * c or r * c <= 900:
        return cell_bfs(grid, start, goal, w)
    return bit_bfs(grid, start, goal, w)


def cell_bfs(grid, start, goal, w):
    # Visited == turned into a wall in this mutable copy. The goal is
    # checked before the wall test on every probe, so it is returned
    # the moment it is first reached and never needs marking.
    grid = bytearray(grid)
    grid[start] = WALL
    queue = [start]
    append = queue.append
    head = 0
    dist = 0
    while head < len(queue):
        end = len(queue)
        dist += 1
        while head < end:
            p = queue[head]
            head += 1
            n = p + 1
            if n == goal:
                return dist
            if grid[n] != WALL:
                grid[n] = WALL
                append(n)
            n = p - 1
            if n == goal:
                return dist
            if grid[n] != WALL:
                grid[n] = WALL
                append(n)
            n = p + w
            if n == goal:
                return dist
            if grid[n] != WALL:
                grid[n] = WALL
                append(n)
            n = p - w
            if n == goal:
                return dist
            if grid[n] != WALL:
                grid[n] = WALL
                append(n)
    return -1


def bit_bfs(grid, start, goal, w):
    # Bidirectional bit-parallel BFS. Each round expands the smaller
    # frontier by one layer; see the header note for why the first
    # meeting is still the exact shortest distance.
    open_mask = int(grid.translate(TO_BIT)[::-1], 2)
    fa = 1 << start
    fb = 1 << goal
    va = fa
    vb = fb
    rema = open_mask ^ va
    remb = open_mask ^ vb
    da = db = 0
    # Frontier sizes are cached: only the side just expanded changes,
    # so each round pays one bit_count instead of two.
    ca = cb = 1
    while fa and fb:
        if ca <= cb:
            fa = ((fa << 1) | (fa >> 1) | (fa << w) | (fa >> w)) & rema
            da += 1
            if fa & vb:
                return da + db
            va |= fa
            rema ^= fa
            ca = fa.bit_count()
        else:
            fb = ((fb << 1) | (fb >> 1) | (fb << w) | (fb >> w)) & remb
            db += 1
            if fb & va:
                return da + db
            vb |= fb
            remb ^= fb
            cb = fb.bit_count()
    return -1


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    files = []
    try:
        files = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    except OSError:
        files = []
    if files:
        os.makedirs(out_dir, exist_ok=True)
        for name in files:
            with open(os.path.join(in_dir, name), "rb") as fh:
                result = solve_batch(fh.read())
            with open(os.path.join(out_dir, name[:-3] + ".out"), "wb") as fh:
                fh.write(result)
            sys.stdout.buffer.write(result)
        return
    data = sys.stdin.buffer.read()
    if data.strip():
        sys.stdout.buffer.write(solve_batch(data))


if __name__ == "__main__":
    main()
