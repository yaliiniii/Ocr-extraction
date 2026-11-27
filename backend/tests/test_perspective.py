import numpy as np
import pytest
from app.services.perspective_correction import PerspectiveCorrectionService

def test_order_points():
    # Unordered rectangle points
    pts = np.array([
        [400, 300],  # Bottom-Right
        [100, 100],  # Top-Left
        [100, 300],  # Bottom-Left
        [400, 100],  # Top-Right
    ], dtype="float32")

    ordered = PerspectiveCorrectionService.order_points(pts)
    # Expected order: [TL, TR, BR, BL]
    np.testing.assert_allclose(ordered[0], [100, 100])
    np.testing.assert_allclose(ordered[1], [400, 100])
    np.testing.assert_allclose(ordered[2], [400, 300])
    np.testing.assert_allclose(ordered[3], [100, 300])

def test_validate_quadrilateral_valid():
    pts = np.array([
        [100, 100],
        [700, 120],
        [680, 850],
        [90, 800]
    ], dtype="float32")
    
    valid, reason = PerspectiveCorrectionService.validate_quadrilateral(pts, (1000, 800), min_area_ratio=0.05)
    assert valid is True
    assert reason == "Valid quadrilateral"

def test_validate_quadrilateral_too_small():
    pts = np.array([
        [10, 10],
        [30, 10],
        [30, 30],
        [10, 30]
    ], dtype="float32")
    valid, reason = PerspectiveCorrectionService.validate_quadrilateral(pts, (1000, 1000), min_area_ratio=0.1)
    assert valid is False
    assert "too small" in reason

def test_validate_quadrilateral_self_intersecting():
    # Bow-tie / non-convex self-intersecting polygon
    pts = np.array([
        [100, 100],
        [400, 400],
        [100, 400],
        [400, 100]
    ], dtype="float32")
    valid, reason = PerspectiveCorrectionService.validate_quadrilateral(pts, (500, 500))
    assert valid is False
    assert "non-convex" in reason or "too small" in reason

def test_warp_perspective():
    img = np.full((1000, 1000, 3), 255, dtype=np.uint8)
    corners = np.array([
        [200, 150],
        [800, 200],
        [750, 850],
        [150, 800]
    ], dtype="float32")

    warped, ordered, (tgt_w, tgt_h) = PerspectiveCorrectionService.warp_perspective(img, corners)
    assert warped is not None
    assert tgt_w > 0
    assert tgt_h > 0
    assert warped.shape == (tgt_h, tgt_w, 3)


def test_order_points_cross_45_deg():
    # 45-degree rotated diamond / cross document corners
    pts = np.array([
        [500, 500],  # Bottom
        [300, 100],  # Top
        [100, 300],  # Left
        [500, 100],  # Unused; use actual rotated rect:
    ], dtype="float32")
    # Symmetric 45-deg diamond centered at (300, 300)
    diamond = np.array([
        [300, 480],  # Bottom
        [480, 300],  # Right
        [300, 120],  # Top
        [120, 300],  # Left
    ], dtype="float32")

    ordered = PerspectiveCorrectionService.order_points(diamond)
    valid, reason = PerspectiveCorrectionService.validate_quadrilateral(ordered, (600, 600))
    assert valid is True, reason
    # Top (300, 120) has smallest x+y=420 (tie with Left 120+300=420 -> first in clockwise order)
    # Clockwise order must be preserved without self-intersection
    assert ordered.shape == (4, 2)


def test_detect_corners_cross_tilted_document():
    import cv2
    from app.services.corner_detection import CornerDetectionService

    # Create a dark textured background with a bright 40-degree cross-tilted document
    img = np.full((640, 640, 3), 40, dtype=np.uint8)
    doc_poly = np.array([
        [240, 90],
        [520, 230],
        [390, 530],
        [110, 390],
    ], dtype=np.int32)
    cv2.fillPoly(img, [doc_poly], (240, 240, 240))

    corners, method, _ = CornerDetectionService.detect_document_corners(img)
    assert corners is not None
    assert corners.shape == (4, 2)
    assert method != "frame_boundary"

    valid, reason = PerspectiveCorrectionService.validate_quadrilateral(corners, img.shape[:2])
    assert valid is True, reason


def test_detect_corners_cross_document_encloses_inner_lines():
    import cv2
    from app.services.corner_detection import CornerDetectionService

    # Dark desk with a bright cross-tilted bill containing strong inner table lines
    img = np.full((640, 640, 3), 35, dtype=np.uint8)
    doc_poly = np.array([
        [240, 80],
        [540, 230],
        [390, 540],
        [90, 390],
    ], dtype=np.int32)
    cv2.fillPoly(img, [doc_poly], (245, 245, 245))

    # Draw strong dark inner table box & text-like lines inside the document
    inner_poly = np.array([
        [260, 150],
        [460, 250],
        [370, 440],
        [170, 340],
    ], dtype=np.int32)
    cv2.polylines(img, [inner_poly], isClosed=True, color=(30, 30, 30), thickness=3)

    corners, method, _ = CornerDetectionService.detect_document_corners(img, fast_mode=True)
    assert corners is not None
    assert method != "frame_boundary"

    # Every inner table corner must be enclosed inside the detected outer quadrilateral
    detected_poly = corners.reshape(-1, 1, 2).astype(np.float32)
    for pt in inner_poly:
        dist = cv2.pointPolygonTest(detected_poly, (float(pt[0]), float(pt[1])), measureDist=True)
        assert dist >= 0, f"Detected corners cut off inner point {pt} (dist={dist:.1f})"
