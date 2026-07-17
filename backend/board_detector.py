import cv2
import numpy as np


class BoardDetector:
    WARP_SIZE = 570
    STONE_RADIUS = 7

    def __init__(self):
        self._transform = None
        self._board_size = None

    def set_calibration(self, corners: list) -> None:
        """corners: [[x,y]*4] in order TL, TR, BR, BL (display coords)"""
        src = np.float32(corners)
        s = self.WARP_SIZE
        dst = np.float32([[0, 0], [s, 0], [s, s], [0, s]])
        self._transform = cv2.getPerspectiveTransform(src, dst)
        self._board_size = None  # re-detect after recalibration

    @property
    def is_calibrated(self) -> bool:
        return self._transform is not None

    def warp(self, frame: np.ndarray) -> np.ndarray:
        s = self.WARP_SIZE
        return cv2.warpPerspective(frame, self._transform, (s, s))

    def detect_board_size(self, warped: np.ndarray) -> int:
        if self._board_size is not None:
            return self._board_size
        gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 60, minLineLength=60, maxLineGap=20)
        if lines is None:
            self._board_size = 19
            return 19

        # collect near-horizontal lines y-midpoints
        h_ys = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
            if angle < 15 or angle > 165:
                h_ys.append((y1 + y2) // 2)

        if len(h_ys) < 5:
            self._board_size = 19
            return 19

        h_ys.sort()
        clusters = _cluster_values(h_ys, threshold=12)
        count = len(clusters)
        size = _snap_to_board_size(count)
        self._board_size = size
        return size

    def detect_stones(self, warped: np.ndarray, board_size: int) -> np.ndarray:
        gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
        state = np.zeros((board_size, board_size), dtype=np.int8)
        step = self.WARP_SIZE / (board_size - 1)
        r = self.STONE_RADIUS

        for row in range(board_size):
            for col in range(board_size):
                cx = int(round(col * step))
                cy = int(round(row * step))
                x0 = max(0, cx - r)
                x1 = min(self.WARP_SIZE, cx + r)
                y0 = max(0, cy - r)
                y1 = min(self.WARP_SIZE, cy + r)
                region = gray[y0:y1, x0:x1]
                if region.size == 0:
                    continue
                mean = float(region.mean())
                if mean < 80:
                    state[row, col] = 1  # black
                elif mean > 170:
                    state[row, col] = 2  # white

        return state

    def find_new_black(
        self,
        prev: np.ndarray | None,
        curr: np.ndarray,
    ) -> tuple[int, int] | None:
        """Return (col, row) 1-indexed of first new black stone, or None."""
        if prev is None:
            return None
        diff = (curr == 1) & (prev != 1)
        positions = np.argwhere(diff)
        if len(positions) == 0:
            return None
        row, col = positions[0]
        return (int(col) + 1, int(row) + 1)


def _cluster_values(values: list[int], threshold: int) -> list[float]:
    clusters = []
    current = [values[0]]
    for v in values[1:]:
        if v - current[-1] <= threshold:
            current.append(v)
        else:
            clusters.append(sum(current) / len(current))
            current = [v]
    clusters.append(sum(current) / len(current))
    return clusters


def _snap_to_board_size(count: int) -> int:
    for size in (9, 13, 19):
        if abs(count - size) <= 2:
            return size
    return 19
