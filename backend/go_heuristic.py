import random
import numpy as np
from collections import deque

# Star points per board size (0-indexed col, row)
_STAR_POINTS = {
    9:  [(2, 2), (6, 2), (4, 4), (2, 6), (6, 6)],
    13: [(3, 3), (9, 3), (6, 6), (3, 9), (9, 9)],
    19: [(3, 3), (9, 3), (15, 3), (3, 9), (9, 9), (15, 9), (3, 15), (9, 15), (15, 15)],
}


class GoHeuristic:
    def suggest_move(self, board: np.ndarray, size: int) -> tuple[int, int]:
        """Return (col, row) 1-indexed for white's next move."""
        empty = _empty_intersections(board, size)
        if not empty:
            return (1, 1)

        # Opening: if mostly empty, pick a star point
        stone_count = int((board != 0).sum())
        if stone_count <= 4:
            for c, r in _STAR_POINTS.get(size, []):
                if board[r, c] == 0:
                    return (c + 1, r + 1)

        # Priority 1: capture a black group with 1 liberty
        move = _find_capture(board, size, target=1)
        if move:
            return move

        # Priority 2: save a white group with 1 liberty
        move = _find_save(board, size, color=2)
        if move:
            return move

        # Fallback: random valid empty intersection
        col, row = random.choice(empty)
        return (col + 1, row + 1)


def _empty_intersections(board: np.ndarray, size: int) -> list[tuple[int, int]]:
    return [(c, r) for r in range(size) for c in range(size) if board[r, c] == 0]


def _neighbors(c: int, r: int, size: int):
    for dc, dr in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nc, nr = c + dc, r + dr
        if 0 <= nc < size and 0 <= nr < size:
            yield nc, nr


def _group_and_liberties(board: np.ndarray, size: int, sc: int, sr: int):
    color = board[sr, sc]
    visited = set()
    liberties = set()
    queue = deque([(sc, sr)])
    while queue:
        c, r = queue.popleft()
        if (c, r) in visited:
            continue
        visited.add((c, r))
        for nc, nr in _neighbors(c, r, size):
            v = board[nr, nc]
            if v == 0:
                liberties.add((nc, nr))
            elif v == color and (nc, nr) not in visited:
                queue.append((nc, nr))
    return visited, liberties


def _find_capture(board: np.ndarray, size: int, target: int) -> tuple[int, int] | None:
    visited_groups: set[tuple[int, int]] = set()
    for r in range(size):
        for c in range(size):
            if board[r, c] == target and (c, r) not in visited_groups:
                group, libs = _group_and_liberties(board, size, c, r)
                visited_groups |= group
                if len(libs) == 1:
                    lc, lr = next(iter(libs))
                    return (lc + 1, lr + 1)
    return None


def _find_save(board: np.ndarray, size: int, color: int) -> tuple[int, int] | None:
    visited_groups: set[tuple[int, int]] = set()
    for r in range(size):
        for c in range(size):
            if board[r, c] == color and (c, r) not in visited_groups:
                group, libs = _group_and_liberties(board, size, c, r)
                visited_groups |= group
                if len(libs) == 1:
                    lc, lr = next(iter(libs))
                    return (lc + 1, lr + 1)
    return None
