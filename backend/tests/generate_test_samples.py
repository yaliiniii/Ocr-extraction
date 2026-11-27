import os
from pathlib import Path
import cv2
import numpy as np

OUTPUT_DIR = Path(__file__).resolve().parent / "samples"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def create_synthetic_bill(text_items, bg_color=(255, 255, 255), size=(800, 1000)):
    """Creates a synthetic bill document on a blank canvas."""
    img = np.full((size[1], size[0], 3), bg_color, dtype=np.uint8)
    
    # Outer document border
    cv2.rectangle(img, (20, 20), (size[0] - 20, size[1] - 20), (220, 220, 220), 2)
    # Header line
    cv2.line(img, (30, 110), (size[0] - 30, 110), (200, 200, 200), 2)

    for text, (x, y), scale, thickness in text_items:
        cv2.putText(
            img, text, (x, y),
            cv2.FONT_HERSHEY_SIMPLEX, scale, (30, 30, 30), thickness, cv2.LINE_AA
        )
    return img

def apply_perspective_distortion(doc_img, canvas_size=(1200, 1400)):
    """Places doc_img onto a background canvas and applies perspective warp."""
    dh, dw = doc_img.shape[:2]
    cw, ch = canvas_size

    # Background table/desk texture
    bg = np.full((ch, cw, 3), (70, 75, 80), dtype=np.uint8)
    # Add subtle texture noise
    noise = np.random.randint(-10, 10, bg.shape, dtype=np.int16)
    bg = np.clip(bg.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # Document corners in source
    src_pts = np.array([
        [0, 0],
        [dw, 0],
        [dw, dh],
        [0, dh]
    ], dtype=np.float32)

    # Target tilted corners on canvas
    dst_pts = np.array([
        [cw * 0.18, ch * 0.15],
        [cw * 0.85, ch * 0.22],
        [cw * 0.78, ch * 0.88],
        [cw * 0.12, ch * 0.80]
    ], dtype=np.float32)

    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped_doc = cv2.warpPerspective(doc_img, M, (cw, ch), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))

    # Mask and blend onto background
    mask = cv2.warpPerspective(np.full((dh, dw), 255, dtype=np.uint8), M, (cw, ch))
    inv_mask = cv2.bitwise_not(mask)

    bg_part = cv2.bitwise_and(bg, bg, mask=inv_mask)
    doc_part = cv2.bitwise_and(warped_doc, warped_doc, mask=mask)
    composite = cv2.add(bg_part, doc_part)
    return composite, dst_pts

def generate_all_samples():
    # 1. Clean Bill
    bill_items = [
        ("APEX RETAIL MART", (220, 75), 1.1, 2),
        ("TAX INVOICE", (310, 150), 0.8, 2),
        ("Invoice No: INV-2026-8891", (50, 220), 0.7, 2),
        ("Date: 2026-11-20", (520, 220), 0.7, 2),
        ("Customer: John Doe", (50, 290), 0.7, 2),
        ("GSTIN: 29ABCDE1234F1Z5", (50, 350), 0.65, 1),
        ("--------------------------------------------------", (50, 420), 0.7, 1),
        ("Item Description        Qty    Price    Total", (50, 470), 0.65, 2),
        ("1. Wireless Mouse        1     700.00   700.00", (50, 520), 0.6, 1),
        ("2. USB-C Cable           2     350.00   700.00", (50, 570), 0.6, 1),
        ("--------------------------------------------------", (50, 640), 0.7, 1),
        ("Tax Amount: 140.50", (450, 720), 0.7, 2),
        ("Grand Total: 1540.50 INR", (390, 780), 0.8, 2),
        ("Payment Mode: UPI Paid", (50, 850), 0.6, 1),
        ("Thank you for shopping with us!", (210, 920), 0.65, 1),
    ]
    clean_bill = create_synthetic_bill(bill_items)
    cv2.imwrite(str(OUTPUT_DIR / "sample_bill_clean.png"), clean_bill)

    # 2. Perspective Distorted Bill
    persp_bill, _ = apply_perspective_distortion(clean_bill)
    cv2.imwrite(str(OUTPUT_DIR / "sample_bill_perspective.png"), persp_bill)

    # 3. Clean Passbook
    passbook_items = [
        ("STATE BANK OF INDIA", (200, 70), 1.0, 2),
        ("SAVINGS BANK PASSBOOK", (240, 130), 0.7, 2),
        ("Branch: MG Road Bangalore", (60, 200), 0.65, 1),
        ("IFSC Code: SBIN0001234", (60, 260), 0.7, 2),
        ("Account Holder: John Doe", (60, 330), 0.7, 2),
        ("Account No: 987654321012", (60, 400), 0.75, 2),
        ("Account Type: Savings", (60, 470), 0.65, 1),
        ("CIF Number: 8812345678", (60, 540), 0.65, 1),
        ("Issue Date: 15/01/2026", (60, 610), 0.65, 1),
        ("Phone: 080-25589000", (60, 680), 0.6, 1),
    ]
    clean_passbook = create_synthetic_bill(passbook_items, size=(800, 800))
    cv2.imwrite(str(OUTPUT_DIR / "sample_passbook_clean.png"), clean_passbook)

    # 4. Perspective Distorted Passbook
    persp_passbook, _ = apply_perspective_distortion(clean_passbook)
    cv2.imwrite(str(OUTPUT_DIR / "sample_passbook_perspective.png"), persp_passbook)

    # 5. Invalid tiny low-res image (50x50)
    low_res = np.zeros((50, 50, 3), dtype=np.uint8)
    cv2.imwrite(str(OUTPUT_DIR / "sample_low_res.png"), low_res)

    # 6. Text file
    with open(OUTPUT_DIR / "sample_invalid.txt", "w") as f:
        f.write("Not an image file")

    print(f"Generated test samples successfully in {OUTPUT_DIR}")

if __name__ == "__main__":
    generate_all_samples()
