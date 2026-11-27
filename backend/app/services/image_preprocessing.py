import io
import logging
from typing import Tuple, Dict, Any, Optional
import cv2
import numpy as np
from PIL import Image, ExifTags

logger = logging.getLogger(__name__)

class ImagePreprocessor:
    """Handles image input decoding, EXIF orientation correction,

    aspect-ratio preserving scaling, and image enhancements.

    """

    @staticmethod
    def decode_and_correct_exif(image_bytes: bytes) -> np.ndarray:
        """Decodes raw image bytes and corrects orientation based on EXIF tags."""
        try:
            pil_img = Image.open(io.BytesIO(image_bytes))
            
            # Extract EXIF orientation if available
            try:
                for orientation in ExifTags.TAGS.keys():
                    if ExifTags.TAGS[orientation] == "Orientation":
                        break
                
                exif = pil_img._getexif()
                if exif is not None and orientation in exif:
                    orientation_value = exif[orientation]
                    if orientation_value == 3:
                        pil_img = pil_img.rotate(180, expand=True)
                    elif orientation_value == 6:
                        pil_img = pil_img.rotate(270, expand=True)
                    elif orientation_value == 8:
                        pil_img = pil_img.rotate(90, expand=True)
            except Exception as exif_err:
                logger.debug(f"EXIF parsing skipped: {exif_err}")

            # Ensure RGB format
            if pil_img.mode != "RGB":
                pil_img = pil_img.convert("RGB")

            # Convert to OpenCV BGR numpy array
            rgb_array = np.array(pil_img)
            bgr_array = cv2.cvtColor(rgb_array, cv2.COLOR_RGB2BGR)
            return bgr_array
        except Exception as e:
            logger.error(f"Failed to decode image: {e}")
            raise ValueError(f"Invalid or corrupted image format: {e}")

    @staticmethod
    def resize_with_aspect_ratio(
        image: np.ndarray, max_dim: int = 1280
    ) -> Tuple[np.ndarray, float, float]:
        """Resizes the image preserving aspect ratio so that max(width, height) <= max_dim.

        Returns (resized_image, scale_x, scale_y).

        Scale factor allows mapping coordinates back to original size:

        orig_x = resized_x / scale_x

        """
        h, w = image.shape[:2]
        if max(h, w) <= max_dim:
            return image.copy(), 1.0, 1.0

        scale = max_dim / float(max(h, w))
        new_w = int(round(w * scale))
        new_h = int(round(h * scale))

        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
        scale_x = new_w / float(w)
        scale_y = new_h / float(h)
        return resized, scale_x, scale_y

    @staticmethod
    def enhance_for_detection(image: np.ndarray) -> np.ndarray:
        """Applies gentle bilateral filter and contrast adjustment to aid edge detection

        without destroying text or fine edges.

        """
        # Bilateral filter smoothens textures while preserving edges
        smoothed = cv2.bilateralFilter(image, d=7, sigmaColor=50, sigmaSpace=50)
        return smoothed

    @staticmethod
    def enhance_for_ocr(image: np.ndarray) -> np.ndarray:
        """Enhances contrast for OCR readability using CLAHE on luminance."""
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_enhanced = clahe.apply(l)
        enhanced_lab = cv2.merge((l_enhanced, a, b))
        return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)
