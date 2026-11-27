import logging
import math
from typing import Optional, List, Tuple
import cv2
import numpy as np
from app.services.image_preprocessing import ImagePreprocessor
from app.services.perspective_correction import PerspectiveCorrectionService

logger = logging.getLogger(__name__)

class CornerDetectionService:
    """Service to detect the 4 corners of a document in an image using DocAligner
    with multi-method geometric contour fallbacks and coordinate scaling.
    """

    _docaligner_model = None
    _init_attempted = False

    @classmethod
    def get_docaligner_model(cls):
        """Lazy loader for DocAligner model to avoid startup delays."""
        if cls._docaligner_model is None and not cls._init_attempted:
            cls._init_attempted = True
            try:
                from docaligner import DocAligner
                logger.info("Initializing DocAligner model...")
                cls._docaligner_model = DocAligner()
                logger.info("DocAligner model initialized successfully.")
            except Exception as e:
                logger.warning(f"Failed to initialize DocAligner: {e}. Will rely on geometric fallback.")
                cls._docaligner_model = None
        return cls._docaligner_model

    @staticmethod
    def _rotate_image_expanded(image: np.ndarray, angle_deg: float) -> Tuple[np.ndarray, np.ndarray]:
        """Rotates image around its center with expanded bounds so corners are never clipped.

        Returns (rotated_image, affine_matrix_2x3).
        """
        h, w = image.shape[:2]
        cx, cy = w / 2.0, h / 2.0
        M = cv2.getRotationMatrix2D((cx, cy), angle_deg, 1.0)
        cos_a = abs(M[0, 0])
        sin_a = abs(M[0, 1])
        new_w = int(math.ceil(h * sin_a + w * cos_a))
        new_h = int(math.ceil(h * cos_a + w * sin_a))
        M[0, 2] += (new_w / 2.0) - cx
        M[1, 2] += (new_h / 2.0) - cy
        rotated = cv2.warpAffine(
            image, M, (new_w, new_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
        )
        return rotated, M

    @staticmethod
    def _estimate_deskew_angle(image: np.ndarray) -> Optional[float]:
        """Fast (~1-2ms) dominant line orientation estimator in [-45, +45] deg.

        Returns the deskew rotation angle needed to bring a tilted/cross document upright,
        or None if the image is already nearly axis-aligned or has no strong lines.
        """
        h, w = image.shape[:2]
        scale = min(1.0, 240.0 / max(h, w))
        small = cv2.resize(image, (int(w * scale), int(h * scale))) if scale < 1.0 else image
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 40, 130)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180.0, threshold=30, minLineLength=30, maxLineGap=15)
        if lines is None or len(lines) < 2:
            return None

        angles = []
        weights = []
        for seg in lines[:, 0, :]:
            x1, y1, x2, y2 = map(float, seg)
            length = math.hypot(x2 - x1, y2 - y1)
            deg = math.degrees(math.atan2(y2 - y1, x2 - x1))
            # Fold into [-45, +45] modulo 90 so horizontal & vertical edges vote together
            deg = ((deg + 45.0) % 90.0) - 45.0
            angles.append(deg)
            weights.append(length)

        # Weighted circular/histogram bin (5 deg bins from -45 to +45)
        bins = np.zeros(18, dtype=np.float64)
        for deg, wt in zip(angles, weights):
            b = min(max(int((deg + 45.0) / 5.0), 0), 17)
            bins[b] += wt
        dom_deg = -45.0 + (int(np.argmax(bins)) + 0.5) * 5.0
        if abs(dom_deg) < 10.0:
            return None
        # cv2.getRotationMatrix2D positive angle rotates counter-clockwise;
        # image y grows downward, so +dom_deg deskews a clockwise-tilted document.
        return dom_deg

    @classmethod
    def _try_docaligner_multi_angle(
        cls,
        model,
        image: np.ndarray,
        warnings: List[str],
        fast_mode: bool = False,
    ) -> Tuple[Optional[np.ndarray], str]:
        """Runs DocAligner at 0 deg first, then deskewed angle (and +/-45 deg if not fast_mode)."""
        h, w = image.shape[:2]

        # 1. Upright attempt (0 deg)
        upright_pts: Optional[np.ndarray] = None
        try:
            res = model(image)
            if res is not None and len(res) == 4:
                candidate = PerspectiveCorrectionService.order_points(np.array(res, dtype="float32"))
                valid, reason = PerspectiveCorrectionService.validate_quadrilateral(candidate, (h, w))
                if valid:
                    upright_pts = candidate
                else:
                    warnings.append(f"DocAligner 0deg rejected: {reason}")
        except Exception as e:
            warnings.append(f"DocAligner 0deg error: {e}")

        # If 0 deg succeeded and image is not strongly tilted (or covers most of frame), return it
        deskew = cls._estimate_deskew_angle(image)
        if upright_pts is not None:
            upright_area = float(cv2.contourArea(upright_pts.astype("int32")))
            if deskew is None or upright_area >= (w * h * 0.50):
                return upright_pts, "docaligner"

        # 2. Try deskewed pass guided by dominant Hough angle (more accurate for cross docs)
        candidate_angles: List[float] = []
        if deskew is not None:
            candidate_angles.append(deskew)
        if not fast_mode:
            for fallback_ang in (45.0, -45.0):
                if all(abs(fallback_ang - a) > 10.0 for a in candidate_angles):
                    candidate_angles.append(fallback_ang)

        for angle in candidate_angles:
            try:
                rot_img, M = cls._rotate_image_expanded(image, angle)
                res = model(rot_img)
                if res is not None and len(res) == 4:
                    rot_pts = np.array(res, dtype="float32")
                    inv_M = cv2.invertAffineTransform(M)
                    ones = np.ones((4, 1), dtype="float32")
                    orig_pts = np.hstack([rot_pts, ones]) @ inv_M.T
                    candidate = PerspectiveCorrectionService.order_points(orig_pts.astype("float32"))
                    valid, _ = PerspectiveCorrectionService.validate_quadrilateral(candidate, (h, w))
                    if valid:
                        if upright_pts is not None:
                            rot_area = float(cv2.contourArea(candidate.astype("int32")))
                            upright_area = float(cv2.contourArea(upright_pts.astype("int32")))
                            if rot_area <= upright_area * 1.15:
                                return upright_pts, "docaligner"
                        return candidate, "docaligner_rotated"
            except Exception as e:
                warnings.append(f"DocAligner {angle:+.0f}deg error: {e}")

        if upright_pts is not None:
            return upright_pts, "docaligner"

        return None, "none"

    @staticmethod
    def _intersect_lines(l1: Tuple[float, float, float, float], l2: Tuple[float, float, float, float]) -> Optional[Tuple[float, float]]:
        """Finds intersection point (x, y) of two segments/lines (x1, y1, x2, y2)."""
        x1, y1, x2, y2 = l1
        x3, y3, x4, y4 = l2
        denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(denom) < 1e-6:
            return None
        px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
        py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
        return (px, py)

    @classmethod
    def _detect_corners_hough_lines(cls, edge_map: np.ndarray, image_shape: Tuple[int, int]) -> Optional[np.ndarray]:
        """Detects 4 corners by clustering Hough line segments into two orthogonal groups
        and intersecting their extreme outer lines. Works at any tilt/cross angle.
        """
        h, w = image_shape[:2]
        min_len = max(min(h, w) * 0.18, 30.0)
        lines = cv2.HoughLinesP(edge_map, 1, np.pi / 180.0, threshold=50, minLineLength=min_len, maxLineGap=25)
        if lines is None or len(lines) < 4:
            return None

        # Compute orientation [0, pi) and length for each segment
        segments = []
        for seg in lines[:, 0, :]:
            x1, y1, x2, y2 = map(float, seg)
            length = math.hypot(x2 - x1, y2 - y1)
            angle = math.atan2(y2 - y1, x2 - x1) % math.pi
            segments.append((angle, length, (x1, y1, x2, y2)))

        # Pick dominant orientation weighted by length using 18-bin histogram (10 deg bins)
        bins = np.zeros(18, dtype=np.float64)
        for angle, length, _ in segments:
            b = int((angle / math.pi) * 18) % 18
            bins[b] += length
        dom_bin = int(np.argmax(bins))
        dom_angle = (dom_bin + 0.5) * (math.pi / 18.0)

        group_a = []
        group_b = []
        for angle, length, seg in segments:
            diff = abs(angle - dom_angle)
            diff = min(diff, math.pi - diff)
            if diff <= math.radians(22):
                group_a.append((length, seg))
            elif abs(diff - math.pi / 2.0) <= math.radians(22):
                group_b.append((length, seg))

        if len(group_a) < 2 or len(group_b) < 2:
            return None

        def pick_extreme_lines(group):
            # Use the longest line as reference normal, then evaluate ALL segments
            # in the group so shorter outer paper edges are never dropped in favor of inner table lines.
            group_sorted = sorted(group, key=lambda x: x[0], reverse=True)
            _, ref = group_sorted[0]
            dx, dy = ref[2] - ref[0], ref[3] - ref[1]
            norm_len = math.hypot(dx, dy) + 1e-6
            nx, ny = -dy / norm_len, dx / norm_len
            projected = []
            for _, s in group_sorted:
                mx, my = (s[0] + s[2]) * 0.5, (s[1] + s[3]) * 0.5
                projected.append((mx * nx + my * ny, s))
            projected.sort(key=lambda x: x[0])
            return projected[0][1], projected[-1][1]

        a1, a2 = pick_extreme_lines(group_a)
        b1, b2 = pick_extreme_lines(group_b)

        corners = []
        for la in (a1, a2):
            for lb in (b1, b2):
                pt = cls._intersect_lines(la, lb)
                if pt is None:
                    return None
                corners.append(pt)

        ordered = PerspectiveCorrectionService.order_points(np.array(corners, dtype="float32"))
        valid, _ = PerspectiveCorrectionService.validate_quadrilateral(ordered, (h, w))
        return ordered if valid else None

    @classmethod
    def detect_corners_contour_fallback(cls, image: np.ndarray) -> Optional[np.ndarray]:
        """Multi-technique computer vision fallback for document boundary detection.

        Employs adaptive Otsu-Canny, morphological gradients, LAB adaptive thresholding,
        border-padded contour extraction, and orthogonal Hough-line intersection.
        """
        try:
            h, w = image.shape[:2]
            img_area = float(w * h)
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

            # Pre-filter to reduce surface noise
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)

            ksize = 3 if max(h, w) < 700 else 5
            dilate_iters = 1 if max(h, w) < 700 else 2
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (ksize, ksize))

            edge_maps = []

            # Technique 1: Otsu-guided adaptive Canny
            high_thresh, _ = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            low_thresh = max(0.4 * high_thresh, 20.0)
            canny_otsu = cv2.Canny(blurred, low_thresh, high_thresh)
            edge_maps.append(cv2.dilate(canny_otsu, kernel, iterations=dilate_iters))

            # Technique 2: Morphological Gradient (effective on textured wooden tables & cloth)
            morph_grad = cv2.morphologyEx(blurred, cv2.MORPH_GRADIENT, kernel)
            _, morph_thresh = cv2.threshold(morph_grad, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            edge_maps.append(cv2.dilate(morph_thresh, kernel, iterations=1))

            # Technique 3: Direct edge detection with lower threshold
            canny_low = cv2.Canny(blurred, 30, 120)
            edge_maps.append(cv2.dilate(canny_low, kernel, iterations=dilate_iters))

            # Technique 4: LAB luminance adaptive threshold (handles angled docs on uneven lighting)
            lab_l = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)[:, :, 0]
            lab_blur = cv2.GaussianBlur(lab_l, (5, 5), 0)
            adapt = cv2.adaptiveThreshold(
                lab_blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 21, 5
            )
            adapt_edges = cv2.Canny(adapt, 50, 150)
            edge_maps.append(cv2.dilate(adapt_edges, kernel, iterations=1))

            best_candidate: Optional[np.ndarray] = None
            best_area = 0.0
            pad = 10

            for edge_map in edge_maps:
                # Pad border so contours touching the frame edge still close cleanly
                padded = cv2.copyMakeBorder(edge_map, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
                contours, _ = cv2.findContours(padded, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
                if not contours:
                    continue

                # Sort by area descending
                sorted_contours = sorted(contours, key=cv2.contourArea, reverse=True)[:8]

                for cnt in sorted_contours:
                    hull = cv2.convexHull(cnt)
                    c_area = cv2.contourArea(hull)
                    if c_area < img_area * 0.15 or c_area <= best_area:
                        continue

                    peri = cv2.arcLength(hull, True)

                    # 1. Try polygon approximation on convex hull with tight epsilons
                    # so corners are never cut inward across document text lines.
                    found_approx = False
                    for eps in [0.01, 0.015, 0.02, 0.025]:
                        approx = cv2.approxPolyDP(hull, eps * peri, True)
                        if len(approx) == 4:
                            pts = approx.reshape(4, 2).astype("float32") - pad
                            pts[:, 0] = np.clip(pts[:, 0], 0, w)
                            pts[:, 1] = np.clip(pts[:, 1], 0, h)
                            ordered = PerspectiveCorrectionService.order_points(pts)
                            valid, _ = PerspectiveCorrectionService.validate_quadrilateral(ordered, (h, w))
                            if valid:
                                best_candidate = ordered
                                best_area = c_area
                                found_approx = True
                                break

                    if found_approx:
                        continue

                    # 2. Try Minimum Area Bounding Box (handles crumpled or rounded corners)
                    rect = cv2.minAreaRect(hull)
                    box = cv2.boxPoints(rect).astype("float32") - pad
                    box[:, 0] = np.clip(box[:, 0], 0, w)
                    box[:, 1] = np.clip(box[:, 1], 0, h)
                    ordered_box = PerspectiveCorrectionService.order_points(box)
                    valid_box, _ = PerspectiveCorrectionService.validate_quadrilateral(ordered_box, (h, w))
                    if valid_box and c_area > best_area:
                        # Verify contour tightly fills the bounding box (>= 78%)
                        box_area = float(rect[1][0] * rect[1][1])
                        if box_area > 0 and (c_area / box_area) >= 0.78:
                            best_candidate = ordered_box
                            best_area = c_area

            if best_candidate is not None:
                return best_candidate

            # 3. Orthogonal Hough-line intersection fallback (robust to broken/cross edges)
            return cls._detect_corners_hough_lines(canny_otsu, (h, w))
        except Exception as e:
            logger.debug(f"Contour fallback detection error: {e}")
            return None

    @classmethod
    def detect_document_corners(
        cls,
        original_image: np.ndarray,
        max_inference_dim: int = 640,
        fast_mode: bool = False,
    ) -> Tuple[Optional[np.ndarray], str, List[str]]:
        """Detects 4 document corners on the image.

        Scales image for fast inference, runs DocAligner (0 deg, plus +/-45 deg when not in fast_mode),
        applies multi-technique contour & Hough-line fallbacks, and rescales coordinates.
        Returns (corners_on_original_image, method_used, warnings).
        """
        warnings: List[str] = []
        h, w = original_image.shape[:2]

        # 1. Scale image preserving aspect ratio
        resized, scale_x, scale_y = ImagePreprocessor.resize_with_aspect_ratio(
            original_image, max_dim=max_inference_dim
        )

        # 2. Attempt DocAligner detection on raw resized image
        model = cls.get_docaligner_model()
        detected_pts: Optional[np.ndarray] = None
        method = "none"

        if model is not None:
            detected_pts, method = cls._try_docaligner_multi_angle(
                model, resized, warnings, fast_mode=fast_mode
            )

        # 3. Verify DocAligner didn't snap to an inner table/border box, or run fallback if DocAligner failed
        if detected_pts is not None:
            doc_area = float(cv2.contourArea(detected_pts.astype("int32")))
            r_h, r_w = resized.shape[:2]
            r_area = float(r_h * r_w)
            if doc_area < r_area * 0.55:
                outer_pts = cls.detect_corners_contour_fallback(resized)
                if outer_pts is not None:
                    outer_area = float(cv2.contourArea(outer_pts.astype("int32")))
                    centroid = np.mean(detected_pts, axis=0)
                    inside = cv2.pointPolygonTest(
                        outer_pts.reshape(-1, 1, 2).astype(np.float32),
                        (float(centroid[0]), float(centroid[1])),
                        False,
                    ) >= 0
                    # Only override if outer contour is a plausible paper boundary (1.25x-2.4x inner box, not whole desk)
                    if inside and doc_area * 1.25 < outer_area < min(doc_area * 2.4, r_area * 0.85):
                        detected_pts = outer_pts
                        method = "geometric_contour_outer"
                        warnings.append("DocAligner snapped to inner box; expanded to outer document boundary.")
        else:
            enhanced = ImagePreprocessor.enhance_for_detection(resized)
            contour_pts = cls.detect_corners_contour_fallback(enhanced)
            if contour_pts is not None:
                detected_pts = contour_pts
                method = "geometric_contour"
            else:
                warnings.append("Geometric contour fallback did not locate a distinct table boundary.")

        # 4. If detected, rescale corners back to original image space
        if detected_pts is not None:
            orig_pts = detected_pts.copy()
            orig_pts[:, 0] = orig_pts[:, 0] / scale_x
            orig_pts[:, 1] = orig_pts[:, 1] / scale_y

            # Tiny outward safety margin (0.5%) from centroid to avoid rounding-error clipping
            centroid = np.mean(orig_pts, axis=0)
            orig_pts = centroid + (orig_pts - centroid) * 1.005

            # Clip within boundaries
            orig_pts[:, 0] = np.clip(orig_pts[:, 0], 0, w)
            orig_pts[:, 1] = np.clip(orig_pts[:, 1], 0, h)

            ordered_orig = PerspectiveCorrectionService.order_points(orig_pts)
            valid, reason = PerspectiveCorrectionService.validate_quadrilateral(
                ordered_orig, (h, w)
            )
            if valid:
                return ordered_orig, method, warnings
            else:
                warnings.append(f"Rescaled coordinates failed validation: {reason}")

        # 5. Full-frame boundary fallback (when document fills the camera frame)
        # If the user held the mobile camera close to the bill, the document edges align with the camera frame.
        pad_x = max(int(w * 0.01), 2)
        pad_y = max(int(h * 0.01), 2)
        frame_corners = np.array([
            [pad_x, pad_y],
            [w - pad_x, pad_y],
            [w - pad_x, h - pad_y],
            [pad_x, h - pad_y]
        ], dtype="float32")

        return frame_corners, "frame_boundary", warnings
