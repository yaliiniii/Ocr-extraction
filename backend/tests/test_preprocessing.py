import pytest
import numpy as np
import cv2
from app.services.image_preprocessing import ImagePreprocessor

def test_decode_valid_image():
    # Create simple BGR test image
    img = np.zeros((200, 300, 3), dtype=np.uint8)
    img[:, :] = (120, 150, 180)
    _, buf = cv2.imencode(".png", img)
    
    decoded = ImagePreprocessor.decode_and_correct_exif(buf.tobytes())
    assert decoded is not None
    assert decoded.shape == (200, 300, 3)

def test_decode_corrupt_bytes():
    corrupt = b"not_an_image_binary_data"
    with pytest.raises(ValueError):
        ImagePreprocessor.decode_and_correct_exif(corrupt)

def test_resize_with_aspect_ratio_smaller_image():
    img = np.zeros((400, 600, 3), dtype=np.uint8)
    resized, scale_x, scale_y = ImagePreprocessor.resize_with_aspect_ratio(img, max_dim=1280)
    assert resized.shape == (400, 600, 3)
    assert scale_x == 1.0
    assert scale_y == 1.0

def test_resize_with_aspect_ratio_large_image():
    img = np.zeros((2000, 1000, 3), dtype=np.uint8)
    resized, scale_x, scale_y = ImagePreprocessor.resize_with_aspect_ratio(img, max_dim=1000)
    # Height was 2000, so it scales down to 1000, width should be 500
    assert resized.shape[0] == 1000
    assert resized.shape[1] == 500
    assert pytest.approx(scale_y, 0.01) == 0.5
    assert pytest.approx(scale_x, 0.01) == 0.5

def test_enhancements():
    img = np.random.randint(0, 255, (200, 200, 3), dtype=np.uint8)
    enhanced_det = ImagePreprocessor.enhance_for_detection(img)
    enhanced_ocr = ImagePreprocessor.enhance_for_ocr(img)
    assert enhanced_det.shape == (200, 200, 3)
    assert enhanced_ocr.shape == (200, 200, 3)
