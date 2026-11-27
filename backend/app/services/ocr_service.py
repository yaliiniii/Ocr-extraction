import os
from pathlib import Path

# Setup environment caches inside workspace / temporary locations
BASE_DIR = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = BASE_DIR / ".cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
(CACHE_DIR / "matplotlib").mkdir(parents=True, exist_ok=True)
(CACHE_DIR / "paddlex").mkdir(parents=True, exist_ok=True)
(CACHE_DIR / "paddle").mkdir(parents=True, exist_ok=True)

os.environ.setdefault("MPLCONFIGDIR", str(CACHE_DIR / "matplotlib"))
os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(CACHE_DIR / "paddlex"))
os.environ.setdefault("PADDLE_HOME", str(CACHE_DIR / "paddle"))
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")

import logging
from typing import List, Dict, Any, Tuple
import numpy as np
from app.schemas.document import ExtractedTextBox

logger = logging.getLogger(__name__)

class OCRService:
    """Service wrapping PaddleOCR for oriented text detection, recognition,

    and bounding box coordinate preservation across PaddleOCR versions 2.x and 3.x.

    """

    _ocr_instance = None
    _init_attempted = False

    @classmethod
    def get_ocr_engine(cls):
        """Lazy initialization of PaddleOCR instance."""
        if cls._ocr_instance is None and not cls._init_attempted:
            cls._init_attempted = True
            try:
                from paddleocr import PaddleOCR
                logger.info("Initializing PaddleOCR engine (use_angle_cls=True, lang='en')...")
                cls._ocr_instance = PaddleOCR(use_angle_cls=True, lang="en")
                logger.info("PaddleOCR engine initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize PaddleOCR: {e}")
                cls._ocr_instance = None
        return cls._ocr_instance

    @classmethod
    def extract_text(cls, image: np.ndarray) -> Tuple[List[ExtractedTextBox], str]:
        """Extracts text, bounding boxes, and confidence scores from image.

        Returns (list_of_ExtractedTextBox, joined_raw_text).

        """
        engine = cls.get_ocr_engine()
        if engine is None:
            raise RuntimeError("PaddleOCR engine is not available or failed to initialize.")

        try:
            results = engine.ocr(image)
        except Exception as e:
            logger.error(f"PaddleOCR execution error: {e}")
            raise RuntimeError(f"OCR execution failed: {e}")

        extracted_boxes: List[ExtractedTextBox] = []
        raw_lines: List[str] = []

        if not results or results[0] is None:
            return extracted_boxes, ""

        first_res = results[0]

        # Case 1: PaddleOCR 3.x / PaddleX OCRResult dict-like format
        if isinstance(first_res, dict) or hasattr(first_res, "keys") or hasattr(first_res, "rec_texts"):
            texts = first_res.get("rec_texts", [])
            scores = first_res.get("rec_scores", [])
            polys = first_res.get("dt_polys")
            if polys is None:
                polys = first_res.get("rec_polys", [])

            for i in range(len(texts)):
                t_str = str(texts[i]).strip()
                score = float(scores[i]) if i < len(scores) else 0.0
                poly = polys[i] if i < len(polys) else []
                if hasattr(poly, "tolist"):
                    poly = poly.tolist()

                box_pts = []
                for pt in poly:
                    if hasattr(pt, "__len__") and len(pt) >= 2:
                        box_pts.append([float(pt[0]), float(pt[1])])

                if t_str:
                    extracted_boxes.append(ExtractedTextBox(
                        text=t_str,
                        confidence=round(score, 4),
                        box=box_pts if len(box_pts) == 4 else [[0.0, 0.0], [100.0, 0.0], [100.0, 30.0], [0.0, 30.0]]
                    ))
                    raw_lines.append(t_str)

        # Case 2: PaddleOCR 2.x list of [[box_coords], (text, conf)]
        elif isinstance(first_res, list):
            for item in first_res:
                if not item or len(item) < 2:
                    continue
                box_coords = item[0]
                text_info = item[1]

                text_str = str(text_info[0]).strip()
                confidence = float(text_info[1]) if len(text_info) > 1 else 0.0

                if text_str:
                    extracted_boxes.append(ExtractedTextBox(
                        text=text_str,
                        confidence=round(confidence, 4),
                        box=[[float(pt[0]), float(pt[1])] for pt in box_coords]
                    ))
                    raw_lines.append(text_str)

        raw_text = "\n".join(raw_lines)
        return extracted_boxes, raw_text
