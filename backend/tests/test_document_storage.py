import numpy as np
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.document_storage import DocumentStorageService
from app.schemas.document import DynamicField

client = TestClient(app)

def test_document_storage_service_crud():
    # 1. Create mock images and dynamic fields
    orig_img = np.zeros((200, 200, 3), dtype=np.uint8)
    corr_img = np.zeros((180, 180, 3), dtype=np.uint8)
    
    dyn_fields = [
        DynamicField(key="college_name", label="College / Institute Name", value="ST. XAVIER'S COLLEGE"),
        DynamicField(key="student_name", label="Student Name", value="Alex Johnson"),
        DynamicField(key="fees_amount", label="Fees Amount", value="90000.00"),
        DynamicField(key="payment_date", label="Payment / Bill Date", value="18/11/2026"),
        DynamicField(key="roll_number", label="Roll No / Student ID", value="2024CS089"),
    ]
    structured_data = {
        "vendor_name": "ST. XAVIER'S COLLEGE",
        "customer_name": "Alex Johnson",
        "total_amount": "90000.00",
        "date": "18/11/2026"
    }

    # 2. Save document
    record = DocumentStorageService.save_document(
        document_type="bill",
        filename="college_receipt_test.jpg",
        original_image_bgr=orig_img,
        corrected_image_bgr=corr_img,
        dynamic_fields=dyn_fields,
        structured_data=structured_data,
        raw_text="ST. XAVIER'S COLLEGE Alex Johnson 90000.00 18/11/2026",
        processing_status="completed",
        warnings=[]
    )

    doc_id = record["id"]
    assert doc_id.startswith("doc_")
    assert record["document_type"] == "bill"
    assert record["summary"]["vendor_name"] == "ST. XAVIER'S COLLEGE"
    assert record["summary"]["total_amount"] == "90000.00"

    # 3. List documents
    docs = DocumentStorageService.list_documents()
    assert any(d["id"] == doc_id for d in docs)

    # Filter by type
    bill_docs = DocumentStorageService.list_documents(doc_type="bill")
    assert any(d["id"] == doc_id for d in bill_docs)

    pb_docs = DocumentStorageService.list_documents(doc_type="bank_passbook")
    assert not any(d["id"] == doc_id for d in pb_docs)

    # 4. Get specific document
    fetched = DocumentStorageService.get_document(doc_id)
    assert fetched is not None
    assert fetched["id"] == doc_id
    assert len(fetched["dynamic_fields"]) == 5
    assert fetched["corrected_image_base64"] is not None

    # 5. Delete document
    assert DocumentStorageService.delete_document(doc_id) is True
    assert DocumentStorageService.get_document(doc_id) is None


def test_api_stored_documents_endpoints():
    # Save a test doc
    orig_img = np.zeros((150, 150, 3), dtype=np.uint8)
    corr_img = np.zeros((150, 150, 3), dtype=np.uint8)
    record = DocumentStorageService.save_document(
        document_type="bill",
        filename="endpoint_test_bill.png",
        original_image_bgr=orig_img,
        corrected_image_bgr=corr_img,
        dynamic_fields=[DynamicField(key="total", label="Total Amount", value="500.00")],
        structured_data={"total_amount": "500.00"},
        raw_text="Total 500.00",
        processing_status="completed"
    )
    doc_id = record["id"]

    # Test GET /api/documents
    res = client.get("/api/documents")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert any(d["id"] == doc_id for d in data["documents"])

    # Test GET /api/documents/{doc_id}
    res_single = client.get(f"/api/documents/{doc_id}")
    assert res_single.status_code == 200
    single_data = res_single.json()
    assert single_data["document"]["id"] == doc_id
    assert single_data["document"]["structured_data"]["total_amount"] == "500.00"

    # Test DELETE /api/documents/{doc_id}
    res_del = client.delete(f"/api/documents/{doc_id}")
    assert res_del.status_code == 200
    assert res_del.json()["success"] is True

    # Confirm 404 after deletion
    res_after = client.get(f"/api/documents/{doc_id}")
    assert res_after.status_code == 404
