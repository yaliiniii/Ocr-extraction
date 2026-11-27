from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
SAMPLES_DIR = Path(__file__).resolve().parent / "samples"

def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "Smart Document Scanner" in data["service"]

def test_invalid_document_type():
    img_path = SAMPLES_DIR / "sample_bill_clean.png"
    with open(img_path, "rb") as f:
        response = client.post(
            "/api/document-scan",
            files={"image": ("bill.png", f, "image/png")},
            data={"document_type": "invalid_type"}
        )
    assert response.status_code == 400
    assert "Invalid document_type" in response.json()["detail"]

def test_unsupported_file_format():
    txt_path = SAMPLES_DIR / "sample_invalid.txt"
    with open(txt_path, "rb") as f:
        response = client.post(
            "/api/document-scan",
            files={"image": ("test.txt", f, "text/plain")},
            data={"document_type": "bill"}
        )
    assert response.status_code == 400
    assert "Unsupported file format" in response.json()["detail"]

def test_low_resolution_image():
    low_res_path = SAMPLES_DIR / "sample_low_res.png"
    with open(low_res_path, "rb") as f:
        response = client.post(
            "/api/document-scan",
            files={"image": ("low.png", f, "image/png")},
            data={"document_type": "bill"}
        )
    assert response.status_code == 400
    assert "resolution too low" in response.json()["detail"].lower()

def test_scan_clean_bill():
    img_path = SAMPLES_DIR / "sample_bill_clean.png"
    with open(img_path, "rb") as f:
        response = client.post(
            "/api/document-scan",
            files={"image": ("sample_bill.png", f, "image/png")},
            data={"document_type": "bill"}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["document_type"] == "bill"
    assert "structured_data" in data
    # Verify core bill extracted fields
    struct = data["structured_data"]
    assert "INV-2026-8891" in (struct.get("bill_number") or "")
    assert "1540.50" in (struct.get("total_amount") or "")

def test_scan_perspective_bill():
    img_path = SAMPLES_DIR / "sample_bill_perspective.png"
    with open(img_path, "rb") as f:
        response = client.post(
            "/api/document-scan",
            files={"image": ("persp_bill.png", f, "image/png")},
            data={"document_type": "bill"}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["document_type"] == "bill"
    assert data["perspective_applied"] is True or data["detected_corners"] is not None
    assert isinstance(data.get("extraction_accuracy"), float)
    assert 0.0 <= data["extraction_accuracy"] <= 100.0

def test_scan_clean_passbook():
    img_path = SAMPLES_DIR / "sample_passbook_clean.png"
    with open(img_path, "rb") as f:
        response = client.post(
            "/api/document-scan",
            files={"image": ("passbook.png", f, "image/png")},
            data={"document_type": "bank_passbook"}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["document_type"] == "bank_passbook"
    assert isinstance(data.get("extraction_accuracy"), float)
    assert 0.0 <= data["extraction_accuracy"] <= 100.0
    struct = data["structured_data"]
    assert "State Bank of India" in (struct.get("bank_name") or "")
    assert "987654321012" in (struct.get("account_number") or "")
    assert "SBIN0001234" in (struct.get("ifsc_code") or "")

def test_detect_corners_endpoint():
    img_path = SAMPLES_DIR / "sample_bill_clean.png"
    with open(img_path, "rb") as f:
        response = client.post(
            "/api/detect-corners",
            files={"image": ("bill.png", f, "image/png")}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "corners" in data
    assert len(data["corners"]) == 4
    assert data["dimensions"]["width"] > 0
    assert data["dimensions"]["height"] > 0

def test_crop_document_endpoint():
    import json
    img_path = SAMPLES_DIR / "sample_bill_clean.png"
    test_corners = [[10, 10], [500, 10], [500, 400], [10, 400]]
    with open(img_path, "rb") as f:
        response = client.post(
            "/api/crop-document",
            files={"image": ("bill.png", f, "image/png")},
            data={"corners": json.dumps(test_corners)}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["cropped_image_base64"].startswith("data:image/jpeg;base64,")
    assert data["dimensions"]["width"] > 0
    assert data["dimensions"]["height"] > 0

