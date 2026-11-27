import os
from pathlib import Path

# Setup environment caches inside workspace / temporary locations
BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / ".cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
(CACHE_DIR / "matplotlib").mkdir(parents=True, exist_ok=True)
(CACHE_DIR / "paddlex").mkdir(parents=True, exist_ok=True)
(CACHE_DIR / "paddle").mkdir(parents=True, exist_ok=True)

os.environ.setdefault("MPLCONFIGDIR", str(CACHE_DIR / "matplotlib"))
os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(CACHE_DIR / "paddlex"))
os.environ.setdefault("PADDLE_HOME", str(CACHE_DIR / "paddle"))
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.routes.scan import router as scan_router
from app.routes.documents import router as documents_router
from app.services.corner_detection import CornerDetectionService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("smart_document_scanner")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Pre-warm DocAligner at startup so the first scan has zero model-load latency
    CornerDetectionService.get_docaligner_model()
    yield


app = FastAPI(
    title="Smart Document Scanner API",
    description="High accuracy document scanning, perspective alignment, OCR, and structured field extraction for Bills and Bank Passbooks.",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for local React/Vite development and container environments
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include scanner & document routes
app.include_router(scan_router)
app.include_router(documents_router)

@app.get("/api/health", tags=["Health"])
async def health_check():
    """Health check endpoint to verify backend operational status."""
    return {
        "status": "healthy",
        "service": "Smart Document Scanner API",
        "version": "1.0.0"
    }

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error processing {request.method} {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "processing_status": "failed",
            "message": f"Internal server error: {str(exc)}",
            "structured_data": {}
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
