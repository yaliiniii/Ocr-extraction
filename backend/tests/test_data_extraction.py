import pytest
from app.schemas.document import ExtractedTextBox
from app.services.data_extraction import BillExtractor, PassbookExtractor

def make_box(text: str, x: float, y: float, w: float = 120.0, h: float = 25.0, conf: float = 0.95):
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

def test_bill_extraction_standard():
    boxes = [
        make_box("SUPER STORE MART", 100, 50, w=200, conf=0.98),
        make_box("Invoice No: INV-2024-5541", 50, 120, conf=0.94),
        make_box("Date: 15-11-2024", 400, 120, conf=0.96),
        make_box("Customer: John Smith", 50, 160, conf=0.92),
        make_box("Subtotal: 800.00", 350, 400, conf=0.90),
        make_box("Tax Amount: 80.00", 350, 440, conf=0.91),
        make_box("Grand Total: 880.00 INR", 350, 480, conf=0.95),
    ]
    raw_text = "\n".join([b.text for b in boxes])

    bill_data = BillExtractor.extract(boxes, raw_text)
    assert bill_data.bill_number == "INV-2024-5541"
    assert "2024" in bill_data.date
    assert bill_data.total_amount == "880.00"
    assert bill_data.tax_amount == "80.00"
    assert bill_data.currency == "INR"
    assert bill_data.vendor_name == "SUPER STORE MART"
    assert "John Smith" in bill_data.customer_name
    assert bill_data.processing_status == "completed"

def test_passbook_extraction_standard():
    boxes = [
        make_box("STATE BANK OF INDIA", 150, 40, w=250, conf=0.97),
        make_box("Branch: Indiranagar", 50, 100, conf=0.93),
        make_box("IFSC: SBIN0004567", 50, 140, conf=0.95),
        make_box("Account Holder: Jane Doe", 50, 180, conf=0.94),
        make_box("A/C No: 12345678901234", 50, 220, conf=0.96),
        make_box("Account Type: Savings", 50, 260, conf=0.91),
    ]
    raw_text = "\n".join([b.text for b in boxes])

    pb_data = PassbookExtractor.extract(boxes, raw_text)
    assert pb_data.bank_name == "State Bank of India"
    assert pb_data.account_number == "12345678901234"
    assert pb_data.ifsc_code == "SBIN0004567"
    assert pb_data.branch_name == "Indiranagar"
    assert "Jane Doe" in pb_data.account_holder_name
    assert pb_data.account_type == "Savings"
    assert pb_data.processing_status == "completed"

def test_missing_fields_graceful_handling():
    # Empty or sparse OCR result should return null without crashing
    boxes = [
        make_box("Random flyer text", 50, 50, conf=0.6)
    ]
    bill_data = BillExtractor.extract(boxes, "Random flyer text")
    assert bill_data.bill_number is None
    assert bill_data.total_amount is None
    assert bill_data.processing_status in ("partial", "warning")
