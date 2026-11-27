import os
import json
import uuid
import base64
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Base storage directory
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "documents"
IMAGES_DIR = DATA_DIR / "images"
INDEX_FILE = DATA_DIR / "documents_index.json"

# Ensure directories exist
DOCS_DIR.mkdir(parents=True, exist_ok=True)
IMAGES_DIR.mkdir(parents=True, exist_ok=True)


class DocumentStorageService:
    """Persistent storage service for uploaded and scanned documents.

    Stores document metadata, extracted dynamic fields, and processed images.
    """

    @classmethod
    def _load_index(cls) -> List[Dict[str, Any]]:
        if not INDEX_FILE.exists():
            return []
        try:
            with open(INDEX_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading document index: {e}")
            return []

    @classmethod
    def _save_index(cls, index: List[Dict[str, Any]]) -> None:
        try:
            with open(INDEX_FILE, "w", encoding="utf-8") as f:
                json.dump(index, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Error saving document index: {e}")

    @classmethod
    def _create_thumbnail_b64(cls, image_bgr: np.ndarray, max_dim: int = 300) -> Optional[str]:
        """Generates a compact base64 JPEG thumbnail for instant UI rendering."""
        try:
            h, w = image_bgr.shape[:2]
            scale = max_dim / max(h, w)
            if scale < 1.0:
                new_w, new_h = max(int(w * scale), 1), max(int(h * scale), 1)
                thumb = cv2.resize(image_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
            else:
                thumb = image_bgr

            success, buffer = cv2.imencode(".jpg", thumb, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if success:
                return f"data:image/jpeg;base64,{base64.b64encode(buffer).decode('utf-8')}"
        except Exception as e:
            logger.warning(f"Could not generate thumbnail: {e}")
        return None

    @classmethod
    def save_document(
        cls,
        document_type: str,
        filename: str,
        original_image_bgr: np.ndarray,
        corrected_image_bgr: np.ndarray,
        dynamic_fields: List[Any],
        structured_data: Dict[str, Any],
        raw_text: str,
        processing_status: str = "completed",
        warnings: Optional[List[str]] = None,
        detected_corners: Optional[List[List[float]]] = None,
        perspective_applied: bool = False,
        extraction_accuracy: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Saves a processed document and its extracted details to persistent storage."""
        now = datetime.now(timezone.utc)
        doc_id = f"doc_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

        # Save original image file
        orig_img_filename = f"{doc_id}_orig.jpg"
        orig_img_path = IMAGES_DIR / orig_img_filename
        cv2.imwrite(str(orig_img_path), original_image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])

        # Save corrected image file
        corr_img_filename = f"{doc_id}_corrected.jpg"
        corr_img_path = IMAGES_DIR / corr_img_filename
        cv2.imwrite(str(corr_img_path), corrected_image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])

        # Create quick thumbnail
        thumb_b64 = cls._create_thumbnail_b64(corrected_image_bgr, max_dim=320)
        if not thumb_b64:
            thumb_b64 = cls._create_thumbnail_b64(original_image_bgr, max_dim=320)

        # Convert dynamic fields to dicts if needed
        serialized_fields = []
        for df in dynamic_fields:
            if hasattr(df, "model_dump"):
                serialized_fields.append(df.model_dump())
            elif isinstance(df, dict):
                serialized_fields.append(df)
            else:
                serialized_fields.append(dict(df))

        # Build human-friendly summary of primary extracted attributes
        summary: Dict[str, str] = {}
        for f in serialized_fields:
            lbl = f.get("label", "")
            val = f.get("value", "")
            if not val:
                continue
            lbl_lower = lbl.lower()
            if "college" in lbl_lower or "vendor" in lbl_lower or "institute" in lbl_lower:
                summary["vendor_name"] = val
            elif "student" in lbl_lower or "customer" in lbl_lower or "holder" in lbl_lower:
                summary["customer_name"] = val
            elif "fee" in lbl_lower or "total" in lbl_lower or "amount" in lbl_lower:
                if "tax" not in lbl_lower and "balance" not in lbl_lower:
                    summary["total_amount"] = val
            elif "date" in lbl_lower:
                summary["date"] = val
            elif "roll" in lbl_lower or "reg" in lbl_lower or "id" in lbl_lower:
                summary["roll_number"] = val
            elif "bill" in lbl_lower or "receipt" in lbl_lower or "invoice" in lbl_lower:
                summary["bill_number"] = val
            elif "bank" in lbl_lower:
                summary["bank_name"] = val
            elif "account number" in lbl_lower or "a/c" in lbl_lower:
                summary["account_number"] = val

        # Full document record
        record = {
            "id": doc_id,
            "document_type": document_type,
            "filename": filename or f"document_{doc_id}.jpg",
            "created_at": now.isoformat(),
            "created_at_formatted": now.strftime("%b %d, %Y, %I:%M %p"),
            "processing_status": processing_status,
            "extraction_accuracy": extraction_accuracy,
            "summary": summary,
            "thumbnail_b64": thumb_b64,
            "dynamic_fields": serialized_fields,
            "structured_data": structured_data,
            "raw_text": raw_text,
            "warnings": warnings or [],
            "detected_corners": detected_corners,
            "perspective_applied": perspective_applied,
            "original_image_path": str(orig_img_path),
            "corrected_image_path": str(corr_img_path),
        }

        # Save individual document JSON
        doc_file = DOCS_DIR / f"{doc_id}.json"
        with open(doc_file, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        # Update index (summary list for fast fetching without loading large JSONs)
        index = cls._load_index()
        index_entry = {
            "id": doc_id,
            "document_type": document_type,
            "filename": record["filename"],
            "created_at": record["created_at"],
            "created_at_formatted": record["created_at_formatted"],
            "processing_status": processing_status,
            "extraction_accuracy": extraction_accuracy,
            "summary": summary,
            "thumbnail_b64": thumb_b64,
            "fields_count": len(serialized_fields),
            "extraction_accuracy": extraction_accuracy,
        }
        # Prepend so newest is first
        index.insert(0, index_entry)
        cls._save_index(index)

        logger.info(f"Stored document '{doc_id}' ({document_type}) with {len(serialized_fields)} fields.")
        return record

    @classmethod
    def list_documents(cls, doc_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns the list of stored documents, optionally filtered by type."""
        index = cls._load_index()
        if doc_type:
            norm_type = doc_type.strip().lower()
            return [d for d in index if d.get("document_type") == norm_type]
        return index

    @classmethod
    def get_document(cls, doc_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves complete details of a stored document by ID."""
        doc_file = DOCS_DIR / f"{doc_id}.json"
        if not doc_file.exists():
            return None
        try:
            with open(doc_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # If corrected_image_path exists, load and return base64
            corr_path = data.get("corrected_image_path")
            if corr_path and os.path.exists(corr_path) and "corrected_image_base64" not in data:
                with open(corr_path, "rb") as img_f:
                    data["corrected_image_base64"] = f"data:image/jpeg;base64,{base64.b64encode(img_f.read()).decode('utf-8')}"

            return data
        except Exception as e:
            logger.error(f"Error reading document '{doc_id}': {e}")
            return None

    @classmethod
    def delete_document(cls, doc_id: str) -> bool:
        """Deletes a document and its associated image files."""
        # 1. Remove from index
        index = cls._load_index()
        initial_len = len(index)
        index = [d for d in index if d.get("id") != doc_id]
        if len(index) < initial_len:
            cls._save_index(index)

        # 2. Remove json file
        doc_file = DOCS_DIR / f"{doc_id}.json"
        if doc_file.exists():
            try:
                doc_file.unlink()
            except Exception as e:
                logger.warning(f"Failed to remove {doc_file}: {e}")

        # 3. Remove images
        for ext in ["_orig.jpg", "_corrected.jpg"]:
            img_file = IMAGES_DIR / f"{doc_id}{ext}"
            if img_file.exists():
                try:
                    img_file.unlink()
                except Exception as e:
                    logger.warning(f"Failed to remove {img_file}: {e}")

        logger.info(f"Deleted document '{doc_id}'.")
        return True

    @classmethod
    def clear_all(cls) -> bool:
        """Clears all stored documents and images."""
        cls._save_index([])
        for f in DOCS_DIR.glob("*.json"):
            try:
                f.unlink()
            except Exception:
                pass
        for f in IMAGES_DIR.glob("*.jpg"):
            try:
                f.unlink()
            except Exception:
                pass
        logger.info("Cleared all stored documents.")
        return True
