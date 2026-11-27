import math
import logging
from typing import List, Tuple, Optional
import cv2
import numpy as np

logger = logging.getLogger(__name__)

class PerspectiveCorrectionService:
    """Validates 4 detected corners, orders them [TL, TR, BR, BL],
    and performs dynamic perspective warping.
    """

    @staticmethod
    def order_points(pts: np.ndarray) -> np.ndarray:
        """Orders 4 points in clockwise order: [Top-Left, Top-Right, Bottom-Right, Bottom-Left].

        Uses centroid-relative polar angles so ordering stays convex and consistent
        even under heavy rotation (e.g. 45-degree cross/diamond orientation).
        """
        pts = np.array(pts, dtype="float32")
        if len(pts) != 4:
            return pts

        cx = float(np.mean(pts[:, 0]))
        cy = float(np.mean(pts[:, 1]))

        # In image coordinates (+x right, +y down), ascending atan2 goes clockwise
        angles = np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx)
        sorted_pts = pts[np.argsort(angles)]

        # Rotate clockwise list so Top-Left (minimum x + y) is at index 0
        sums = sorted_pts[:, 0] + sorted_pts[:, 1]
        tl_idx = int(np.argmin(sums))
        rect = np.roll(sorted_pts, -tl_idx, axis=0)

        return rect.astype("float32")

    @staticmethod
    def calculate_angle(p1: np.ndarray, p2: np.ndarray, p3: np.ndarray) -> float:
        """Calculates interior angle at vertex p2 in degrees between vectors (p1 - p2) and (p3 - p2)."""
        v1 = p1 - p2
        v2 = p3 - p2
        cosine_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-7)
        cosine_angle = np.clip(cosine_angle, -1.0, 1.0)
        angle = np.degrees(np.arccos(cosine_angle))
        return float(angle)

    @classmethod
    def validate_quadrilateral(
        cls,
        pts: np.ndarray,
        image_shape: Tuple[int, int],
        min_area_ratio: float = 0.04,
    ) -> Tuple[bool, str]:
        """Validates that points form a realistic, non-degenerate convex quadrilateral.

        Accommodates realistic mobile camera angles and perspective distortions.
        Returns (is_valid, reason).
        """
        pts = np.array(pts, dtype="float32")
        if pts.shape != (4, 2):
            return False, f"Expected 4 corners with (x, y), got shape {pts.shape}"

        # 1. Check non-convex / self-intersecting polygon as supplied
        int_pts = np.int32(pts)
        if not cv2.isContourConvex(int_pts):
            return False, "Detected quadrilateral is non-convex (corners self-intersect or cave in)"

        ordered_pts = cls.order_points(pts)

        # Ensure all 4 points are distinct
        if len(np.unique(np.round(ordered_pts, decimals=1), axis=0)) < 4:
            return False, "Duplicate or collapsed corners detected"

        h, w = image_shape[:2]
        image_area = float(w * h)

        # 2. Check points are within bounds (or within reasonable margin)
        for pt in ordered_pts:
            if pt[0] < -w * 0.15 or pt[0] > w * 1.15 or pt[1] < -h * 0.15 or pt[1] > h * 1.15:
                return False, f"Corner {pt} lies far outside image bounds ({w}x{h})"

        # 3. Check area via cv2.contourArea
        area = cv2.contourArea(int_pts)
        area_ratio = area / image_area
        if area_ratio < min_area_ratio:
            return False, f"Detected quadrilateral area ({area:.0f}px, {area_ratio*100:.1f}%) is too small"

        # 3. Check convexity: cv2.isContourConvex
        if not cv2.isContourConvex(int_pts):
            return False, "Detected quadrilateral is non-convex (corners self-intersect or cave in)"

        # 4. Check interior angles (tolerance 20° to 165° for tilted mobile scanning)
        tl, tr, br, bl = ordered_pts[0], ordered_pts[1], ordered_pts[2], ordered_pts[3]
        angle_tl = cls.calculate_angle(bl, tl, tr)
        angle_tr = cls.calculate_angle(tl, tr, br)
        angle_br = cls.calculate_angle(tr, br, bl)
        angle_bl = cls.calculate_angle(br, bl, tl)

        for name, angle in [("TL", angle_tl), ("TR", angle_tr), ("BR", angle_br), ("BL", angle_bl)]:
            if angle < 20.0 or angle > 165.0:
                return False, f"Interior angle at {name} ({angle:.1f}°) is outside valid range (20°-165°)"

        # 5. Check edge lengths (minimum 20px)
        w_top = np.linalg.norm(tr - tl)
        w_bot = np.linalg.norm(br - bl)
        h_left = np.linalg.norm(bl - tl)
        h_right = np.linalg.norm(br - tr)

        if min(w_top, w_bot) < 20 or min(h_left, h_right) < 20:
            return False, "Detected edges are too short (< 20px)"

        w_ratio = max(w_top, w_bot) / (min(w_top, w_bot) + 1e-5)
        h_ratio = max(h_left, h_right) / (min(h_left, h_right) + 1e-5)
        if w_ratio > 4.5 or h_ratio > 4.5:
            return False, f"Extreme perspective distortion: width ratio {w_ratio:.1f}, height ratio {h_ratio:.1f}"

        return True, "Valid quadrilateral"

    @classmethod
    def warp_perspective(
        cls,
        image: np.ndarray,
        corners: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray, Tuple[int, int]]:
        """Orders corners, calculates dynamic target dimensions,
        and warps the perspective using cv2.getPerspectiveTransform & cv2.warpPerspective.
        Returns (warped_image, ordered_corners, (target_w, target_h)).
        """
        ordered = cls.order_points(corners)
        tl, tr, br, bl = ordered[0], ordered[1], ordered[2], ordered[3]

        # Calculate width dynamically
        w_top = np.linalg.norm(tr - tl)
        w_bot = np.linalg.norm(br - bl)
        target_w = int(max(w_top, w_bot))

        # Calculate height dynamically
        h_left = np.linalg.norm(bl - tl)
        h_right = np.linalg.norm(br - tr)
        target_h = int(max(h_left, h_right))

        # Safeguard min dimensions
        target_w = max(target_w, 100)
        target_h = max(target_h, 100)

        # Destination rectangle
        dst = np.array([
            [0, 0],
            [target_w - 1, 0],
            [target_w - 1, target_h - 1],
            [0, target_h - 1]
        ], dtype="float32")

        matrix = cv2.getPerspectiveTransform(ordered, dst)
        warped = cv2.warpPerspective(
            image, matrix, (target_w, target_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
        )

        return warped, ordered, (target_w, target_h)
