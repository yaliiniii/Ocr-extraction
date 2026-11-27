import pytest
from app.schemas.document import ExtractedTextBox
from app.services.data_extraction import BillExtractor, parse_date_candidate, is_valid_roll_number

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

def test_roll_number_never_extracts_amount_or_amounti():
    """Verify that table headers like AMOUNT or AMOUNTI are NEVER extracted as Roll Number."""
    # Scenario 1: Table layout with headers [Roll No] [AMOUNTI] and rows below [2024CS089] [50000.00]
    boxes = [
        make_box("CITY ENGINEERING COLLEGE", 100, 30, w=300),
        make_box("FEE RECEIPT", 180, 70, w=150),
        make_box("Roll No", 50, 120, w=100),
        make_box("AMOUNTI", 180, 120, w=100),  # Adjacent right is OCR error of 'AMOUNT'
        make_box("2024CS089", 50, 160, w=100),  # Actual roll number is below!
        make_box("50000.00", 180, 160, w=100),  # Fee amount
    ]
    raw_text = "\n".join([b.text for b in boxes])
    data = BillExtractor.extract(boxes, raw_text)

    dyn_map = {f.label: f.value for f in data.dynamic_fields}
    roll_val = dyn_map.get("Roll No / Student ID")
    
    # Must NOT be AMOUNTI or AMOUNT! Must be the real roll number 2024CS089!
    assert roll_val != "AMOUNTI"
    assert roll_val != "AMOUNT"
    assert roll_val == "2024CS089"

def test_roll_number_with_no_valid_digits_returns_none():
    """If adjacent box only contains dictionary table headers like AMOUNT, PARTICULARS, reject it."""
    boxes = [
        make_box("Roll No", 50, 120, w=100),
        make_box("AMOUNTI", 180, 120, w=100),
        make_box("PARTICULARS", 50, 160, w=100),
    ]
    raw_text = "\n".join([b.text for b in boxes])
    data = BillExtractor.extract(boxes, raw_text)
    dyn_map = {f.label: f.value for f in data.dynamic_fields}

    assert "Roll No / Student ID" not in dyn_map

def test_date_extraction_with_spaced_ocr_delimiters():
    """PaddleOCR often puts spaces around punctuation (e.g. '23 / 11 / 2026'). Verify robust extraction."""
    variations = [
        ("Date: 23 / 11 / 2026", "23/11/2026"),
        ("Date : 23 - 11 - 2026", "23/11/2026"),
        ("Dated: 23 . 11 . 2026", "23/11/2026"),
        ("Receipt Date: 23/11/2026", "23/11/2026"),
        ("Payment Date: 23/11/26", "23/11/2026"),
        ("Date: 23-Nov-2026", "23 Nov 2026"),
        ("Date: 23rd Nov 2026", "23 Nov 2026"),
        ("Date: November 23, 2026", "23 Nov 2026"),
        ("Dt: 15/08/2025", "15/08/2025"),
    ]

    for label_text, expected in variations:
        boxes = [
            make_box("ST. JOSEPH COLLEGE", 100, 30, w=250),
            make_box(label_text, 50, 100, w=200),
            make_box("Total: 5000.00", 50, 180, w=150),
        ]
        raw_text = "\n".join([b.text for b in boxes])
        data = BillExtractor.extract(boxes, raw_text)
        dyn_map = {f.label: f.value for f in data.dynamic_fields}
        date_val = dyn_map.get("Payment / Bill Date")

        assert date_val == expected, f"Failed for '{label_text}': got '{date_val}', expected '{expected}'"

def test_date_extraction_adjacent_box():
    """Verify date when label and value are in separate bounding boxes with spaces."""
    boxes = [
        make_box("ABC COLLEGE", 100, 30, w=200),
        make_box("Date :", 50, 100, w=80),
        make_box("23 / 11 / 2026", 150, 100, w=140),  # Adjacent right box
    ]
    raw_text = "\n".join([b.text for b in boxes])
    data = BillExtractor.extract(boxes, raw_text)
    dyn_map = {f.label: f.value for f in data.dynamic_fields}
    assert dyn_map.get("Payment / Bill Date") == "23/11/2026"

def test_candidate_date_parser_standalone():
    """Unit test for parse_date_candidate parser function."""
    assert parse_date_candidate("23 / 11 / 2026") == "23/11/2026"
    assert parse_date_candidate("23 - 11 - 2026") == "23/11/2026"
    assert parse_date_candidate("23 . 11 . 2026") == "23/11/2026"
    assert parse_date_candidate("23-Nov-2026") == "23 Nov 2026"
    assert parse_date_candidate("23rd Nov 2026") == "23 Nov 2026"
    assert parse_date_candidate("23/11/26") == "23/11/2026"
    assert parse_date_candidate("2026-11-23") == "23/11/2026"
    assert parse_date_candidate("November 23, 2026") == "23 Nov 2026"
    assert parse_date_candidate("15th August 2025") == "15 Aug 2025"
    assert parse_date_candidate("AMOUNTI") is None
    assert parse_date_candidate("Random text") is None

def test_is_valid_roll_number_validator():
    """Unit test for is_valid_roll_number."""
    assert not is_valid_roll_number("AMOUNTI")
    assert not is_valid_roll_number("AMOUNT")
    assert not is_valid_roll_number("AMOUNT1")
    assert not is_valid_roll_number("TOTAL")
    assert not is_valid_roll_number("FEES")
    assert not is_valid_roll_number("PARTICULARS")
    assert not is_valid_roll_number("5000.00")
    assert is_valid_roll_number("2024CS089")
    assert is_valid_roll_number("1042")
    assert is_valid_roll_number("CS/24/01")
    assert is_valid_roll_number("REG-9910")
    assert is_valid_roll_number("18BCE1042")
