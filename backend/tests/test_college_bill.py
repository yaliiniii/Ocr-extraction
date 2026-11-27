import pytest
from app.schemas.document import ExtractedTextBox
from app.services.data_extraction import BillExtractor

def make_box(text: str, x: float, y: float, w: float = 140.0, h: float = 25.0, conf: float = 0.96):
    return ExtractedTextBox(
        text=text,
        confidence=conf,
        box=[
            [x, y],
            [x + w, y],
            [x + w, y + h],
            [x, y + h]
        ]
    )

def test_college_fee_receipt_dynamic_extraction():
    boxes = [
        make_box("ST. XAVIER'S COLLEGE OF ENGINEERING", 100, 40, w=350, conf=0.98),
        make_box("STUDENT FEE RECEIPT", 200, 80, w=200, conf=0.95),
        make_box("Receipt No: REC-2026-9812", 50, 130, w=220, conf=0.96),
        make_box("Date: 18/11/2026", 450, 130, w=150, conf=0.97),
        make_box("Student Name: Alex Johnson", 50, 180, w=250, conf=0.95),
        make_box("Roll No: 2024CS089", 450, 180, w=180, conf=0.94),
        make_box("Course: B.Tech Computer Science", 50, 230, w=280, conf=0.95),
        make_box("Semester: 4th Semester", 450, 230, w=180, conf=0.93),
        make_box("Academic Year: 2025-2026", 50, 280, w=220, conf=0.92),
        make_box("Tuition Fee: 65000.00", 50, 350, w=200, conf=0.95),
        make_box("Hostel Fee: 25000.00", 50, 390, w=200, conf=0.94),
        make_box("Fees Amount: 90000.00", 50, 440, w=220, conf=0.98),
        make_box("Payment Mode: Online / UPI", 50, 500, w=220, conf=0.93),
    ]
    raw_text = "\n".join([b.text for b in boxes])

    bill_data = BillExtractor.extract(boxes, raw_text)
    
    # Check that dynamic fields were created
    dynamic_keys = {f.key: f.value for f in bill_data.dynamic_fields}
    dynamic_labels = {f.label: f.value for f in bill_data.dynamic_fields}

    print("Extracted Dynamic Fields:", dynamic_labels)

    # Verify that College Name, Student Name, Roll No, Course, Fees Amount are all present!
    assert "ST. XAVIER'S COLLEGE OF ENGINEERING" in dynamic_labels.get("College / Institute Name", "")
    assert "Alex Johnson" in dynamic_labels.get("Student Name", "")
    assert "2024CS089" in dynamic_labels.get("Roll No / Student ID", "")
    assert "B.Tech" in dynamic_labels.get("Course / Branch", "")
    assert "90000.00" in dynamic_labels.get("Fees Amount", "")
    assert "REC-2026-9812" in dynamic_labels.get("Receipt Number", "")
    assert "18/11/2026" in dynamic_labels.get("Payment / Bill Date", "")
    
    # Verify generic key-value discovery extracted extra fields:
    assert any("Tuition" in lbl for lbl in dynamic_labels)
    assert any("Hostel" in lbl for lbl in dynamic_labels)
    assert any("Academic" in lbl for lbl in dynamic_labels)
