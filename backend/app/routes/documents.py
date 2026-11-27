import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, status
from app.schemas.document import StoredDocumentListResponse, StoredDocumentSummary
from app.services.document_storage import DocumentStorageService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["Stored Documents"])

@router.get("", response_model=StoredDocumentListResponse)
async def list_stored_documents(document_type: Optional[str] = None):
    """Retrieves all stored documents, optionally filtered by 'bill' or 'bank_passbook'."""
    try:
        docs = DocumentStorageService.list_documents(doc_type=document_type)
        return StoredDocumentListResponse(
            success=True,
            total=len(docs),
            documents=[StoredDocumentSummary(**d) for d in docs]
        )
    except Exception as e:
        logger.error(f"Error listing documents: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not load stored documents: {e}"
        )

@router.get("/{doc_id}")
async def get_stored_document(doc_id: str):
    """Retrieves full details, extracted fields, and images for a specific stored document."""
    doc = DocumentStorageService.get_document(doc_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stored document '{doc_id}' not found."
        )
    return {
        "success": True,
        "document": doc
    }

@router.delete("/{doc_id}")
async def delete_stored_document(doc_id: str):
    """Deletes a stored document and its associated data files."""
    success = DocumentStorageService.delete_document(doc_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Failed to delete document '{doc_id}'."
        )
    return {
        "success": True,
        "message": f"Document '{doc_id}' deleted successfully."
    }

@router.delete("")
async def clear_all_stored_documents():
    """Deletes all stored documents and clears archive."""
    DocumentStorageService.clear_all()
    return {
        "success": True,
        "message": "All stored documents have been cleared."
    }
