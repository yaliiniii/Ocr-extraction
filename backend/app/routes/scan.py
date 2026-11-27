import asyncio
import base64
import json
import logging
from typing import Optional, List
import cv2
import numpy as np
from fastapi import APIRouter, File, Form, UploadFile, HTTPException, status
from app.schemas.document import (
    DocumentType,
    DocumentScanResponse,
    BillData,
    PassbookData,
    ExtractedTextBox,
    DetectCornersResponse,
    CropDocumentResponse
)
from app.services.image_preprocessing import ImagePreprocessor
from app.services.corner_detection import CornerDetectionService
from app.services.perspective_correction import PerspectiveCorrectionService
from app.services.ocr_service import OCRService
from app.services.data_extraction import BillExtractor, PassbookExtractor
from app.services.document_storage import DocumentStorageService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Document Scanning"])

ALLOWED_MIME_TYPES = [
    "image/jpeg", "image/png", "image/jpg", "image/webp",
    "image/pjpeg", "image/x-png", "application/octet-stream", ""
]
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB


@router.post("/detect-corners", response_model=DetectCornersResponse)
async def detect_corners(
    image: UploadFile = File(..., description="Document image file (JPEG, PNG)")
):
    """Detects 4 document corners using DocAligner model (with robust geometric fallback)."""
    if image.content_type:
        c_type = image.content_type.lower()
        if c_type not in ALLOWED_MIME_TYPES and not c_type.startswith("image/"):
            ext = image.filename.split(".")[-1].lower() if image.filename and "." in image.filename else ""
            if ext not in ("jpg", "jpeg", "png", "webp"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported file format '{image.content_type}'. Please upload JPG, JPEG or PNG."
                )

    try:
        contents = await image.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded image: {e}"
        )

    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds 15 MB limit ({len(contents) / (1024*1024):.1f} MB)."
        )

    if len(contents) < 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty or too small to be a valid image."
        )

    try:
        # Fast OpenCV decode for live camera frames (no EXIF overhead); fallback to PIL if needed
        buf = np.frombuffer(contents, np.uint8)
        original_bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if original_bgr is None:
            original_bgr = ImagePreprocessor.decode_and_correct_exif(contents)
    except Exception as decode_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Corrupted or invalid image data: {decode_err}"
        )

    orig_h, orig_w = original_bgr.shape[:2]
    if orig_h < 80 or orig_w < 80:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image resolution too low ({orig_w}x{orig_h}). Minimum requirement is 80x80 pixels."
        )

    corners, detect_method, detect_warnings = await asyncio.to_thread(
        CornerDetectionService.detect_document_corners,
        original_bgr,
        640,
        True,
    )
    if corners is None:
        pad_x = max(int(orig_w * 0.02), 2)
        pad_y = max(int(orig_h * 0.02), 2)
        corners = np.array([
            [pad_x, pad_y],
            [orig_w - pad_x, pad_y],
            [orig_w - pad_x, orig_h - pad_y],
            [pad_x, orig_h - pad_y]
        ], dtype="float32")
        detect_method = "frame_boundary"

    return DetectCornersResponse(
        success=True,
        corners=corners.tolist(),
        dimensions={"width": orig_w, "height": orig_h},
        method=detect_method,
        warnings=detect_warnings
    )


@router.post("/crop-document", response_model=CropDocumentResponse)
async def crop_document(
    image: UploadFile = File(..., description="Document image file"),
    corners: str = Form(..., description="JSON array of 4 corners [[x,y],...]")
):
    """Warps and crops the document according to the confirmed 4 corners."""
    try:
        contents = await image.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read image: {e}"
        )

    try:
        original_bgr = ImagePreprocessor.decode_and_correct_exif(contents)
    except Exception as decode_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image: {decode_err}"
        )

    orig_h, orig_w = original_bgr.shape[:2]

    try:
        parsed_corners = json.loads(corners)
        pts = np.array(parsed_corners, dtype="float32")
        if pts.shape != (4, 2):
            raise ValueError("Corners must be a 4x2 list")
        ordered = PerspectiveCorrectionService.order_points(pts)
    except Exception as parse_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid corners parameter: {parse_err}"
        )

    warped, ordered_pts, (tgt_w, tgt_h) = PerspectiveCorrectionService.warp_perspective(
        original_bgr, ordered
    )

    success, buffer = cv2.imencode(".jpg", warped, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not success:
        raise HTTPException(status_code=500, detail="Failed to encode cropped image.")

    b64_crop = f"data:image/jpeg;base64,{base64.b64encode(buffer).decode('utf-8')}"
    return CropDocumentResponse(
        success=True,
        cropped_image_base64=b64_crop,
        dimensions={"width": tgt_w, "height": tgt_h},
        corners=ordered_pts.tolist()
    )


@router.post("/document-scan", response_model=DocumentScanResponse)
async def scan_document(
    image: UploadFile = File(..., description="Document image file (JPEG, PNG)"),
    document_type: str = Form(..., description="Document type: 'bill' or 'bank_passbook'"),
    corners: Optional[str] = Form(None, description="Optional confirmed 4 corners JSON [[x,y],...]")
):
    """Processes document image: applies confirmed or detected 4 corners, warps perspective,
    runs OCR, and extracts structured fields for bills or bank passbooks.
    """
    # 1. Validate document type
    norm_doc_type = document_type.strip().lower()
    if norm_doc_type not in (DocumentType.BILL.value, DocumentType.BANK_PASSBOOK.value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document_type '{document_type}'. Must be 'bill' or 'bank_passbook'."
        )

    # 2. Validate file type (support mobile camera uploads with flexible MIME types)
    if image.content_type:
        c_type = image.content_type.lower()
        if c_type not in ALLOWED_MIME_TYPES and not c_type.startswith("image/"):
            ext = image.filename.split(".")[-1].lower() if image.filename and "." in image.filename else ""
            if ext not in ("jpg", "jpeg", "png", "webp"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported file format '{image.content_type}'. Please upload JPG, JPEG or PNG."
                )

    # 3. Read image contents & validate size
    try:
        contents = await image.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded image: {e}"
        )

    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds 15 MB limit ({len(contents) / (1024*1024):.1f} MB)."
        )

    if len(contents) < 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty or too small to be a valid image."
        )

    # 4. Stage 1 & 2: Image Decoding, EXIF correction, dimensions check
    try:
        original_bgr = ImagePreprocessor.decode_and_correct_exif(contents)
    except Exception as decode_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Corrupted or invalid image data: {decode_err}"
        )

    orig_h, orig_w = original_bgr.shape[:2]
    if orig_h < 80 or orig_w < 80:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image resolution too low ({orig_w}x{orig_h}). Minimum requirement is 80x80 pixels."
        )

    original_dims = {"width": orig_w, "height": orig_h}
    warnings = []

    # 5. Stage 3 & 4: Corner Detection & Perspective Transform
    corners_pts: Optional[np.ndarray] = None
    detect_method = "none"

    if corners:
        try:
            parsed = json.loads(corners)
            if isinstance(parsed, list) and len(parsed) == 4:
                cand_pts = np.array(parsed, dtype="float32")
                ordered_cand = PerspectiveCorrectionService.order_points(cand_pts)
                valid, reason = PerspectiveCorrectionService.validate_quadrilateral(ordered_cand, (orig_h, orig_w))
                if valid:
                    corners_pts = ordered_cand
                    detect_method = "user_confirmed"
                else:
                    warnings.append(f"Confirmed corners failed validation ({reason}); falling back to auto-detection.")
        except Exception as parse_e:
            warnings.append(f"Failed to parse user confirmed corners ({parse_e}); falling back to auto-detection.")

    if corners_pts is None:
        corners_pts, detect_method, detect_warnings = await asyncio.to_thread(
            CornerDetectionService.detect_document_corners, original_bgr
        )
        warnings.extend(detect_warnings)

    corrected_image = original_bgr
    detected_corners_list = None
    perspective_applied = False
    corrected_dims = original_dims

    if corners_pts is not None:
        try:
            warped, ordered_pts, (tgt_w, tgt_h) = PerspectiveCorrectionService.warp_perspective(
                original_bgr, corners_pts
            )
            corrected_image = warped
            detected_corners_list = ordered_pts.tolist()
            perspective_applied = True
            corrected_dims = {"width": tgt_w, "height": tgt_h}
            logger.info(f"Perspective warp applied successfully via {detect_method}. Result dims: {tgt_w}x{tgt_h}")
        except Exception as warp_err:
            warnings.append(f"Perspective warp failed ({warp_err}); fell back to original image orientation.")
            corrected_image = original_bgr
    else:
        warnings.append(
            "Clear 4-corner document boundaries could not be reliably identified. "
            "Proceeding with full image OCR to avoid incorrect cropping."
        )


    # 6. Stage 5: OCR Execution
    try:
        # Enhance rectified image for text reading
        enhanced_for_ocr = ImagePreprocessor.enhance_for_ocr(corrected_image)
        extracted_boxes, raw_text = OCRService.extract_text(enhanced_for_ocr)
    except Exception as ocr_err:
        logger.error(f"OCR execution failure: {ocr_err}")
        return DocumentScanResponse(
            success=False,
            document_type=norm_doc_type,
            processing_status="failed",
            message=f"Text recognition failed: {ocr_err}",
            original_dimensions=original_dims,
            corrected_dimensions=corrected_dims,
            detected_corners=detected_corners_list,
            perspective_applied=perspective_applied,
            warnings=warnings,
            structured_data={}
        )

    # 7. Stage 6 & 7: Structured Data Extraction & Schema Validation
    if norm_doc_type == DocumentType.BILL.value:
        structured_model: BillData = BillExtractor.extract(extracted_boxes, raw_text)
        structured_dict = structured_model.model_dump()
        proc_status = structured_model.processing_status
        dyn_fields = structured_model.dynamic_fields
    else:
        structured_model: PassbookData = PassbookExtractor.extract(extracted_boxes, raw_text)
        structured_dict = structured_model.model_dump()
        proc_status = structured_model.processing_status
        dyn_fields = structured_model.dynamic_fields

    # Compute overall extraction accuracy (0-100%) from extracted fields & OCR blocks
    field_confs = [float(f.confidence) for f in dyn_fields if f.confidence is not None]
    ocr_confs = [float(b.confidence) for b in extracted_boxes if b.confidence is not None]
    if field_confs and ocr_confs:
        avg_field = sum(field_confs) / len(field_confs)
        avg_ocr = sum(ocr_confs) / len(ocr_confs)
        extraction_accuracy = round((0.7 * avg_field + 0.3 * avg_ocr) * 100.0, 1)
    elif field_confs:
        extraction_accuracy = round((sum(field_confs) / len(field_confs)) * 100.0, 1)
    elif ocr_confs:
        extraction_accuracy = round((sum(ocr_confs) / len(ocr_confs)) * 100.0, 1)
    else:
        extraction_accuracy = 0.0

    # Print clean formatted JSON to terminal as requested
    import json
    clean_display = {
        "document_type": norm_doc_type,
        "extraction_accuracy": f"{extraction_accuracy}%",
        **{f.key: f.value for f in dyn_fields if f.value is not None}
    }
    if len(clean_display) <= 2:
        clean_display = {
            "document_type": norm_doc_type,
            "extraction_accuracy": f"{extraction_accuracy}%",
            **{k: v for k, v in structured_dict.items() if k not in ("fields_detail", "dynamic_fields") and v is not None}
        }

    print("\n" + "=" * 60, flush=True)
    print(f"📄 EXTRACTED DOCUMENT DETAILS ({norm_doc_type.upper()}):", flush=True)
    print("=" * 60, flush=True)
    print(json.dumps(clean_display, indent=2, ensure_ascii=False), flush=True)
    print("=" * 60 + "\n", flush=True)

    # Encode corrected image as base64 JPEG
    success, buffer = cv2.imencode(".jpg", corrected_image, [cv2.IMWRITE_JPEG_QUALITY, 85])
    corrected_b64 = None
    if success:
        corrected_b64 = f"data:image/jpeg;base64,{base64.b64encode(buffer).decode('utf-8')}"

    # Auto-save to persistent document storage
    saved_doc_id = None
    try:
        saved_record = DocumentStorageService.save_document(
            document_type=norm_doc_type,
            filename=image.filename or "scanned_document.jpg",
            original_image_bgr=original_bgr,
            corrected_image_bgr=corrected_image,
            dynamic_fields=dyn_fields,
            structured_data=structured_dict,
            raw_text=raw_text,
            processing_status=proc_status,
            warnings=warnings,
            detected_corners=detected_corners_list,
            perspective_applied=perspective_applied,
            extraction_accuracy=extraction_accuracy,
        )
        saved_doc_id = saved_record.get("id")
    except Exception as save_err:
        logger.error(f"Failed to auto-save document: {save_err}")
        warnings.append("Document could not be auto-saved to history.")

    status_message = f"Document processed. Found {len(dyn_fields)} extracted details."
    if proc_status == "partial":
        status_message = "Document processed with partial field matches; please verify highlighted fields."
    elif proc_status == "warning":
        status_message = "Low confidence extraction; please review the fields carefully."

    return DocumentScanResponse(
        success=True,
        document_type=norm_doc_type,
        processing_status=proc_status,
        message=status_message,
        document_id=saved_doc_id,
        original_dimensions=original_dims,
        corrected_dimensions=corrected_dims,
        detected_corners=detected_corners_list,
        perspective_applied=perspective_applied,
        corrected_image_base64=corrected_b64,
        extracted_text_blocks=extracted_boxes,
        raw_text=raw_text,
        structured_data=structured_dict,
        dynamic_fields=dyn_fields,
        extraction_accuracy=extraction_accuracy,
        warnings=warnings
    )
