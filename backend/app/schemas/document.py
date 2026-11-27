from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class DocumentType(str, Enum):
    BILL = "bill"
    BANK_PASSBOOK = "bank_passbook"

class Point(BaseModel):
    x: float
    y: float

class CornerPoints(BaseModel):
    top_left: Point
    top_right: Point
    bottom_right: Point
    bottom_left: Point

    def to_list(self) -> List[List[float]]:
        return [
            [self.top_left.x, self.top_left.y],
            [self.top_right.x, self.top_right.y],
            [self.bottom_right.x, self.bottom_right.y],
            [self.bottom_left.x, self.bottom_left.y],
        ]

class ExtractedTextBox(BaseModel):
    text: str
    confidence: float
    box: List[List[float]]  # 4 vertices [[x, y], ...]

class FieldResult(BaseModel):
    value: Optional[str] = None
    confidence: float = 0.0
    needs_review: bool = False
    source_label: Optional[str] = None

class DynamicField(BaseModel):
    key: str
    label: str
    value: str
    confidence: float = 0.9
    needs_review: bool = False
    category: Optional[str] = "general"

class BillData(BaseModel):
    document_type: str = "bill"
    processing_status: str = "completed"
    bill_number: Optional[str] = None
    date: Optional[str] = None
    vendor_name: Optional[str] = None
    customer_name: Optional[str] = None
    total_amount: Optional[str] = None
    tax_amount: Optional[str] = None
    currency: Optional[str] = None
    dynamic_fields: List[DynamicField] = Field(default_factory=list)
    fields_detail: Dict[str, FieldResult] = Field(default_factory=dict)

class PassbookData(BaseModel):
    document_type: str = "bank_passbook"
    processing_status: str = "completed"
    bank_name: Optional[str] = None
    account_holder_name: Optional[str] = None
    account_number: Optional[str] = None
    ifsc_code: Optional[str] = None
    branch_name: Optional[str] = None
    account_type: Optional[str] = None
    dynamic_fields: List[DynamicField] = Field(default_factory=list)
    fields_detail: Dict[str, FieldResult] = Field(default_factory=dict)

class DocumentScanResponse(BaseModel):
    success: bool
    document_type: str
    processing_status: str  # "completed", "partial", "warning", "failed"
    message: str
    document_id: Optional[str] = None
    original_dimensions: Dict[str, int]
    corrected_dimensions: Optional[Dict[str, int]] = None
    detected_corners: Optional[List[List[float]]] = None
    perspective_applied: bool = False
    corrected_image_base64: Optional[str] = None
    extracted_text_blocks: List[ExtractedTextBox] = Field(default_factory=list)
    raw_text: str = ""
    structured_data: Dict[str, Any]
    dynamic_fields: List[DynamicField] = Field(default_factory=list)
    extraction_accuracy: Optional[float] = None
    warnings: List[str] = Field(default_factory=list)

class StoredDocumentSummary(BaseModel):
    id: str
    document_type: str
    filename: str
    created_at: str
    created_at_formatted: Optional[str] = None
    processing_status: str
    summary: Dict[str, str] = Field(default_factory=dict)
    thumbnail_b64: Optional[str] = None
    fields_count: int = 0
    extraction_accuracy: Optional[float] = None

class StoredDocumentListResponse(BaseModel):
    success: bool = True
    total: int = 0
    documents: List[StoredDocumentSummary] = Field(default_factory=list)

class DetectCornersResponse(BaseModel):
    success: bool = True
    corners: List[List[float]]
    dimensions: Dict[str, int]
    method: str
    warnings: List[str] = Field(default_factory=list)

class CropDocumentResponse(BaseModel):
    success: bool = True
    cropped_image_base64: str
    dimensions: Dict[str, int]
    corners: List[List[float]]


